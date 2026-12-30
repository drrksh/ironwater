"""Bots must play legally from any point, and may only use what their seat can see."""
import random
import pytest
from helpers import *
from test_properties import play_random
CFG = [dict(kind="random"), dict(kind="greedy", noise=1.0), dict(kind="planner", beam=6), dict(kind="expert", iters=30, threads=1)]

@pytest.mark.parametrize("cfg", CFG, ids=lambda c: c["kind"])
def test_same_view_same_decision(cfg):
    """Swap in different hidden cards behind an identical view: the bot must not notice."""
    for seed in range(12):
        g, _ = play_random(3, seed, stop=20 + seed * 7)
        if g.over: continue
        o = g.observation(g.current); a = core.decide(o, cfg, seed)
        for k in range(3): assert core.decide(o.sample(k).observation(g.current), cfg, seed) == a

@pytest.mark.parametrize("cfg", CFG, ids=lambda c: c["kind"])
def test_can_take_over_at_any_moment(cfg):
    """A bot may be handed a seat halfway through an action, for example while choosing where fuel comes from."""
    phases = set()
    for seed in range(60):
        g, _ = play_random(2 + seed % 3, seed, stop=random.Random(seed).randrange(3, 150))
        for step in range(12):
            if g.over: break
            phases.add(g.phase)
            for a in core.decide(g.observation(g.current), cfg, seed + step): g.apply(a)     # apply() refuses anything illegal
            assert g.check() == ""
    assert {0, 6} <= phases and len(phases) >= 4

def test_refuses_to_decide_for_another_seat():
    g = Game(2, 1)
    with pytest.raises(Exception): core.decide(g.observation(1 - g.current), dict(kind="greedy"), 1)

def test_bots_finish_games_with_sensible_scores():
    for n in (2, 3, 4):
        res, st = core.arena(data, [dict(kind="planner", beam=6)], [[0] * n] * 20, list(range(20)), 2, True)
        pts = [p for r in res for p in r[0]]; assert sum(pts) / len(pts) > 60 and all(sorted(r[1]) == list(range(n)) for r in res) and st["points"] == sum(pts)
