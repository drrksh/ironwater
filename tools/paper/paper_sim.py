"""Paper playtest: a slow, simple Python model of docs/RULES.md.

Purpose: catch broken rules and silly numbers before the C++ engine exists. The bot here is a
rough one-step greedy player, NOT one of the game's bots, so treat results as a smoke test and
not as a balance report. Later this file doubles as a second opinion when testing the engine.

usage: python3 tools/paper/paper_sim.py GAMES [greedy|random] [players ...]
"""
import copy, random, statistics as st, sys
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path
import yaml

D = Path(__file__).resolve().parents[2] / "data"
MAP, IND, CARDS, DEM, ECO = (yaml.safe_load((D / f"{n}.yaml").read_text())
                             for n in ("map", "industries", "cards", "demand", "economy"))
GOODS = {i: v["sells"] for i, v in IND.items() if "sells" in v}
MAKES = {i: v["makes"] for i, v in IND.items() if "makes" in v}
WT, WI = ("wild", "town"), ("wild", "industry")

class B:                                            # a building on the map
    __slots__ = "owner ind t stock est".split()
    def __init__(s, owner, ind, t, stock): s.owner, s.ind, s.t, s.stock, s.est = owner, ind, t, stock, False
    @property
    def d(s): return IND[s.ind]["tiers"][s.t]
    def __deepcopy__(s, m): b = B(s.owner, s.ind, s.t, s.stock); b.est = s.est; return b

