# Plan

| Phase | Work | Status |
| --- | --- | --- |
| 1 | Rules and data files | Done, waiting for approval |
| 2 | C++ engine and tests | Not started |
| 3 | Random and Greedy bots, arena | Not started |
| 4 | Server and web client | Not started |
| 5 | Planner and Expert bots | Not started |
| 6 | Balance pass | Not started |
| 7 | Master training | Not started |
| 8 | Tutorial, animation, sound, README | Not started |

## Phase 1: rules and data

- [x] Map, industries, cards, demand and economy in `data/`
- [x] Validator for the data
- [x] Rulebook, generated from the data
- [x] Paper test of the numbers
- [ ] Approval from Adrita

## Phase 2: engine

- State as fixed-size arrays with no heap memory, so copying is a plain memory copy
- `legal_actions`, `apply`, `observation`, `score`, and `determinize` for sampling hidden cards
- pybind11 bindings
- Unit tests for each action and edge case in the rulebook
- 100,000 random games checking for crashes, negative stock, illegal states and endless games
- The paper model as a second opinion: same position, same legal builds and links, same scores
- Speed report. Target is 10,000 random games a minute

## Phase 3: first bots and arena

- Random and Greedy, both working only from the observation
- Arena with seat rotation, win rate, confidence interval and Elo
- Strength is measured head to head with 2 players, playing each deal twice with seats swapped, and then checked in 4 player games with two of each bot

## Phase 4: server and web client

- FastAPI and WebSockets, rooms with 6-character codes, seat tokens for reconnecting
- Bots taking over an absent seat, turn timer, undo, save, load and replay
- React and SVG, for phone and laptop
- Leak test: play games and search every message sent to a client for hidden cards and the seed
- A full game in a headless browser with 2 clients and 2 bots, with screenshots
- Instructions for a Cloudflare quick tunnel

## Phase 5: Planner and Expert

- Beam search over a full turn, with weights tuned by CMA-ES
- Information set MCTS in C++ on several threads, with a time limit per move
- Hints, bot explanations and post-game analysis from the evaluation terms

## Phase 6: balance

- Thousands of Planner and Expert games. Win rate by seat, industry use, dominant strategies
- Change the data, measure again, record both sets of numbers

## Phase 7: Master

- Graph network in PyTorch, exported to ONNX, run on CPU
- Training script that can stop and resume, and a notebook for a free GPU
- Ships only if it beats Expert by a margin the confidence interval supports

## Phase 8: polish

- Interactive tutorial, animation, sound toggle, colour-blind-safe markers, README

## Known limits

- The build machine has 2 processor cores, 7 GB of memory and no GPU. Expert at 1 second a move needs about 5 hours for 500 two player games (35 moves each game, one game at a time using both cores). Strength tests will use a shorter time per move, and the report will say which.
- Master probably cannot be trained properly on this machine. The training script will be tested here on a short run, and the long run needs a free GPU notebook that Adrita starts. There is a real chance that Master does not beat Expert, in which case it does not ship.
- The Cloudflare tunnel may not be testable from the build machine because its network access is restricted. If so, the README will say that it was not tested here.
