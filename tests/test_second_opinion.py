"""Compare the engine with tools/paper/paper_sim.py, which was written separately from the same rulebook."""
import random
from helpers import *
from test_properties import play_random
import paper_sim as P

def mirror(g):
    """The same position in the paper model, seen from the player to move."""
    v = g.full_view(); q = P.Game(v["players"], 1); n = v["players"]
    q.era, q.round = v["era"], v["round"]
    q.cash, q.inc, q.pts, q.flasks, q.tokens = ([s[k] for s in v["seats"]] for k in ("cash", "income", "points", "flasks", "tokens"))
    q.tiles = [{i: list(s["tiles"][k]) for i, k in IND.items()} for s in v["seats"]]
    q.market = {"fuel": v["market"][0]["units"], "ore": v["market"][1]["units"]}
    for (t, k), b in zip(N.sites, v["buildings"]):
        if t in q.board: q.board[t][k] = None
        if b: x = P.B(b["owner"], N.inds[b["ind"]], b["tier"] - 1, b["stock"]); x.est = b["est"]; q.board[t][k] = x
    q.links = {q.routes.index(M["routes"][i]): o for i, o in enumerate(v["links"]) if o >= 0}
    goods = ["cloth", "pottery", "glass", "any", "shut"]
    q.stalls = {h: [[goods[a], b] for a, b in v["stalls"][HOUSE[h]]] for h in q.houses}
    q.bonus = {h: N.bonuses[v["bonuses"][HOUSE[h]]] for h in q.houses if v["bonuses"][HOUSE[h]] >= 0}
    name = lambda c: ("town", N.towns[c]) if c < 20 else ("ind", N.inds[c - 20]) if c < 26 else P.WT if c == 26 else P.WI
    q.hand = [[name(c) for c in g.hand(p)] for p in range(n)]
    return q

def test_same_legal_moves_and_scores():
    compared = 0
    for n in (2, 3, 4):
        for seed in range(120):
            g, _ = play_random(n, seed, stop=random.Random(seed).randrange(3, 160))
            if g.over or g.phase != 0: continue
            q = mirror(g); p = g.current; compared += 1
            legal = lambda a: q.clone().do(p, a)
            c0 = q.hand[p][0]; mine = {k: set() for k in range(13)}
            for a in g.legal_actions(): t, x, y, c = parts(a); mine[t].add((x, y))
            theirs = set()
            for (town, k), i in ((s, i) for s in N.sites for i in N.inds):
                if town not in q.board or i not in M["towns"][town]["sites"][k]: continue
                net = q.network(p); near = not net or town in net
                for c in set(q.hand[p]):
                    if (c == ("town", town) or c == P.WT or near and (c == ("ind", i) or c == P.WI)) and legal(("build", town, k, i, c)): theirs.add((site(town, k), IND[i]))
            assert mine[BUILD] == theirs
            assert {x for x, _ in mine[LINK]} == {M["routes"].index(q.routes[i]) for i in range(len(q.routes)) if legal(("link", (i,), c0))}
            assert {x for x, _ in mine[UPGRADE]} == {IND[i] for i in IND if legal(("upgrade", (i,), c0))}
            assert bool(mine[SELL]) == legal(("sell", c0))
            assert {x for x, _ in mine[BORROW]} == {k for k in (1, 2, 3) if legal(("borrow", k, c0))}
            lv = q.link_values(); sc = g.score()
            for w in range(n):
                assert sc[w][1] == sum(lv[q.routes[i]["a"]] + lv[q.routes[i]["b"]] for i, o in q.links.items() if o == w)
                assert sc[w][2] == sum(b.d["points"] for bs in q.board.values() for b in bs if b and b.owner == w and b.est)
    assert compared > 150