class Game:
    def __init__(g, n, seed):
        g.n, g.rng = n, random.Random(seed)
        g.towns = [t for t, v in MAP["towns"].items() if MAP["regions"][v["region"]]["min_players"] <= n]
        g.houses = [h for h, v in MAP["demand_houses"].items() if v["min_players"] <= n]
        ok = set(g.towns) | set(g.houses)
        g.routes = [r for r in MAP["routes"] if r["a"] in ok and r["b"] in ok]
        g.board = {t: [None] * len(MAP["towns"][t]["sites"]) for t in g.towns}
        g.R = CARDS["rounds_per_era"][n]
        g.cash = [ECO["start_cash"]] * n; g.inc = [ECO["start_income"]] * n; g.pts = [0] * n
        g.tiles = [{i: [t["count"] for t in v["tiers"]] for i, v in IND.items()} for _ in range(n)]
        g.market = {k: ECO["market"][k]["start"] for k in ("fuel", "ore")}
        g.order = list(range(n)); g.rng.shuffle(g.order); g.seat = {p: k for k, p in enumerate(g.order)}
        g.log = Counter(); g.src = [Counter() for _ in range(n)]
        g.start_era("river")

    def start_era(g, era):
        g.era, g.round, g.links = era, 1, {}
        deck = [("town", t) for t in g.towns for _ in range(CARDS["town_copies"][g.n])]
        deck += [("ind", i) for i, c in CARDS["industry_copies"][g.n].items() for _ in range(c)]
        g.rng.shuffle(deck)
        need = g.n * (2 * g.R - (era == "river")); g.deck = deck[:need]
        g.hand = [[g.deck.pop() for _ in range(CARDS["hand_size"])] for _ in range(g.n)]
        g.flasks = [ECO["flasks_per_era"]] * g.n; g.tokens = [ECO["links"]["tokens_per_player"]] * g.n
        toks = [k for k, c in DEM["tokens"][g.n].items() for _ in range(c)]; g.rng.shuffle(toks)
        k = DEM["stalls_per_house"]
        g.stalls = {h: [[toks[i * k + j], 0] for j in range(k)] for i, h in enumerate(g.houses)}
        bon = list(DEM["bonuses"]); g.rng.shuffle(bon); g.bonus = dict(zip(g.houses, bon))
        g.spent = [0] * g.n

    def clone(g):
        c = object.__new__(Game); c.__dict__.update(g.__dict__)
        for k in "cash inc pts flasks tokens spent order".split(): setattr(c, k, list(getattr(g, k)))
        c.board = {t: [copy.deepcopy(b) if b else None for b in s] for t, s in g.board.items()}
        c.tiles = [{i: list(x) for i, x in d.items()} for d in g.tiles]; c.hand = [list(h) for h in g.hand]
        c.market = dict(g.market); c.links = dict(g.links); c.log = Counter(); c.src = [Counter() for _ in range(g.n)]
        c.stalls = {h: [list(s) for s in v] for h, v in g.stalls.items()}; c.bonus = dict(g.bonus)
        return c

    # ---- looking things up
    def reach(g, starts):
        adj = defaultdict(list)
        for i in g.links: r = g.routes[i]; adj[r["a"]].append(r["b"]); adj[r["b"]].append(r["a"])
        seen, todo = set(), list(starts)
        while todo:
            x = todo.pop()
            if x not in seen: seen.add(x); todo += adj[x]
        return seen
    def network(g, p):
        s = {t for t, bs in g.board.items() if any(b and b.owner == p for b in bs)}
        for i, o in g.links.items():
            if o == p: s |= {g.routes[i]["a"], g.routes[i]["b"]}
        return s
    def next_tier(g, p, ind):
        for t, c in enumerate(g.tiles[p][ind]):
            if c: return None if (IND[ind]["tiers"][t].get("river_only") and g.era == "rail") else t
    def price(g, res):
        m = ECO["market"][res]; k = g.market[res]
        return m["empty"] if k == 0 else m["prices"][len(m["prices"]) - k]

    # ---- moving things
    def establish(g, b):
        b.est = True; g.inc[b.owner] = min(ECO["income_max"], g.inc[b.owner] + b.d["income"])
    def pay(g, p, c):
        if g.cash[p] < c: return False
        g.cash[p] -= c; g.spent[p] += c; return True
    def get(g, p, res, k, starts):
        """Own buildings, then other players', then the market. Rules allow any order."""
        reach = g.reach(starts)
        for _ in range(k):
            src = [b for t in reach if t in g.board for b in g.board[t] if b and MAKES.get(b.ind) == res and b.stock]
            if src:
                b = min(src, key=lambda b: (b.owner != p, b.stock))
                g.log[res + (" own" if b.owner == p else " rival")] += 1
                b.stock -= 1
                if not b.stock: g.establish(b)
            else:
                port = 0 if reach & set(g.houses) else ECO["market"]["porterage"]
                if not g.pay(p, g.price(res) + port): return False
                g.log[res + " market"] += 1; g.market[res] = max(0, g.market[res] - 1)
        return True
    def tea(g, p, k, starts):
        reach = g.reach(starts)
        for _ in range(k):
            src = [b for t in reach if t in g.board for b in g.board[t] if b and b.ind == "teahouse" and b.stock]
            own = [b for b in src if b.owner == p]
            if own: b = own[0]
            elif g.flasks[p]: g.flasks[p] -= 1; g.log["tea flask"] += 1; continue
            elif src and g.pay(p, ECO["opponent_tea_fee"]): b = src[0]; g.cash[b.owner] += ECO["opponent_tea_fee"]
            else: return False
            g.log["tea own" if b.owner == p else "tea rival"] += 1
            b.stock -= 1
            if not b.stock: g.establish(b)
        return True

    # ---- the actions; each returns False if it turns out to be illegal
    def do(g, p, a):
        k = a[0]
        if k == "build":
            _, town, site, ind, card = a; t = g.next_tier(p, ind)
            if t is None: return False
            d = IND[ind]["tiers"][t]; old = g.board[town][site]
            if old and not (old.owner == p and old.ind == ind and old.t < t): return False
            if not old and sum(1 for b in g.board[town] if b and b.owner == p) >= ECO["own_buildings_per_town"][g.era]: return False
            if not (g.pay(p, d["cost"]) and g.get(p, "fuel", d["fuel"], [town]) and g.get(p, "ore", d["ore"], [town])): return False
            g.tiles[p][ind][t] -= 1; g.board[town][site] = B(p, ind, t, d.get("stock", 0)); g.hand[p].remove(card)
        elif k == "link":
            L = ECO["links"]
            for j, i in enumerate(a[1]):
                r = g.routes[i]; net = g.network(p); ends = [r["a"], r["b"]]
                hw = g.round == ECO["high_water_round"]
                if i in g.links or g.era not in r["eras"] or not g.tokens[p] or (net and not net & set(ends)): return False
                if g.era == "river":
                    if j >= (L["river"]["per_action_high_water"] if hw else 1) or not g.pay(p, L["river"]["cost"]): return False
                    g.links[i] = p
                else:
                    if (hw and r.get("low")) or not g.pay(p, L["rail"]["cost"][j]): return False
                    g.links[i] = p
                    if not g.get(p, "fuel", 1, ends) or (r.get("long") and not g.tea(p, L["rail"]["tea_if_long"], ends)): return False
                g.tokens[p] -= 1
            g.hand[p].remove(a[2])
        elif k == "upgrade":
            for i in a[1]:
                t = next((t for t, c in enumerate(g.tiles[p][i]) if c), None)
                if t is None or not g.get(p, "ore", 1, g.network(p)): return False
                g.tiles[p][i][t] -= 1
            g.hand[p].remove(a[2])
        elif k == "sell":
            done = 0
            mine = sorted(((t, b) for t, bs in g.board.items() for b in bs if b and b.owner == p and not b.est),
                          key=lambda x: -x[1].d["points"])
            for t, b in mine:
                hs = g.reach([t]) & set(g.houses)
                if b.ind in GOODS:
                    opts = [(DEM["stall_pays"][s[1]] + 3 * (h in g.bonus), h, s) for h in hs for s in g.stalls[h]
                            if s[0] in (GOODS[b.ind], "any") and s[1] < len(DEM["stall_pays"])]
                    if not opts: continue
                    c = g.clone()                   # only sell if the tea can be found
                    if not c.tea(p, b.d["tea"], [t]): continue
                    g.tea(p, b.d["tea"], [t]); v, h, s = max(opts, key=lambda x: x[0])
                    g.cash[p] += DEM["stall_pays"][s[1]]; s[1] += 1; g.establish(b); done += 1; g.log["goods sold"] += 1
                    if h in g.bonus: g.take_bonus(p, DEM["bonuses"][g.bonus.pop(h)])
                elif b.ind in ("colliery", "forge") and hs:
                    res = MAKES[b.ind]; pr = ECO["market"][res]["prices"]
                    while b.stock and g.market[res] < len(pr):
                        g.market[res] += 1; g.cash[p] += pr[len(pr) - g.market[res]]
                        b.stock -= 1; done += 1; g.log[res + " shipped"] += 1
                    if not b.stock: g.establish(b)
            if not done: return False
            g.hand[p].remove(a[1])
        elif k == "borrow":
            L = ECO["loans"]
            if a[1] > L["max_notes"] or g.era == "rail" and g.round > g.R - L["closed_last_rail_rounds"]: return False
            g.cash[p] += a[1] * L["cash_per_note"]; g.inc[p] += a[1] * L["income_per_note"]
            if g.inc[p] < ECO["income_min"]: return False
            g.log["notes"] += a[1]; g.hand[p].remove(a[2])
        elif k == "scout":
            for c in a[1]: g.hand[p].remove(c)
            g.hand[p].append(a[2])
        elif k == "pass": g.hand[p].remove(a[1])
        return True
    def take_bonus(g, p, b):
        g.cash[p] += b.get("cash", 0); g.pts[p] += b.get("points", 0); g.src[p]["bonus"] += b.get("points", 0)
        g.inc[p] = min(ECO["income_max"], g.inc[p] + b.get("income", 0)); g.flasks[p] += b.get("flasks", 0)
        if b.get("free_upgrades"):
            i = max((i for i in IND if any(g.tiles[p][i])), key=lambda i: g.tiles[p][i][0], default=None)
            if i: t = next(t for t, c in enumerate(g.tiles[p][i]) if c); g.tiles[p][i][t] -= 1

    # ---- choosing
    def candidates(g, p):
        hand = g.hand[p]; worth = lambda c: (c[0] == "wild", c[0] == "ind", g.rng.random())
        junk = sorted(set(hand), key=worth); low = junk[0]; net = g.network(p); out = [("pass", low)]
        seen = set()
        for c in junk:
            for t in g.towns:
                if c[0] == "town" and c[1] != t: continue
                if c[0] == "ind" or c == WI:
                    if net and t not in net: continue
                for s, allowed in enumerate(MAP["towns"][t]["sites"]):
                    for i in allowed:
                        if c[0] == "ind" and c[1] != i or (t, s, i) in seen: continue
                        seen.add((t, s, i)); out.append(("build", t, s, i, c))
        for i, r in enumerate(g.routes):
            if i not in g.links and g.era in r["eras"] and (not net or net & {r["a"], r["b"]}): out.append(("link", (i,), low))
        for i in IND:
            out.append(("upgrade", (i,), low)); out += [("upgrade", (i, j), low) for j in IND if j >= i]
        out.append(("sell", low)); out += [("borrow", k, low) for k in range(1, ECO["loans"]["max_notes"] + 1)]
        if len(hand) >= 2 and not any(c[0] == "wild" for c in hand):
            two = sorted(hand, key=worth)[:2]; out += [("scout", two, WT), ("scout", two, WI)]
        return out
    def left(g):                                    # income payments still to come
        return (g.R - g.round) + (g.R if g.era == "river" else 0) - (g.era == "rail" and 0)
    def value(g, p):
        left = g.left(); tot = 2 * g.R; eraleft = (g.R - g.round) / g.R
        money = 0.30 * min(1, left / 5) ** .7; v = g.pts[p] + g.inc[p] * left * money * .95 + min(0, g.cash[p] + g.inc[p]) * .8
        c = g.cash[p]; v += money * min(c, 18) + .5 * money * min(max(0, c - 18), 20) + .02 * max(0, c - 38)
        comp = {}
        for t, bs in g.board.items():
            for b in bs:
                if not b or b.owner != p: continue
                keep = 1 + (g.era == "river" and not b.d.get("river_only", False)); w = b.d["points"] * keep
                if b.est: v += w; continue
                w += b.d["income"] * left * money * .95
                if t not in comp: comp[t] = g.reach([t])
                hs = comp[t] & set(g.houses)
                if b.ind in GOODS:
                    ok = any(s[0] in (GOODS[b.ind], "any") and s[1] < 3 for h in hs for s in g.stalls[h])
                    tea = g.flasks[p] + sum(x.stock for u in comp[t] if u in g.board for x in g.board[u] if x and x.ind == "teahouse")
                    q = .35 + .25 * ok + .2 * (tea >= b.d["tea"])
                elif b.ind == "teahouse": q = .55 + .3 * (1 - b.stock / b.d["stock"])
                else: q = .45 + .2 * bool(hs) + .3 * (1 - b.stock / b.d["stock"])
                v += w * q * (min(1, .35 + eraleft * 1.6) if not (g.era == "river" and keep == 2) else .95)
        lv = g.link_values(.5)
        v += sum(lv[g.routes[i]["a"]] + lv[g.routes[i]["b"]] + .6 * eraleft for i, o in g.links.items() if o == p)
        for i, v2 in IND.items():                   # better tiles on top of the stack are worth a little
            t = next((t for t, c in enumerate(g.tiles[p][i]) if c), None)
            if t is not None: v += .10 * v2["tiers"][t]["points"] * min(1, left / 6)
            if g.tiles[p][i][0] and left > g.R * .6: v -= .25 * g.tiles[p][i][0] * (1 - eraleft if g.era == "river" else 1)
        return v
    def link_values(g, unest=0):
        lv = {h: DEM["house_link_value"] for h in g.houses}
        for t, bs in g.board.items(): lv[t] = sum(b.d["link_value"] * (1 if b.est else unest) for b in bs if b)
        return lv
    def choose(g, p, mode, last=True):
        c = g.candidates(p)
        if mode == "random":
            g.rng.shuffle(c)
            return next(a for a in c if g.clone().do(p, a))
        def rank(s):
            out = []
            for a in s.candidates(p):
                h = s.clone()
                if h.do(p, a): out.append((h.value(p) + g.rng.gauss(0, .25), a, h))
            return sorted(out, key=lambda x: -x[0])
        one = rank(g)
        if last: bv, best = one[0][:2]
        else:                                       # look at the second action after the 8 best first ones
            keep, kinds = [], Counter()
            for x in one:
                if kinds[x[1][0]] < 3 and len(keep) < 8: keep.append(x); kinds[x[1][0]] += 1
            best = max(((rank(h)[0][0], a) for _, a, h in keep), key=lambda x: x[0])[1]; h = g.clone(); h.do(p, best); bv = h.value(p)
        if best[0] == "link" and len(best[1]) == 1 and (g.era == "rail" or g.round == ECO["high_water_round"]):
            for i, r in enumerate(g.routes):        # try adding a second link
                a = ("link", best[1][:1] + (i,), best[2]); h = g.clone()
                if h.do(p, a) and h.value(p) > bv: best, bv = a, h.value(p)
        return best

    # ---- the round structure
    def play(g, mode):
        stats = {}
        for era in ("river", "rail"):
            if era == "rail":
                g.start_era("rail")
                if ECO["market"]["restock_at_rail"]:
                    for r in g.market: g.market[r] = max(g.market[r], ECO["market"][r]["start"])
            used = Counter()
            while g.round <= g.R:
                for p in g.order:
                    acts = ECO["actions_first_round"] if era == "river" and g.round == 1 else ECO["actions_per_turn"]
                    for j in range(acts):
                        a = g.choose(p, mode, j == acts - 1); n = len(g.hand[p]); assert g.do(p, a), a
                        assert len(g.hand[p]) == n - 1; used[a[0]] += 1; g.check()
                        if a[0] == "link": used["links laid"] += len(a[1])
                    while len(g.hand[p]) < CARDS["hand_size"] and g.deck: g.hand[p].append(g.deck.pop())
                g.order.sort(key=lambda p: g.spent[p]); g.spent = [0] * g.n
                if not (era == "rail" and g.round == g.R):
                    for p in range(g.n):
                        g.cash[p] += g.inc[p]
                        if g.cash[p] < 0: x = g.cash[p] * -ECO["unpaid_interest_points"]; g.pts[p] += x; g.src[p]["unpaid"] += x; g.cash[p] = 0
                stats[era, g.round] = (st.mean(g.cash), st.mean(g.inc), g.market["fuel"], g.market["ore"])
                g.round += 1
            assert not any(g.hand) and not g.deck
            lv = g.link_values()
            for i, o in g.links.items(): x = lv[g.routes[i]["a"]] + lv[g.routes[i]["b"]]; g.pts[o] += x; g.src[o]["links " + era] += x
            built = Counter()
            for t, bs in g.board.items():
                for s, b in enumerate(bs):
                    if not b: continue
                    built[b.ind, b.est] += 1
                    if b.est: g.pts[b.owner] += b.d["points"]; g.src[b.owner][b.ind] += b.d["points"]
                    if era == "river" and b.d.get("river_only"): bs[s] = None
            stats[era] = (used, built, list(g.pts), sum(1 for bs in g.board.values() for b in bs if b is None))
        g.stats = stats
        return g
    def check(g):
        assert min(g.cash) >= 0 and min(g.flasks) >= 0 and min(g.tokens) >= 0
        assert all(c >= 0 for d in g.tiles for x in d.values() for c in x)
        assert all(0 <= g.market[r] <= len(ECO["market"][r]["prices"]) for r in g.market)
        assert all(not b or (b.stock >= 0 and not (b.est and b.stock)) for bs in g.board.values() for b in bs)

