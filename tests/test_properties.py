"""Random-game checks. IW_GAMES sets how many games are played in the big test (default 100,000)."""
import json, os, random
import pytest
from helpers import *
GAMES = int(os.environ.get("IW_GAMES", 100_000))

@pytest.mark.parametrize("n", [2, 3, 4])
def test_random_games_stay_legal_and_end(n):
    played, actions, problem = core.stress(data, n, GAMES // 3 + 1, seed=n * 1000, checks=True)
    assert problem == "" and played == GAMES // 3 + 1

def play_random(n, seed, stop=None):
    rng = random.Random(seed); g = Game(n, seed); log = []
    while not g.over and (stop is None or len(log) < stop):
        l = g.legal_actions(); k = rng.choice(sorted({a & 255 for a in l})); a = rng.choice([x for x in l if x & 255 == k]); g.apply(a); log.append(a)
    return g, log

def test_replay_from_seed_and_actions():
    for n in (2, 3, 4):
        g, log = play_random(n, 50 + n); h = Game(n, 50 + n)
        for a in log: h.apply(a)
        assert g.raw() == h.raw() and h.over

def test_observation_has_no_hidden_information():
    """Two full games that differ only in what a seat cannot know must look identical to that seat, byte for byte."""
    for n in (2, 3, 4):
        for seed in range(40):
            g, _ = play_random(n, seed, stop=random.Random(seed).randrange(5, 120))
            for viewer in range(-1, n):
                o = g.observation(viewer)
                for k in range(3):
                    other = o.sample(k * 77 + seed)
                    assert other.observation(viewer).raw() == o.raw()
                    if g.current == viewer and not g.over: assert other.legal_actions() == g.legal_actions()
                v = o.view(); assert "seed" not in json.dumps(v)
                for p, s in enumerate(v["seats"]): assert ("hand" in s) == (p == viewer)

def test_samples_are_complete_legal_games():
    for seed in range(60):
        g, _ = play_random(4, seed, stop=60)
        if g.over: continue
        s = g.observation(g.current).sample(seed); assert s.check() == ""
        assert len(s.deck_cards()) == len(g.deck_cards()) and all(len(s.hand(p)) == len(g.hand(p)) for p in range(4))
        rng = random.Random(seed)
        while not s.over: s.apply(rng.choice(s.legal_actions())); assert s.check() == ""

def test_samples_really_vary():
    g = Game(4, 1); o = g.observation(0); assert len({tuple(o.sample(i).hand(1)) for i in range(20)}) > 15
