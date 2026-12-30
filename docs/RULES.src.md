# Ironwater rules

Version 0.1, waiting for approval. Every number in this book comes from the files in `data/`. The tables are generated from those files, so a balance change never leaves the rules out of date.

The monsoon has gone, the river is high, and four families want to be the ones who bring industry to the delta. You build collieries, looms and glassworks, connect them by boat and later by rail, and sell what they make to the demand houses at the edges of the map. The game is for 2 to 4 players, and any seat can be a bot. The highest score at the end wins.

![The delta](map.svg)

## The idea in one minute

You play cards to put buildings on the map. A new building is only a promise: it scores nothing until it is established. A colliery, forge or teahouse becomes established when everything it holds has been used up, by anyone. A loom, kiln or glassworks becomes established when you sell its goods.

Established buildings raise your income at once and score points at the end of each era. Your links score too, and they score more when the towns at their ends are full of established buildings, whoever owns them. That is why helping a neighbour is often good for you.

There are two eras. In the River era you link towns with boats. Then the boats and the oldest buildings are cleared away, and the Rail era starts on what is left.

## Words used in these rules

A **town** has two or three **sites**. Each site holds one building and lists the industries allowed there.

Two places are **connected** if you can travel between them along links that have already been laid. It does not matter who owns the links or how many there are. You may travel through demand houses. A town is always connected to itself.

Your **network** is every town where you own a building, plus every place at either end of a link you own.

**Fuel** and **ore** are used up when you build. **Tea** is used up when you sell goods and when you lay some railways. Money is counted in **cowries**.

## Setting up

1. Open the map for your number of players. Regions, routes and demand houses that are closed are not used, and a route is closed if either of its ends is.

<!-- table:setup -->
<!-- end -->

2. Fill the fuel and ore markets to their starting levels (see "Fuel and ore").
3. Shuffle the demand tokens and put one on each stall of the open demand houses. Give each open house one random bonus. All of these are public.
4. Each player takes {economy.start_cash} cowries, income {economy.start_income}, {economy.flasks_per_era} tea flask, {economy.links.tokens_per_player} link tokens and a full set of building tiles.
5. Shuffle the deck. Without looking, put cards aside until exactly the number in the table is left. Nobody gets to look at the cards put aside.
6. Deal {cards.hand_size} cards to each player and choose a random turn order.

## A round

Players take turns in turn order. On your turn you take {economy.actions_per_turn} actions, which can be the same action twice. In the very first round of the game each player takes only {economy.actions_first_round}.

Every action costs you one card from your hand. Only Build cares which card it is. For the other actions you can discard anything, wildcards included. Discarded cards are public.

When your actions are done, draw back up to {cards.hand_size} cards. Once the deck is empty you stop drawing, and the era ends when every hand is empty. The deck is cut so that everyone runs out in the same round.

When all players have had a turn:

1. Work out the new turn order. The player who spent the least this round goes first next round, and the one who spent the most goes last. Players who spent the same keep their current order. Money paid to another player for tea counts as spent.
2. Everyone collects their income in cowries. If your income is negative you pay instead. For each cowrie you cannot pay you lose {abs:economy.unpaid_interest_points} points, and points can go below zero. Skip this step in the final round of the game.

## The seven actions

### Build

Put your lowest remaining tile of one industry on an empty site that allows it.

The card decides where you can build:

- A town card lets you build any industry that the named town allows. The town does not have to be in your network.
- An industry card lets you build that industry in any town in your network. If you have nothing on the map, you may build it anywhere.
- A wild town card works as any town card, and a wild industry card as any industry card.

Pay the cost in cowries and supply the fuel and ore. They must be able to reach the town you are building in. Then place the tile. A new colliery, forge or teahouse gets its full stock of fuel, ore or tea.

In the River era you can own {economy.own_buildings_per_town.river} building per town. In the Rail era you can own {economy.own_buildings_per_town.rail}.

You may also build on top of your own building if the new one is the same industry and a higher tier. The old tile leaves the game along with anything still stored on it. You keep the income it gave you, but it will not score again. You can never build over another player.

Tier 1 tiles cannot be built in the Rail era. If one is still on top of your pile when rail arrives, you have to clear it away with Upgrade before you can build that industry.

### Link

Lay a link on an open route that has none. One end must be in your network, unless you have nothing on the map, in which case you can start anywhere. Each route holds one link, and each player has {economy.links.tokens_per_player} link tokens per era.

In the River era a boat link costs {economy.links.river.cost} cowries and you lay {economy.links.river.per_action} per action.

In the Rail era you may lay one or two links with a single action. The first costs {economy.links.rail.cost.0} cowries and the second {economy.links.rail.cost.1}. Each also uses {economy.links.rail.fuel} fuel. On routes marked "+tea" the crew needs feeding, so the link uses {economy.links.rail.tea_if_long} tea as well. The fuel and tea must be able to reach either end of the new link, and the link itself counts as already laid when you check. Finish the first link before you start the second.

### Upgrade

Throw away one or two of your unbuilt tiles to reach better ones. Always take the lowest tile of an industry. Both can come from the same industry. Each tile thrown away uses {economy.upgrade.ore_per_tile} ore, which must be able to reach your network.

### Sell

Make as many sales as you like with this one action, in any order. You must make at least one. There are two kinds.

You can sell goods. Choose one of your looms, kilns or glassworks that is not yet established, and a demand house it is connected to. The house needs a stall that wants those goods (or wants anything) and is not full. Use the amount of tea shown on the tile. The stall pays you {demand.stall_pays.0} cowries if this is its first sale of the era, {demand.stall_pays.1} for the second and {demand.stall_pays.2} for the third, and then it is full. Your building is now established. If this is the first sale of the era to that house, take its bonus.

