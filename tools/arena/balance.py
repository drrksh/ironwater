"""Balance report from self-play: seats, industries, actions, and which habits go with winning.

usage: python tools/arena/balance.py [--bot planner] [--games 2000] [--set path.to.value=number ...] [--brief]
--set tries a change to the data without editing the files, for example --set economy.start_cash=24"""
import argparse, copy, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tools/arena")]
import gamedata
from arena import config, wilson
from engine import core
ap = argparse.ArgumentParser(); ap.add_argument("--bot", default="planner:noise=1.0,beam=8"); ap.add_argument("--games", type=int, default=2000); ap.add_argument("--set", nargs="*", default=[]); ap.add_argument("--players", type=int, nargs="*", default=[2, 3, 4]); ap.add_argument("--seed", type=int, default=3); ap.add_argument("--brief", action="store_true")
o = ap.parse_args(); d = copy.deepcopy(gamedata.raw())
for s in o.set:
    path, val = s.split("="); node = d; ks = [int(k) if k.isdigit() else k for k in path.split(".")]
    for k in ks[:-1]: node = node[k]
    assert ks[-1] in node if isinstance(node, dict) else ks[-1] < len(node), path; node[ks[-1]] = float(val) if "." in val else int(val)
data = core.Data(gamedata.flatten(d)); names = [i["name"] for i in d["industries"].values()]; cfg = config(o.bot)
print(f"Bot: {o.bot}. Games per player count: {o.games}." + (f" Changes tried: {', '.join(o.set)}" if o.set else ""))
for n in o.players:
    res, st = core.arena(data, [cfg], [[0] * n] * o.games, [o.seed * 10_000_000 + i for i in range(o.games)], 2, True); P = st["players"]
    seat = [0.0] * n; pts = [0] * n; all_p = []
    for p, s, won in res:
        k = bin(won).count("1")
        for i in range(n): seat[s[i]] += (won >> i & 1) / k; pts[s[i]] += p[i]; all_p.append(p[i])
    m = sum(all_p) / len(all_p); sd = math.sqrt(sum((x - m) ** 2 for x in all_p) / len(all_p)); chi = sum((x - o.games / n) ** 2 / (o.games / n) for x in seat)
    win = sum(max(p) for p, _, _ in res) / o.games
    print(f"\n{n} players: average {m:.0f} points (spread {sd:.0f}), winner {win:.0f}. Links bring {st['link_points'] / st['points']:.0%} of points. {st['notes'] / P:.1f} notes borrowed each.")
    print("  wins by first turn order seat:", ", ".join(f"{x / o.games:.1%} ({wilson(x, o.games)[0]:.1%} to {wilson(x, o.games)[1]:.1%})" for x in seat), f"  fair is {1 / n:.1%}, chi-squared {chi:.1f}")
    if o.brief: continue
    for e, era in enumerate(("River", "Rail")):
        print(f"  {era}: built per player (established at era end)", ", ".join(f"{names[k]} {sum(st['built'][e][k]) / P:.2f} ({sum(st['established'][e][k]) / P:.2f})" for k in range(6)))
        print(f"         actions per player", ", ".join(f"{a} {x / P:.1f}" for a, x in zip(("build", "link", "upgrade", "sell", "borrow", "scout", "pass"), st["actions"][e])))
