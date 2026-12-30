"""Bots, hints, explanations and post-game analysis. Everything here works from an Obs, never from the Game itself."""
import os, secrets
from pathlib import Path
import bots
from engine import *
from engine import core, data
from .words import describe, reason
ROOT = Path(__file__).resolve().parents[1]
_P = bots.presets(); CORES = max(1, min(4, (os.cpu_count() or 2) - 1))
def _level(c): c = bots.ready(c); return dict(c, threads=CORES) if c["kind"] == "expert" else c
LEVELS = {}
for _k, _v in _P["levels"].items():
    try: LEVELS[_k] = _level(_v)
    except (RuntimeError, OSError) as e: print(f"The {_v['label']} bot is not available: {e}")      # the other bots still work
LEVEL_INFO = {k: dict(label=v["label"], about=v["about"]) for k, v in _P["levels"].items() if k in LEVELS}
WEIGHTS = bots.weights(_P["bots"]["planner"]["weights"])
if os.environ.get("IW_FAST_BOTS"):                          # tests only: same bots, very short thinking time
    for c in LEVELS.values():
        if "ms" in c: c["ms"] = 40

def decide(obs, level): return core.decide(obs, LEVELS[level], secrets.randbits(62))

def hint(obs):
    v = obs.view(); before = core.evaluate(obs, obs.viewer, WEIGHTS)
    if v["phase"] != "main":
        a = core.decide(obs, dict(kind="planner", weights=WEIGHTS), 1); return dict(actions=a, text=f"I would {describe(v, a, 'now')}.", why="")
    best, _, top = core.expert_search(obs, dict(kind="expert", weights=WEIGHTS, ms=600, threads=CORES), secrets.randbits(62))
    after = _after(obs, best).observation(obs.viewer)
    return dict(actions=best, text=f"I would {describe(v, best, 'now')}.", why=reason(before, core.evaluate(after, obs.viewer, WEIGHTS)))

def explain(obs_before, obs_after, codes):
    """Why a bot did something, seen from the bot's own seat. The text never mentions cards in hand."""
    p = obs_before.viewer
    return dict(text=describe(obs_before.view(), codes), why=reason(core.evaluate(obs_before, p, WEIGHTS), core.evaluate(obs_after, p, WEIGHTS)))

def analyse(players, seed, actions, d=None):
    """Replay a finished game. For each turn compare what was played with the best plan the Planner can find for that seat."""
    g = Game(players, seed); turns = {p: [] for p in range(players)}; start = None
    for x in actions:
        p = g.current
        if start is None: start = (g.observation(p), g.full_view(), [])
        if x & 255 == END:
            o, v, codes = start; best = core.options(o, WEIGHTS, 14, 1)[0]; got = core.value(g.observation(p), p, WEIGHTS)
            if codes: turns[p].append(dict(round=v["round"], era=v["era"], loss=round(best["value"] - got, 1), did=[], better=[], why="", _=(o, v, codes, best, g.observation(p))))
            start = None
        else: start[2].append(x)
        g.apply(x)
    out = []
    for p in range(players):
        ts = sorted(turns[p], key=lambda t: -t["loss"]); top = []
        for t in ts[:3]:
            if t["loss"] < 1: break
            o, v, codes, best, after = t.pop("_"); played = _split(v, codes, o); v2 = _after(o, best["actions"]).full_view() if best["then"] else None
            t["did"] = played; t["better"] = [describe(v, best["actions"], "now")] + ([describe(v2, best["then"], "now")] if best["then"] else [])
            got = core.evaluate(after, p, WEIGHTS); t["why"] = reason(got, best["terms_after_turn"]); top.append(t)
        out.append(dict(player=p, turns=len(ts), average_loss=round(sum(max(0, t["loss"]) for t in ts) / max(1, len(ts)), 1), missed=top))
    return out
def _after(obs, codes):
    g = obs.sample(1)
    for x in codes: g.apply(x)
    return g
def _split(v, codes, obs):
    """Cut a turn into its main actions and describe each from the position it was made in."""
    g = obs.sample(1); out, cur, view = [], [], g.full_view()
    for x in codes:
        if x & 255 <= PASS and x >> 24 != NOCARD and cur: out.append(describe(view, cur)); cur, view = [], g.full_view()
        cur.append(x); g.apply(x)
    return out + [describe(view, cur)]