You can also ship stock. Choose one of your collieries or forges that is connected to a demand house, and move any number of its units into empty spaces in the market. Each unit goes into the dearest empty space and pays you the price printed there. If that empties the building, it is established.

### Borrow

Take 1 to {economy.loans.max_notes} notes. Each note gives you {economy.loans.cash_per_note} cowries now and lowers your income by {abs:economy.loans.income_per_note} for the rest of the game. Notes cannot be paid back. You cannot borrow below an income of {economy.income_min}. The bank closes for the last {economy.loans.closed_last_rail_rounds} rounds of the Rail era.

### Scout

Discard one extra card as well as the usual one, then take a wild town or a wild industry card. You can only Scout if you have no wildcard in your hand. Wildcards never run out.

### Pass

Discard a card and do nothing.

## Fuel and ore

When you need fuel or ore, choose a source for each unit separately. There are two kinds of source, and you are free to use either.

The first is any colliery (for fuel) or forge (for ore) that is connected to where the unit is needed. It can belong to anyone, and it is free. Taking the last unit establishes the building for its owner, so using a rival's coal saves you money but may hand them income and points.

The second is the market. Take the cheapest unit there and pay its price, so each purchase makes the next one dearer. When the market is empty you can still buy at the last price in the table. If the place where you need the unit is not connected to an open demand house, porters carry it in and you pay {economy.market.porterage} extra per unit.

<!-- table:market -->
<!-- end -->

"Where the unit is needed" is the town for Build, either end of the new link for Link, and any place in your network for Upgrade. If you have no network yet, you can only Upgrade with ore from the market, and you pay the porters.

The markets do not refill by themselves. They fill when players ship stock. At the start of the Rail era each market that has fallen below its starting level is topped back up to it.

## Tea

You can take each unit of tea from:

- a teahouse of yours that is connected to where the tea is needed, for free
- another player's connected teahouse, paying its owner {economy.opponent_tea_fee} cowries
- your own tea flask, which works anywhere

When you sell, the tea must reach the town of the building that is selling. When you lay rail, it must reach either end of the new link. A teahouse is established when its last tea is taken. You get {economy.flasks_per_era} flask at the start of each era, and unused flasks are lost when the era ends.

## High water

Round {economy.high_water_round} of each era is the high-water round. Everybody knows it is coming.

In the River era the boats run fast: a Link action lays up to {economy.links.river.per_action_high_water} boat links instead of one, at the normal price for each.

In the Rail era the low ground floods: no rail can be laid on routes marked "low" during that round. Rail already laid there is safe.

## End of an era

Score in this order:

1. Links. Each of your links scores the total link value of all established buildings in the towns at its two ends, whoever owns them. An end at a demand house is worth {demand.house_link_value}.
2. Buildings. Each of your established buildings scores its points. Buildings that are not established score nothing.

After the River era, take away all links and every tier 1 building, established or not. Buildings of tier 2 and above stay with their stock, and can score again at the end of the Rail era. Everyone keeps their cash, income and unbuilt tiles. Then:

1. Top up the markets.
2. Shuffle all the demand tokens and bonuses and deal new ones to the open houses. All stalls are empty again.
3. Take back your link tokens and one new tea flask.
4. Shuffle the whole deck, including the cards put aside earlier. Cut it to the Rail number and deal {cards.hand_size} cards each. Used wildcards do not go in.

Turn order carries over from the last round of the River era.

After the Rail era is scored, the player with the most points wins. If there is a tie, the higher income wins, then the most cash. If it is still tied, the win is shared. Money left over is worth nothing else.

## Industries

Income is what you gain when the building is established. Income can never go above {economy.income_max}.

<!-- table:industries -->
<!-- end -->

## Demand houses

Each open house has {demand.stalls_per_house} stalls. A "shut" stall buys nothing this era.

<!-- table:demand -->
<!-- end -->

Each house also gets one of these bonuses per era, for whoever sells there first:

<!-- table:bonuses -->
<!-- end -->

## The deck

<!-- table:cards -->
<!-- end -->

## Examples

### A first turn

Asha has 22 cowries. She plays the Old Ferry card and builds a tier 1 loom for 10, which leaves her with 12. Next round she lays a boat link from Old Ferry to Hill Fair for 3, leaving 9, and then uses Sell. Hill Fair has a cloth stall, and she uses her tea flask. The stall pays 4 for its first sale, so she has 13. The loom is established and her income goes up by 3. She was first to sell at Hill Fair, so she also takes its bonus.

### Using a rival's coal

Ben wants to build a tier 2 loom at Miller's Rest. It costs 14 cowries and 1 fuel. Miller's Rest is connected to Asha's tier 1 colliery at Cinderfall, which has 1 fuel left. If Ben takes it, he pays nothing for fuel, but Asha's colliery is established: her income goes up by 3 and she will score the colliery at the end of the era. If he buys from the market instead, he pays the market price, plus 2 for porters unless Miller's Rest is connected to an open demand house.

### Scoring a link

At the end of the River era, Asha owns the link from Old Ferry to Miller's Rest. Old Ferry has her established tier 1 loom (link value 1) and Ben's established tier 1 teahouse (link value 2). Miller's Rest has Ben's tier 2 loom, which he has not sold from, so it counts for nothing. Asha's link scores 3 points. Ben scores nothing for the link, but he scores his teahouse.

## What each player can see

Everything on the table is public: the map, cash, income, points, unbuilt tiles, markets, stalls, bonuses, the discard pile, the action log, how many cards each player holds and who has taken a wildcard. The only secrets are the cards in other players' hands, the order of the deck and the cards put aside at the start of an era. Bots see exactly what a person in the same seat would see.
