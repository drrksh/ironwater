"""Train Master through self-play. Stop it whenever you like and run the same command again: it picks up where it was.

Each generation: play games with the current network guiding the search, add them to the data, train, save.
Generation 0 has no network yet, so its games are played by the Planner (many) and Expert (some).

usage: python tools/master/train.py --work master_work --gens 6 [--games 400] [--iters 60] [--threads 2] [--hours 4]
Uses a GPU for the training part when there is one. Finish with tools/master/export.py."""
import argparse, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tools/master")]
import numpy as np, torch, yaml
from engine import core, data, DATA_ID
from model import Net, adjacency, routes

ap = argparse.ArgumentParser(); ap.add_argument("--work", default="master_work"); ap.add_argument("--gens", type=int, default=6); ap.add_argument("--games", type=int, default=400); ap.add_argument("--iters", type=int, default=60)
ap.add_argument("--first", type=int, default=4500, help="Planner games in generation 0. About 0.25 GB of memory per 1,000"); ap.add_argument("--threads", type=int, default=2); ap.add_argument("--epochs", type=int, default=6); ap.add_argument("--hours", type=float, default=100); ap.add_argument("--keep", type=int, default=8, help="how many generations of data to train on")
o = ap.parse_args(); W = Path(o.work); W.mkdir(exist_ok=True); began = time.time(); dev = "cuda" if torch.cuda.is_available() else "cpu"
w = yaml.safe_load((ROOT / "bots/weights_tuned.yaml").read_text())["values"]; ck = W / "state.pt"; net = Net(*routes()).to(dev); gen = 0
if ck.exists():
    st = torch.load(ck, map_location=dev, weights_only=True)
    if st["data"] != DATA_ID: sys.exit("The game numbers have changed since this training started. Use a new --work folder.")
    net.load_state_dict(st["net"]); gen = st["gen"]; print("continuing at generation", gen)

def tables(n): return [[0] * (2 + i % 3 if i % 2 else 2) for i in range(n)]          # half the games have 2 players
def play(g):
    f = W / f"games{g:03d}.npz"
    if f.exists(): return
    t = time.time()
    if g == 0:
        a = core.record(data, [dict(kind="planner", beam=6, noise=.7, weights=w)], tables(o.first), 10_000_000, o.threads, w)
        b = core.record(data, [dict(kind="expert", iters=o.iters, roll_rounds=2, weights=w)], tables(o.games), 20_000_000, o.threads, w); d = [np.concatenate(x) for x in zip(a, b)]
    else:
        brain = core.Brain(data, net.flat().tolist(), w); d = core.record(data, [dict(kind="expert", iters=o.iters, roll_rounds=2, weights=w, brain=brain)], tables(o.games), (g + 2) * 10_000_000, o.threads, w)
    tmp = W / "tmp.npz"; np.savez(tmp, *[x.astype(np.float16) if x.dtype == np.float32 and x.ndim > 1 else x for x in d]); tmp.rename(f); print(f"  generation {g}: {len(d[4])} positions in {time.time() - t:.0f} s", flush=True)

def loss_of(net, batch):
    node, glob, adj, base, tgt, nm, idx, off, vis = batch; v, p = net(node, glob, adjacency(adj), base)
    lv = torch.nn.functional.huber_loss((v - tgt) / 20, torch.zeros_like(tgt), delta=1.0); has = nm > 1
    if not has.any(): return lv, torch.zeros((), device=v.device)
    q = p.gather(1, idx) + off; q = q.masked_fill(torch.arange(q.shape[1], device=q.device)[None] >= nm[:, None], -1e9); lp = -(vis * torch.log_softmax(q, 1)).sum(1)[has]
    floor = -(vis * torch.log(vis.clamp_min(1e-9))).sum(1)[has]; return lv, (lp - floor).mean()

while gen < o.gens and time.time() - began < o.hours * 3600:
    play(gen); parts = [np.load(W / f"games{g:03d}.npz") for g in range(max(0, gen - o.keep + 1), gen + 1)]
    cols = [np.concatenate([p[f"arr_{i}"] for p in parts]) for i in range(9)]; n = len(cols[4]); perm = np.random.default_rng(gen).permutation(n // 50)
    block = np.zeros(n // 50 + 1, bool); block[perm[: len(perm) // 20]] = True; test = block[np.arange(n) // 50]            # hold out whole stretches of games
    tr, te = np.where(~test)[0], np.where(test)[0]
    def batch(ix): return [torch.from_numpy(c[ix].astype(np.int64) if c.dtype.kind == "i" else c[ix].astype(np.float32) if c.dtype != np.uint8 else c[ix]).to(dev) for c in cols]
    def test_loss():
        net.eval(); s = np.zeros(2); k = 0
        with torch.no_grad():
            for i in range(0, len(te), 2048): a, b = loss_of(net, batch(te[i:i + 2048])); s += [a.item(), b.item()]; k += 1
        net.train(); return s / max(1, k)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3 if gen == 0 else 7e-4, weight_decay=1e-3); steps = o.epochs * (len(tr) // 512); sch = torch.optim.lr_scheduler.OneCycleLR(opt, opt.param_groups[0]["lr"], total_steps=max(10, steps + 1), pct_start=.15); a = test_loss(); t = time.time(); rng = np.random.default_rng(gen + 1); k = 0; best = (1e9, None)
    for ep in range(o.epochs):
        ix = rng.permutation(tr)
        for i in range(0, len(ix) - 511, 512):
            lv, lp = loss_of(net, batch(ix[i:i + 512])); opt.zero_grad(); (lv + .15 * lp).backward(); torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0); opt.step(); sch.step(); k += 1
        b = test_loss(); score = b[0] + .15 * b[1]
        if score < best[0]: best = (score, {x: y.clone() for x, y in net.state_dict().items()}, b)
    net.load_state_dict(best[1]); b = best[2]; gen += 1
    tmp = W / "state.tmp"; torch.save(dict(net=net.state_dict(), gen=gen, data=DATA_ID), tmp); tmp.rename(ck); torch.save(dict(net=net.state_dict(), data=DATA_ID), W / f"net{gen:03d}.pt")
    print(f"generation {gen - 1} trained on {len(tr)} positions in {time.time() - t:.0f} s: value error {a[0]:.4f} -> {b[0]:.4f}, policy gap {a[1]:.4f} -> {b[1]:.4f}", flush=True)
