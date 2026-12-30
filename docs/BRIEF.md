# Build "Ironwater": a multiplayer economic network game with strong bots

## Your role
You are the lead engineer and game designer. Build a complete, playable, polished web game where 2-4 players (any mix of friends and bots) compete. Work autonomously in the phases below. After each phase, run the tests, show me the results, commit, and continue unless a decision is irreversible.

## Originality
This is an original game in the economic network-building genre. Use our own name, setting, map, industries, numbers, rules text, art and UI. Do not copy any published game's board, components, values, artwork or rulebook.

## Game design (write `docs/RULES.md` first and show it to me)
Setting: a fictional monsoon river delta during early industrialisation.

Core mechanics:
- Two eras: River (boats and canals), then Rail. Scoring after each. Most early buildings and all early links are removed between eras.
- Turns of 2 actions (1 on the opening turn). Turn order next round goes from lowest spender to highest.
- Hand of cards (town or industry) that limits where and what you can build.
- Actions: Build, Link, Upgrade stock (discard low-tier tiles), Sell, Borrow, Scout (trade cards for wildcards), Pass.
- Shared resources: fuel and ore come from any player's buildings when connected, or from a market whose price rises as supply falls. Using an opponent's resource helps them score.
- Refreshment: selling goods and some rail links consume tea, produced by teahouses.
- Loans give cash now and permanently lower income.
- Industries (5-6): colliery, forge, teahouse, loom, kiln, glassworks. Each has tiers with different cost, points, income and link value.
- Demand houses at the map edges with randomised demand and one-time bonuses.

Design the map (about 20 towns), deck composition per player count, and all numbers yourself. Keep every value in JSON/YAML data files so balance can change without code edits.

## Architecture
- `engine/`: C++20. Pure, deterministic, seeded. No I/O. State is compact and cheap to copy. Exposes `legal_actions(state)`, `apply(state, action)`, `observation(state, player)`, `score(state)`. Python bindings with pybind11.
- `server/`: Python, FastAPI, WebSockets. Server is authoritative. Clients receive only their own observation, never hidden cards or the seed.
- `web/`: TypeScript + React with an SVG map. Minimalist, dark, clean. Works on phone and laptop.
- `bots/`: all bots use the same observation a human sees. No cheating.
- `tools/`: self-play arena, benchmarking, balance reports.

## Multiplayer
- Create a room, get a 6-character code and invite link. No accounts.
- Lobby with seat selection, bot difficulty per seat, spectators.
- Reconnect after refresh or dropped network; a bot can take over an absent seat and hand it back.
- Turn timer (optional), action log, undo only before new information is revealed.
- Save, load and full replay from seed plus action list.
- Runs with one command locally. Document free sharing with friends through a Cloudflare quick tunnel. Use no service that needs a credit card.

## Bots (the most important part)
Build in this order. Each level must beat the one below before you move on.
1. **Random**: legal moves only, for testing.
2. **Greedy**: one-turn lookahead with a hand-written evaluation.
3. **Planner**: beam search over both actions of a turn. The evaluation covers points, income over remaining turns, cash, network reach, resource access, sale readiness, tea supply, loan timing and era transition.
4. **Expert**: Information Set MCTS. Sample hidden hands consistent with public information, use the Planner as rollout policy and prior, run in parallel, and respect a time budget per move. Model each opponent as maximising their own score.
5. **Master**: self-play learning. A policy and value network (graph neural network over the map) guides the MCTS. Train in PyTorch, export to ONNX, run on CPU. Provide a resumable training script that also works on a free notebook GPU. Ship Master only if it beats Expert.

Also:
- Tune evaluation weights with CMA-ES through self-play.
- Difficulty presets: Easy, Medium, Hard, Master. Weaker bots should make plausible mistakes, not random ones.
- "Hint" and "explain this bot move" buttons with a short reason drawn from the evaluation terms.
- Post-game analysis showing each player's biggest missed opportunities.

## Proof of quality
- Unit tests for every action and edge case; property tests with 100,000 random games for crashes, negative resources, illegal states and games that never end.
- Performance target: at least 10,000 full random games per minute on a laptop. Report the real number.
- Strength: at least 500 games per bot pairing, rotating seats, with win rate, confidence interval and Elo. A level counts as stronger only if the interval supports it.
- Test that no hidden information reaches a client or a bot.
- Balance report: win rate by seat, industry usage, dominant strategies. Propose data changes and re-measure.
- Play a full game in a headless browser with 2 clients and 2 bots and screenshot it.

## Phases
1. Rules document and data files (stop for my approval).
2. Engine and tests.
3. Random and Greedy bots, arena.
4. Server and web UI, playable with friends.
5. Planner and Expert.
6. Balance pass.
7. Master training.
8. Polish: interactive tutorial, animations, sound toggle, colour-blind-safe player markers, README.

## Working rules
- Start by writing `CLAUDE.md` and `docs/PLAN.md`, and keep them current.
- Small commits. Never claim something works without running it.
- Never weaken a test to make it pass. Tell me what failed.
- Choose sensible defaults and record them in `docs/DECISIONS.md`.