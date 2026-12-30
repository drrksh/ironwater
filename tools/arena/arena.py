"""Bot against bot. Every deal is played twice with the seats swapped, so luck of the deal cancels out.

usage: python tools/arena/arena.py A B [--games 500] [--players 2] [--threads 2] [--out file.json]
       python tools/arena/arena.py --ladder [--games 500]
A and B are names from bots/presets.yaml. A setting can be changed on the spot: "expert:ms=100"."""
import argparse, json, math, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import yaml
from engine import core, data

def config(name):
    base, _, extra = name.partition(":"); P = yaml.safe_load((ROOT / "bots/presets.yaml").read_text())["bots"]
    c = dict(P[base]); c.pop("about", None)
    for kv in filter(None, extra.split(",")): k, v = kv.split("="); c[k] = float(v) if "." in v else int(v)
    if isinstance(c.get("weights"), str): c["weights"] = yaml.safe_load((ROOT / "bots" / c["weights"]).read_text())["values"]
    return c

def wilson(w, n, z=1.96):
    p = w / n; d = 1 + z * z / n; m = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return m - h, m + h
def elo(p): p = min(max(p, 1e-4), 1 - 1e-4); return 400 * math.log10(p / (1 - p))

def match(a, b, games, players=2, threads=2, seed=1, d=None):
    """Share of wins for a (a tie counts by share), with a 95% interval worked out over pairs of games."""
    half = players // 2; base = [[0] * half + [1] * (players - half), [1] * half + [0] * (players - half)] if players != 3 else None
    if players == 4: base = [[0, 0, 1, 1], [1, 1, 0, 0]]
    if players == 3: base = [[0, 1, 1], [1, 0, 1], [1, 1, 0]]        # one A against two B: fair share is 1/3
    k = len(base); games -= games % k; line = [base[i % k] for i in range(games)]; seeds = [seed * 1_000_000 + i // k for i in range(games)]
    t = time.time(); res, _ = core.arena(d or data, [a, b], line, seeds, threads); dt = time.time() - t
    pts = [0, 0]; seats = [0, 0]; score = []
    for (p, _, won), l in zip(res, line):
        w = [i for i in range(players) if won >> i & 1]; score.append(sum(l[i] == 0 for i in w) / len(w))
        for x, i in zip(p, l): pts[i] += x; seats[i] += 1
    groups = [sum(score[i:i + k]) / k for i in range(0, games, k)]; n = len(groups); m = sum(groups) / n
    sd = math.sqrt(sum((g - m) ** 2 for g in groups) / max(1, n - 1)); h = 1.96 * sd / math.sqrt(n)
    lo, hi = wilson(m * games, games)                                # keep the wider of the two intervals
    lo, hi = min(lo, m - h), max(hi, m + h); lo, hi = max(0, lo), min(1, hi)
    return dict(games=games, players=players, win=round(m, 4), low=round(lo, 4), high=round(hi, 4), fair=round(1 / 3 if players == 3 else .5, 4),
                elo=round(elo(m)) if players != 3 else None, elo_low=round(elo(lo)) if players != 3 else None, elo_high=round(elo(hi)) if players != 3 else None,
                points=[round(x / y, 1) for x, y in zip(pts, seats)], seconds=round(dt, 1), stronger=lo > (1 / 3 if players == 3 else .5))

def show(a, b, r):
    e = f'Elo {r["elo"]:+d} ({r["elo_low"]:+d} to {r["elo_high"]:+d})' if r["elo"] is not None else ""
    print(f'{a} v {b}, {r["players"]} players, {r["games"]} games: {a} wins {r["win"]:.1%} (95% interval {r["low"]:.1%} to {r["high"]:.1%}) {e}, '
          f'points {r["points"][0]} to {r["points"][1]}, {r["seconds"]} s. {"Stronger" if r["stronger"] else "NOT shown to be stronger"}', flush=True)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("bots", nargs="*"); ap.add_argument("--ladder", action="store_true"); ap.add_argument("--games", type=int, default=500)
    ap.add_argument("--players", type=int, default=2); ap.add_argument("--threads", type=int, default=2); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--out")
    o = ap.parse_args(); L = ["random", "greedy", "planner", "expert"]; out = []
    for a, b in ([(L[i + 1], L[i]) for i in range(len(L) - 1)] if o.ladder else [tuple(o.bots)]):
        r = match(config(a), config(b), o.games, o.players, o.threads, o.seed); show(a, b, r); out.append(dict(a=a, b=b, **r))
    if o.out: Path(o.out).write_text(json.dumps(out, indent=1))
