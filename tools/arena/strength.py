"""The full strength report: every neighbouring pair of bots, head to head and at a table of four. Writes docs/STRENGTH.md and docs/results/strength.json.
Finished pairings are kept, so it can be stopped and restarted. Delete the json file to start over.
usage: python tools/arena/strength.py [--games 500]"""
import argparse, json, platform, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "tools/arena")]
from arena import config, match, show
from engine import DATA_ID
ap = argparse.ArgumentParser(); ap.add_argument("--games", type=int, default=500); ap.add_argument("--threads", type=int, default=2); o = ap.parse_args()
# name of the pairing, stronger bot, weaker bot, players
PAIRS = [("Greedy v Random", "greedy", "random", 2), ("Planner v Greedy", "planner", "greedy", 2), ("Expert v Planner", "expert:iters=0,ms=40", "planner", 2), ("Master v Expert", "master:iters=0,ms=40", "expert:iters=0,ms=40", 2),
         ("Greedy v Random", "greedy", "random", 4), ("Planner v Greedy", "planner", "greedy", 4), ("Expert v Planner", "expert:iters=0,ms=25", "planner", 4), ("Master v Expert", "master:iters=0,ms=25", "expert:iters=0,ms=25", 4),
         ("Medium v Easy", "level-medium", "level-easy", 2), ("Hard v Medium", "level-hard:ms=40", "level-medium", 2)]
f = ROOT / "docs/results/strength.json"; done = json.loads(f.read_text()) if f.exists() else {}
if done.get("data") != DATA_ID: done = dict(data=DATA_ID, results={})
for name, a, b, n in PAIRS:
    k = f"{name}, {n} players"
    if k in done["results"]: continue
    r = match(config(a), config(b), o.games, n, o.threads, seed=900 + n); show(a, b, r); done["results"][k] = dict(r, a=a, b=b); f.write_text(json.dumps(done, indent=1))
R = done["results"]; rows = lambda n: "\n".join(f"| {k.split(',')[0]} | {r['games']} | {r['win']:.1%} | {r['low']:.1%} to {r['high']:.1%} | {r['elo']:+d} ({r['elo_low']:+d} to {r['elo_high']:+d}) | {r['points'][0]:.0f} to {r['points'][1]:.0f} | {'yes' if r['stronger'] else 'no'} |" for k, r in R.items() if r["players"] == n and "Easy" not in k and "Medium" not in k)
head = "| Pairing | Games | First bot wins | 95% interval | Elo difference | Average points | Shown to be stronger |\n| --- | --- | --- | --- | --- | --- | --- |\n"
elo, e = [("Random", 0)], 0
for a in ("Greedy v Random", "Planner v Greedy", "Expert v Planner", "Master v Expert"): e += R[f"{a}, 2 players"]["elo"]; elo.append((a.split()[0], e))
lv = "\n".join(f"| {k.split(',')[0]} | {r['games']} | {r['win']:.1%} | {r['low']:.1%} to {r['high']:.1%} |" for k, r in R.items() if "Easy" in k or "Medium" in k)
(ROOT / "docs/STRENGTH.md").write_text(f"""# How strong the bots are

Made by `tools/arena/strength.py` on a {platform.machine()} machine with 2 cores, with game data {DATA_ID}. Every deal is played twice with the seats swapped. A bot counts as stronger only when the whole 95% interval is above 50%.

## Two players, head to head

{head}{rows(2)}

Expert and Master had 40 thousandths of a second per action here, on one core. In the game they get far longer, so both play better than this against people. The comparison between them is at equal time.

Adding the steps up gives this ladder: {', '.join(f'{n} {v}' for n, v in elo)}. The Random step is only a lower bound, because Greedy won every game or nearly every game.

## Four players, two of each bot at the table

{head}{rows(4)}

A win counts for the kind of bot that won, so 50% is even. Expert and Master had 25 thousandths of a second per action.

## The levels in the lobby

| Pairing | Games | First bot wins | 95% interval |
| --- | --- | --- | --- |
{lv}

Hard also had 40 thousandths of a second here. In the lobby it gets most of a second.
""", encoding="utf-8")
print("wrote docs/STRENGTH.md")
