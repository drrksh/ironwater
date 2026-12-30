# Design decisions

Newest at the bottom. Each entry says what was chosen and why.

## Phase 1, 30 December 2026

1. Fuel and ore sources are a free choice. The player picks a connected building or the market for each unit. This makes using a rival's stock a real decision, and it means there is no "nearest source" rule to learn.
2. The market can be used from anywhere, with a porter fee when the site is not connected to a demand house. Without this, first turns had many illegal moves that a new player would not understand.
3. Collieries and forges ship to the market through the Sell action, not automatically. Players control the timing.
4. Tea from a rival's teahouse costs 2 cowries, paid to the owner. A flask per era lets everyone make a first sale before any teahouse exists.
5. Stalls fill up after three sales and pay less each time. This makes players race for good stalls.
6. Loans come in notes of 12 cowries for 1 income, up to three per action. The bank closes for the last three Rail rounds, because a loan that late costs almost no income.
7. The hand is 6 cards. It was 7 in the first draft, but the paper test showed that with an odd hand some players run out of cards before others at the end of an era. The validator now insists on an even number.
8. The high-water round is an addition that the brief did not ask for. Adrita approved it on 30 December 2026. It gives the monsoon setting an effect on play. Setting `high_water_round: 0` in `data/economy.yaml` removes it.
9. Rounds per era are 9, 9 and 8 for 2, 3 and 4 players. That is 35, 35 and 31 actions per player.
10. Two and three player games close regions of the map so that players still meet each other.
11. Data files are YAML because they can carry comments. Python reads them and passes plain values to the C++ engine, so the engine never touches files.
12. In the engine, long actions will be split into small steps (choose a source, make one sale, stop selling). The state remembers which step it is in. This keeps the list of legal actions short, which the bots need.
13. Undo works until you end your turn, because cards are only drawn at that point and nothing hidden is shown before then.
14. The rulebook's tables and numbers are generated from the data files so they cannot drift apart. Its worked examples are also run as tests.

## What the paper test found (phase 1, before the balance pass)

`tools/paper/paper_sim.py` plays the rules in slow Python with a simple bot that looks at one turn at a time. Raw output is in `docs/paper_test.txt`. It is a sanity check. The proper balance pass is phase 6.

First draft of the numbers, 40 games per player count: players borrowed 9 to 11 notes each, glassworks were almost never built, and the ore market stayed full so forges had no purpose. Raising income, stopping the free market refills and making glassworks cheaper fixed most of that. Links then made up more than half of all points, so house and glassworks link values were lowered.

Current numbers, 100 games per player count:

| | 2 players | 3 players | 4 players |
| --- | --- | --- | --- |
| Average winning score | 102 | 117 | 104 |
| Average score | 93 | 100 | 87 |
| Share of points from links | 44% | 45% | 46% |
| Notes borrowed per player | 5.1 | 5.2 | 5.5 |
| Wins by first turn order seat | 55, 45 | 30, 28, 42 | 16, 29, 28, 27 |

Things to watch in phase 6:

- In 4 player games the first seat won 16 of 100, where 25 would be fair. It could be chance or a real weakness. It needs far more games with a better bot.
- Links are still a large share of the score.
- Kilns are rarely sold in the River era.
- The fuel market is close to empty from the middle of the Rail era with 3 or 4 players. That may be good tension or may be too harsh.
- The bot ends the middle of the Rail era with 40 cowries unspent. This is probably the bot, not the rules.

6,000 random games also ran to the end with no crash, no negative stock and no player short of cards. The brief's test of 100,000 random games will be run on the real engine in phase 2.

## Phases 2 to 5, 30 and 31 December 2026

