# Plan

| Phase | Work | Status |
| --- | --- | --- |
| 1 | Rules and data files | Done, approved 30 December 2026 |
| 2 | C++ engine and tests | Done |
| 3 | Random and Greedy bots, arena | Done |
| 4 | Server and web client | Done |
| 5 | Planner and Expert bots, hints, explanations, analysis | Done |
| 6 | Balance pass | Done, one open question about looms |
| 7 | Master training | Done, Master beats Expert and ships |
| 8 | Tutorial, animation, sound, README | Done |

## Where the proof is

- Engine speed and 100,000 random games: `docs/results/engine.txt`
- Bot strength, 500 games per pairing: `docs/STRENGTH.md`
- Balance before and after: `docs/results/` and the phase 6 part of `docs/DECISIONS.md`
- Screenshots from a full game in two browsers with two bots: `docs/screenshots/`

## Not tested

- Starting the game on Windows and on a Mac. The engine's code compiles for both, but the whole program has only been run on Linux.
- The Cloudflare tunnel. The build machine could not reach Cloudflare.
- The Colab notebook in `tools/master/`. The training script it calls has been run, without a GPU.
- Real people. Every measured game was played by bots, and the browser test plays by pressing Hint.

## Ideas for later

- Cheaper looms, then train Master again
- A longer training run for Master on a machine with more processor cores
- Names and icons for towns that are easier to read on a small phone without zooming
