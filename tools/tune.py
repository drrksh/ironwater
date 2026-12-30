"""Tune the Planner's evaluation weights with CMA-ES through self-play. Safe to stop and restart: it saves after every generation.

usage: python tools/tune.py --out bots/weights_tuned.yaml [--gens 60] [--threads 2] [--state /tmp/tune.pkl]
Candidates play the hand-written weights and earlier champions, at 2 and 4 players, on the same deals within a generation."""
import argparse, math, pickle, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
import cma, yaml
from engine import core, data, DATA_ID

ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--gens", type=int, default=60); ap.add_argument("--pop", type=int, default=14)
ap.add_argument("--threads", type=int, default=2); ap.add_argument("--state", default="/tmp/tune.pkl"); ap.add_argument("--start"); ap.add_argument("--beam", type=int, default=8)
o = ap.parse_args(); names = core.WEIGHT_NAMES
start = yaml.safe_load(Path(o.start).read_text())["values"] if o.start else core.WEIGHTS_HAND
w0 = [max(x, .03) for x in start]
to_w = lambda x: [a * math.exp(max(-3, min(3, b))) for a, b in zip(w0, x)]

def fitness(xs, pool, gen):
    """Average result against the pool, using the winning margin so that small gains show up."""
    cfg = [dict(kind="planner", beam=o.beam, weights=to_w(x)) for x in xs] + [dict(kind="planner", beam=o.beam, weights=p) for p in pool]
    line, seeds, owner = [], [], []
    for i in range(len(xs)):
        for g in range(60): q = len(xs) + g % len(pool); line += [[i, q], [q, i]]; seeds += [gen * 1000 + g] * 2; owner += [i] * 2
        for g in range(16): q = len(xs) + g % len(pool); line += [[i, i, q, q], [q, q, i, i]]; seeds += [gen * 1000 + 500 + g] * 2; owner += [i] * 2
    res, _ = core.arena(data, cfg, line, seeds, o.threads); tot, n = [0] * len(xs), [0] * len(xs)
    for (pts, _, won), l, i in zip(res, line, owner):
        a = [p for p, k in zip(pts, l) if k == i]; b = [p for p, k in zip(pts, l) if k != i]
        win = sum(1 for k, s in enumerate(l) if s == i and won >> k & 1) / bin(won).count("1"); m = max(a) - max(b)
        tot[i] += .5 * win + .5 / (1 + math.exp(-m / 15)); n[i] += 1
    return [t / k for t, k in zip(tot, n)]

if Path(o.state).exists(): es, pool, gen = pickle.loads(Path(o.state).read_bytes()); print("continuing from generation", gen)
else: es, pool, gen = cma.CMAEvolutionStrategy([0] * len(w0), .3, dict(popsize=o.pop, verbose=-9, seed=5)), [list(core.WEIGHTS_HAND), list(start)], 0
while gen < o.gens:
    t = time.time(); xs = es.ask(); f = fitness(xs, pool, gen); es.tell(xs, [-v for v in f]); gen += 1
    if gen % 8 == 0: pool = (pool[:1] + pool[1:][-3:] + [to_w(es.result.xfavorite)])
    Path(o.state).write_bytes(pickle.dumps((es, pool, gen)))
    Path(o.out).write_text(yaml.safe_dump(dict(about=f"CMA-ES, generation {gen}", data=DATA_ID, values=[round(float(v), 5) for v in to_w(es.result.xfavorite)], names=list(names)), sort_keys=False))
    print(f"gen {gen} mean {sum(f) / len(f):.3f} best {max(f):.3f} sigma {es.sigma:.3f} {time.time() - t:.0f}s", flush=True)
