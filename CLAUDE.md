# Ironwater: notes for whoever works on this next

A browser game for 2 to 4 players about building industry in a river delta, with strong bots. The full brief is in `docs/BRIEF.md`, the rules in `docs/RULES.md`, progress in `docs/PLAN.md` and design choices in `docs/DECISIONS.md`.

## Status

Phase 1 (rules and data) is waiting for approval. Do not start the engine until it is approved.

## Layout

- `data/` holds every number in the game. No balance number may be written in code.
- `docs/RULES.src.md` is the rulebook text. `docs/RULES.md` is generated from it, so never edit that one.
- `tools/validate_data.py` checks that the data files agree with each other.
- `tools/paper/` is a slow Python model of the rules, used to sanity check numbers. It is not the engine and its bot is not one of the game's bots.
- `engine/`, `server/`, `web/`, `bots/` and `tools/arena/` do not exist yet.

## Commands

```
python3 tools/validate_data.py            # after any change in data/
python3 tools/build_rules.py              # rebuild docs/RULES.md (add --check to only test it)
python3 tools/draw_map.py                 # redraw docs/map.svg
python3 tools/paper/test_examples.py      # the rulebook's examples
python3 tools/paper/paper_sim.py 100      # 100 paper games at 2, 3 and 4 players
```

They need Python 3.11 or newer and PyYAML.

## Rules for working here

- Run it before saying it works. Report real numbers, including bad ones.
- Never weaken a test to make it pass. Say what failed.
- Small commits, one idea each.
- The game is original. Do not copy names, numbers, maps, art or rules text from any published game.
- The rulebook decides what is correct. If code and rulebook disagree, fix the code, or change the rulebook on purpose and record it in `docs/DECISIONS.md`.
- Bots and clients only ever get `observation(state, player)`. The seed, the deck order, the cards put aside and other hands never leave the server.
- Write docs and in-game text in plain words, with sentence case headings and no em dashes.