def one(a):
    g = Game(a[0], a[1]).play(a[2]); w = max(range(g.n), key=lambda p: (g.pts[p], g.inc[p], g.cash[p]))
    return dict(pts=g.pts, seat=g.seat[w], src=g.src, win=w, log=g.log, stats=g.stats, R=g.R)

def report(n, games, mode):
    with Pool(2) as pool: rs = pool.map(one, [(n, s, mode) for s in range(games)], 2)
    m = lambda xs: st.mean(list(xs) or [0]); pp = games * n
    print(f"\n=== {n} players, {games} games, {mode}")
    print("points: mean %.0f  winner %.0f  last %.0f | after River %.0f" % (m(x for r in rs for x in r["pts"]),
          m(max(r["pts"]) for r in rs), m(min(r["pts"]) for r in rs), m(x for r in rs for x in r["stats"]["river"][2])))
    print("wins by seat:", [sum(r["seat"] == k for r in rs) for k in range(n)])
    tot = Counter()
    for r in rs:
        for s in r["src"]: tot.update(s)
    print("points per player from:", {k: round(v / pp, 1) for k, v in tot.most_common()})
    print("  round  cash income fuel ore (averages, end of round)")
    for e in ("river", "rail"):
        for k in range(1, rs[0]["R"] + 1, 2): print(f"  {e:5}{k:2}", *("%5.1f" % m(r["stats"][e, k][j] for r in rs) for j in range(4)))
        u, b = Counter(), Counter()
        for r in rs: u.update(r["stats"][e][0]); b.update(r["stats"][e][1])
        print(f"  {e} actions per player:", {k: round(v / pp, 2) for k, v in u.most_common()})
        print(f"  {e} buildings per player (established/not):", {i: f"{b[i, True] / pp:.2f}/{b[i, False] / pp:.2f}" for i in IND},
              "empty sites", round(m(r["stats"][e][3] for r in rs), 1))
    lg = Counter()
    for r in rs: lg.update(r["log"])
    print("per player:", {k: round(v / pp, 2) for k, v in sorted(lg.items())})

if __name__ == "__main__":
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 20; mode = sys.argv[2] if len(sys.argv) > 2 else "greedy"
    for n in map(int, sys.argv[3:] or (2, 3, 4)): report(n, games, mode)
