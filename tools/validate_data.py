"""Check that the data files agree with each other. Exit code 1 if anything is wrong."""
import sys
from collections import Counter
from pathlib import Path
import yaml

D = Path(__file__).resolve().parent.parent / "data"
m, ind, cards, dem, eco = (yaml.safe_load((D / f"{n}.yaml").read_text())
                           for n in ("map", "industries", "cards", "demand", "economy"))
errors = []
def check(ok, msg):
    if not ok: errors.append(msg)

nodes = {**m["towns"], **m["demand_houses"]}
seen = set()
for r in m["routes"]:
    k = frozenset((r["a"], r["b"]))
    check(r["a"] in nodes and r["b"] in nodes, f"route to unknown place: {r}")
    check(len(k) == 2 and k not in seen, f"duplicate or looping route: {r}")
    check(set(r["eras"]) <= {"river", "rail"} and r["eras"], f"bad eras: {r}")
    check(not (r.get("long") or r.get("low")) or "rail" in r["eras"], f"long/low needs rail: {r}")
    seen.add(k)
for t, v in m["towns"].items():
    check(v["region"] in m["regions"], f"{t}: unknown region")
    check(all(set(s) <= set(ind) and s for s in v["sites"]), f"{t}: unknown industry")

check(cards["hand_size"] % 2 == 0, "hand size must be even so the last draws of an era are equal")
print("players towns sites houses | routes river/rail | deck river/rail needs | sites that accept each industry")
for n in (2, 3, 4):
    towns = {t for t, v in m["towns"].items() if m["regions"][v["region"]]["min_players"] <= n}
    houses = {h for h, v in m["demand_houses"].items() if v["min_players"] <= n}
    open_ = towns | houses
    counts = {}
    for era in ("river", "rail"):
        adj = {x: set() for x in open_}
        for r in m["routes"]:
            if era in r["eras"] and r["a"] in open_ and r["b"] in open_:
                adj[r["a"]].add(r["b"]); adj[r["b"]].add(r["a"])
        counts[era] = sum(map(len, adj.values())) // 2
        todo, got = [next(iter(sorted(open_)))], set()
        while todo:
            x = todo.pop()
            if x not in got: got.add(x); todo += adj[x]
        check(got == open_, f"{n}p {era}: cut off from the rest: {open_ - got}")
        check(all(len(a) >= 2 for x, a in adj.items() if x in towns), f"{n}p {era}: dead-end town "
              f"{[x for x in towns if len(adj[x]) < 2]}")
    deck = cards["town_copies"][n] * len(towns) + sum(cards["industry_copies"][n].values())
    R = cards["rounds_per_era"][n]; need = (n * (2 * R - 1), n * 2 * R)
    check(deck >= need[1], f"{n}p: deck {deck} smaller than {need[1]}")
    check(need[0] >= n * cards["hand_size"], f"{n}p: cannot deal opening hands")
    check(sum(dem["tokens"][n].values()) == len(houses) * dem["stalls_per_house"], f"{n}p: token count")
    check(len(dem["bonuses"]) >= len(houses), f"{n}p: not enough bonuses")
    sites = [s for t in towns for s in m["towns"][t]["sites"]]
    acc = Counter(i for s in sites for i in s)
    check(set(acc) == set(ind), f"{n}p: an industry has no site")
    print(f"{n:7} {len(towns):5} {len(sites):5} {len(houses):6} | {counts['river']:6}/{counts['rail']} "
          f"          | {deck} for {need[0]}/{need[1]}       | {dict(sorted(acc.items()))}")

for i, v in ind.items():
    check(("makes" in v) != ("sells" in v), f"{i}: must either make a resource or sell goods")
    prev = None
    for t in v["tiers"]:
        check(("stock" in t) == ("makes" in v) and ("tea" in t) == ("sells" in v), f"{i} {t['tier']}: stock/tea")
        if prev:
            check(t["tier"] == prev["tier"] + 1 and t["points"] > prev["points"] and t["cost"] > prev["cost"],
                  f"{i}: tiers must climb in cost and points")
        prev = t
    check(v["tiers"][0].get("river_only"), f"{i}: tier 1 should be river_only")
for g, mk in eco["market"].items():
    if isinstance(mk, dict):
        check(mk["prices"] == sorted(mk["prices"]) and mk["empty"] > mk["prices"][-1], f"{g} market prices")
        check(mk["start"] <= len(mk["prices"]), f"{g} market start")
print("tiles per player:", {i: sum(t["count"] for t in v["tiers"]) for i, v in ind.items()})
if errors:
    print("\nFAILED"); [print(" -", e) for e in errors]; sys.exit(1)
print("OK: all data checks passed")
