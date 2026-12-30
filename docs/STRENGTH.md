# How strong the bots are

Made by `tools/arena/strength.py` on a aarch64 machine with 2 cores, with game data bb7ebf7ae40f. Every deal is played twice with the seats swapped. A bot counts as stronger only when the whole 95% interval is above 50%.

## Two players, head to head

| Pairing | Games | First bot wins | 95% interval | Elo difference | Average points | Shown to be stronger |
| --- | --- | --- | --- | --- | --- | --- |
| Greedy v Random | 500 | 99.6% | 98.6% to 100.0% | +958 (+733 to +1600) | 64 to -19 | yes |
| Planner v Greedy | 500 | 94.0% | 91.6% to 96.1% | +478 (+414 to +556) | 128 to 89 | yes |
| Expert v Planner | 500 | 92.8% | 90.2% to 95.1% | +444 (+385 to +516) | 148 to 115 | yes |
| Master v Expert | 500 | 64.2% | 59.9% to 68.3% | +101 (+70 to +133) | 154 to 147 | yes |

Expert and Master had 40 thousandths of a second per action here, on one core. In the game they get far longer, so both play better than this against people. The comparison between them is at equal time.

Adding the steps up gives this ladder: Random 0, Greedy 958, Planner 1436, Expert 1880, Master 1981. The Random step is only a lower bound, because Greedy won every game or nearly every game.

## Four players, two of each bot at the table

| Pairing | Games | First bot wins | 95% interval | Elo difference | Average points | Shown to be stronger |
| --- | --- | --- | --- | --- | --- | --- |
| Greedy v Random | 500 | 100.0% | 99.2% to 100.0% | +1600 (+846 to +1600) | 64 to -10 | yes |
| Planner v Greedy | 500 | 86.8% | 83.5% to 89.6% | +327 (+282 to +375) | 104 to 83 | yes |
| Expert v Planner | 500 | 64.3% | 60.0% to 68.7% | +102 (+70 to +136) | 109 to 102 | yes |
| Master v Expert | 500 | 82.2% | 78.6% to 85.6% | +266 (+226 to +309) | 128 to 113 | yes |

A win counts for the kind of bot that won, so 50% is even. Expert and Master had 25 thousandths of a second per action.

## The levels in the lobby

| Pairing | Games | First bot wins | 95% interval |
| --- | --- | --- | --- |
| Medium v Easy | 500 | 92.2% | 89.5% to 94.6% |
| Hard v Medium | 500 | 99.4% | 98.2% to 100.0% |

Hard also had 40 thousandths of a second here. In the lobby it gets most of a second.
