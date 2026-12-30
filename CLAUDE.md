# Ironwater: notes for whoever works on this next

A browser game for 2 to 4 players about building industry in a river delta, with strong bots. The full brief is in `docs/BRIEF.md`, the rules in `docs/RULES.md`, progress in `docs/PLAN.md` and design choices in `docs/DECISIONS.md`.

## Layout

- `data/` holds every number in the game. No balance number may be written in code.
- `docs/RULES.src.md` is the rulebook text. `docs/RULES.md` and `web/public/rules.html` are generated from it, so never edit those.
- `engine/ironwater.hpp` is the rules engine. `engine/bindings.cpp` exposes it to Python, `engine/__init__.py` compiles it when a source file has changed.
- `bots/bots.hpp` has the evaluation, Greedy, Planner and Expert. `bots/net.hpp` and `bots/master.hpp` add Master's network. `bots/presets.yaml` sets the lobby levels.
- `server/rooms.py` is the session logic, `server/app.py` the web layer, `server/brains.py` hints and analysis, `server/words.py` turns moves into sentences.
- `web/src/` is the client. `picker.ts` turns the list of legal moves into one choice at a time. `web/dist` is the built copy and is committed.
- `tools/paper/` is a slow, separately written Python model of the rules. The tests compare the engine with it.

## Commands

```
python run.py                                  # play (add --dev to skip the .venv while developing)
python -m pytest tests                         # all tests, including 100,000 random games (about 1 minute)
IW_GAMES=3000 python -m pytest tests           # the same with fewer random games
python tests/browser_game.py                   # a whole game in two real browsers with two bots
python tests/browser_tutorial.py               # the lesson and the map controls
python tools/validate_data.py                  # after any change in data/
python tools/build_rules.py                    # rebuild the rulebook, then rebuild the web client
cd web && npm install && npm run build         # rebuild the client
python tools/arena/arena.py expert planner --games 100
python tools/arena/balance.py --games 1000 --set economy.start_cash=24   # try a number without editing files
python tools/arena/strength.py                 # the full strength report
python tools/tune.py --out bots/weights_tuned.yaml --start bots/weights_tuned.yaml
python tools/master/train.py --work master_work --gens 10    # resumable, then tools/master/export.py
```

Developer extras: `pip install pytest httpx cma playwright torch onnx onnxruntime`.

## After changing a number in data/

1. `validate_data.py`, `build_rules.py`, `draw_map.py`, then rebuild the web client.
2. Run the tests. A few examples in the rulebook and in `tools/paper/test_examples.py` quote numbers.
3. Tune the weights again. Master refuses to load until it has been trained on the new numbers; the other bots keep working.
4. Old saved games and replays are refused, because they would not replay correctly.

## Rules for working here

- Run it before saying it works. Report real numbers, including bad ones.
- Never weaken a test to make it pass. Say what failed.
- Small commits, one idea each.
- The game is original. Do not copy names, numbers, maps, art or rules text from any published game.
- The rulebook decides what is correct. If code and rulebook disagree, fix the code, or change the rulebook on purpose and record it in `docs/DECISIONS.md`.
- Bots and clients only ever get `observation(player)`. The seed, the deck order, the cards put aside and other hands never leave the server.
- Write docs and in-game text in plain words, with sentence case headings and no em dashes.
