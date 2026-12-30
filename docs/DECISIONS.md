# Design decisions

Newest at the bottom. Each entry says what was chosen and why. "Open" means Adrita should confirm it.

## Phase 1, 30 December 2026

1. Fuel and ore sources are a free choice. The player picks a connected building or the market for each unit. This makes using a rival's stock a real decision, and it means there is no "nearest source" rule to learn.
2. The market can be used from anywhere, with a porter fee when the site is not connected to a demand house. Without this, first turns had many illegal moves that a new player would not understand.
3. Collieries and forges ship to the market through the Sell action, not automatically. Players control the timing.
4. Tea from a rival's teahouse costs 2 cowries, paid to the owner. A flask per era lets everyone make a first sale before any teahouse exists.
5. Stalls fill up after three sales and pay less each time. This makes players race for good stalls.
6. Loans come in notes of 12 cowries for 1 income, up to three per action. The bank closes for the last three Rail rounds, because a loan that late costs almost no income.
7. The hand is 6 cards. It was 7 in the first draft, but the paper test showed that with an odd hand some players run out of cards before others at the end of an era. The validator now insists on an even number.
8. Open: the high-water round is an addition that the brief did not ask for. It gives the monsoon setting an effect on play. Setting `high_water_round: 0` in `data/economy.yaml` removes it.
9. Rounds per era are 9, 9 and 8 for 2, 3 and 4 players. That is 35, 35 and 31 actions per player.
10. Two and three player games close regions of the map so that players still meet each other.
11. Data files are YAML because they can carry comments. Python reads them and passes plain values to the C++ engine, so the engine never touches files.
12. In the engine, long actions will be split into small steps (choose a source, make one sale, stop selling). The state remembers which step it is in. This keeps the list of legal actions short, which the bots need.
13. Undo works until you end your turn, because cards are only drawn at that point and nothing hidden is shown before then.
14. The rulebook's tables and numbers are generated from the data files so they cannot drift apart. Its worked examples are also run as tests.

## What the paper test found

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