15. The engine state is 744 bytes with no pointers, so a copy is a plain memory copy. Copying costs about a hundredth of a microsecond, which the search depends on.
16. The engine has a separate End turn step after the last action. It is what makes undo safe: cards are only drawn when it is taken.
17. The bots are written in C++ and live in `bots/`. Every bot function takes an `Obs` (one seat's view). There is no way to hand one the full game.
18. Wildcards are taken face up, so everyone can see who holds one. The rulebook already says this.
19. Saved games stay on the server, because the file has the seed in it. Players get the file only when the game is over.
20. Bots decide one action at a time. If a person leaves in the middle of an action, a bot can finish it from exactly there.
21. Expert keeps its opponents' choices as separate branches of the tree and scores each one from that opponent's own point of view. It plays the next three rounds out quickly before judging a position. Judging straight away was much weaker (31% wins in 120 games), and playing to the very end was weaker at equal time (34%).
22. The built web client (`web/dist`) is kept in the repository, so players do not need Node.
23. `run.py` falls back to the compiler inside the `ziglang` Python package when a computer has none. Tested on Linux only.
24. Player colours are backed up by shapes (circle, square, diamond, triangle), so the game can be played without telling colours apart.

## Phase 6: balance pass

Measured with 1,500 games per player count, tuned Planner bots in every seat, then checked with Expert. Raw output is in `docs/results/`.

Seats: fair. With 2 and 3 players every seat was within the margin of error. The low first-seat number from phase 1 was chance.

Two problems. Players borrowed 12 to 13 notes each per game, and Expert did the same, so the loans were simply too good. Glassworks were built a third as often as forges.

| Changed | Before | After |
| --- | --- | --- |
| Loan notes per action | up to 3 | up to 2 |
| Cash per note | 12 | 10 |
| Bank closes in the Rail era | last 3 rounds | last 4 rounds |
| Starting cash | 22 | 26 |
| Points lost per unpaid cowrie | 2 | 1 |
| Forge income, tiers 1 and 2 | +3 | +2 |
| Glassworks tier 2 | 13 cowries, 6 points, link value 1 | 12 cowries, 7 points, link value 2 |
| Glassworks tier 3 | 17 cowries, 2 fuel, 10 points | 16 cowries, 1 fuel, 12 points |

The unpaid-interest change is for new players, who could otherwise fall into a hole of 16 lost points a round.

After the change, with weights tuned again on the new numbers (4,000 games per player count):

| Per player | Before (2, 3, 4 players) | After (2, 3, 4 players) |
| --- | --- | --- |
| Notes borrowed | 12.5, 12.9, 12.3 | 6.5, 5.8, 5.7 |
| Forges built in the River era | 1.7, 1.4, 1.1 | 1.3, 1.2, 0.9 |
| Glassworks built in the River era | 0.2, 0.4, 0.3 | 0.5, 0.6, 0.4 |
| Share of points from links | 39%, 41%, 41% | 43%, 44%, 45% |

Seats after the change are fair at every player count. With 4 players the four seats won 24.0%, 25.0%, 25.1% and 25.9% of 4,000 games.

One thing is still open. Master, the strongest bot, builds few looms: 0.4 per player in the River era and 0.3 in the Rail era, less than any other building (240 games). Looms are probably a little weak at the top level. It was left alone because any change to the numbers means training Master again. A good first try would be tier 2 and 3 looms at 2 cowries less.

## Phase 7: Master

25. The network is small on purpose (32 numbers per town, two rounds of message passing), because it is asked for an opinion thousands of times per move. It is written out by hand in `bots/net.hpp`. The ONNX file is exported as well, and a test checks that PyTorch, ONNX and the C++ version give the same answers.
26. The network predicts how far the Planner's estimate is from the final score, so it starts from what the Planner already knows.
27. Master ships. After six generations of training (about 1.5 hours on two processor cores) it won 64.2% of 500 two player games against Expert at equal thinking time, with a 95% interval of 59.9% to 68.3%. The full table is in `docs/STRENGTH.md`. More training on a faster machine would probably make it stronger still.
28. If the numbers in `data/` change, Master no longer fits the game. It then disappears from the lobby, and the other levels keep working.
