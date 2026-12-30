"""Every action and edge case in docs/RULES.md. Section names follow the rulebook."""
import pytest
from helpers import *
RK = card("rookscar")

# ---- setting up
@pytest.mark.parametrize("n,cards", [(2, 34), (3, 51), (4, 60)])
def test_setup(n, cards):
    g = Game(n, 3); v = g.full_view()
    assert v["deck"] + sum(s["cards"] for s in v["seats"]) == cards and all(s["cards"] == 6 for s in v["seats"])
    assert all((s["cash"], s["income"], s["flasks"], s["tokens"]) == (ECO["start_cash"], 0, 1, 12) for s in v["seats"])
    assert [m["units"] for m in v["market"]] == [10, 7] and v["actions_left"] == 1
    houses = {2: 3, 3: 4, 4: 5}[n]
    assert sum(b >= 0 for b in v["bonuses"]) == houses and len({b for b in v["bonuses"] if b >= 0}) == houses
def test_same_seed_same_game():
    assert Game(4, 99).raw() == Game(4, 99).raw() != Game(4, 98).raw()
def test_illegal_action_is_refused():
    t = T(); before = t.g.raw()
    with pytest.raises(Exception): t.g.apply(act(BUILD, 0, IND["loom"], RK))
    with pytest.raises(Exception): t.g.apply(12345678)
    assert t.g.raw() == before

# ---- build
def test_town_card_ignores_network():
    t = T(hand=("saltpan",) * 6).build("rookscar", 0, 0, "colliery", 1, 3)
    assert t.can(BUILD, site("saltpan", 1), IND["colliery"], card("saltpan")) and not t.can(BUILD, site("rookscar", 1), IND["forge"], card("saltpan"))
def test_industry_card_needs_network():
    t = T(hand=("loom",) * 6).build("rookscar", 0, 0, "colliery", 1, 3)
    assert not t.can(BUILD, site("old_ferry", 0), IND["loom"], card("loom"))
    t.link("rookscar", "weir_end", 0)
    assert t.can(BUILD, site("weir_end", 1), IND["loom"], card("loom")) and not t.can(BUILD, site("old_ferry", 0), IND["loom"], card("loom"))
def test_industry_card_anywhere_when_nothing_on_the_map():
    t = T(hand=("loom",) * 6); assert len([a for a in t.g.legal_actions() if a & 255 == BUILD]) == 10     # ten loom sites at 2 players
def test_wildcards():
    t = T(hand=("wt",) + ("rookscar",) * 5).build("rookscar", 0, 0, "colliery", 1, 3)
    assert t.can(BUILD, site("old_ferry", 0), IND["loom"], WILD_TOWN)
    t = T(hand=("wi",) + ("rookscar",) * 5).build("rookscar", 0, 0, "colliery", 1, 3)
    assert not t.can(BUILD, site("old_ferry", 0), IND["loom"], WILD_IND)
    t.link("rookscar", "weir_end", 0); assert t.can(BUILD, site("weir_end", 1), IND["kiln"], WILD_IND)
def test_build_pays_and_places():
    t = T().do(BUILD, site("rookscar", 0), IND["colliery"], RK)
    assert t.me()["cash"] == 94 and t.me()["spent"] == 6 and t.me()["cards"] == 5 and t.v["actions_left"] == 1
    b = t.at("rookscar", 0); assert (b["owner"], b["tier"], b["stock"], b["est"]) == (0, 1, 3, False) and t.me()["tiles"][0] == (1, 2, 2)
def test_site_must_allow_the_industry():
    t = T(); assert not t.can(BUILD, site("rookscar", 0), IND["forge"], RK) and t.can(BUILD, site("rookscar", 1), IND["forge"], RK)
def test_one_building_per_town_in_river_two_in_rail():
    t = T().build("rookscar", 0, 0, "colliery", 2, 4); assert not t.can(BUILD, site("rookscar", 1), IND["forge"], RK)
    t = T(era="rail").build("rookscar", 0, 0, "colliery", 2, 4); t.g._set_tiles(0, IND["forge"], [0, 2, 1])
    assert t.can(BUILD, site("rookscar", 1), IND["forge"], RK)
    t = T(era="rail", hand=("lanternquay",) * 6).build("lanternquay", 0, 0, "loom", 2).build("lanternquay", 1, 0, "loom", 2)
    assert not any(a & 255 == BUILD and parts(a)[1] == site("lanternquay", 2) for a in t.g.legal_actions())
def test_replace_own_lower_tier_only():
    t = T().build("rookscar", 0, 0, "colliery", 1, 2); assert not t.can(BUILD, site("rookscar", 0), IND["colliery"], RK)      # same tier
    t.g._set_tiles(0, IND["colliery"], [0, 2, 2]); assert t.can(BUILD, site("rookscar", 0), IND["colliery"], RK)
    t.do(BUILD, site("rookscar", 0), IND["colliery"], RK); assert t.at("rookscar", 0)["tier"] == 2 and t.at("rookscar", 0)["stock"] == 4
    t = T().build("rookscar", 0, 1, "colliery", 1, 2); t.g._set_tiles(0, IND["colliery"], [0, 2, 2])
    assert not t.can(BUILD, site("rookscar", 0), IND["colliery"], RK)                                                            # a rival's
def test_replacing_keeps_income():
    t = T().build("rookscar", 0, 0, "colliery", 1, 0, True); t.g._set_player(0, 50, 3, [RK] * 6); t.g._set_tiles(0, IND["colliery"], [0, 2, 2])
    t.do(BUILD, site("rookscar", 0), IND["colliery"], RK); assert t.me()["income"] == 3 and t.me()["era_buildings"] == 0
def test_tier_one_cannot_be_built_in_rail():
    t = T(era="rail"); assert not t.can(BUILD, site("rookscar", 0), IND["colliery"], RK)
    t.g._set_tiles(0, IND["colliery"], [0, 2, 2]); assert t.can(BUILD, site("rookscar", 0), IND["colliery"], RK)
def test_too_poor_to_build_counts_materials():
    # tier 1 forge: 7 cowries and 1 fuel. Fuel is 2 on the market plus 2 for porters.
    for cash, ok in ((10, False), (11, True)):
        t = T(cash=cash); assert t.can(BUILD, site("rookscar", 1), IND["forge"], RK) == ok

# ---- fuel and ore
def test_source_is_a_free_choice():
    t = T(hand=("rookscar",) * 6).build("tallow_hill", 0, 0, "colliery", 1, 2).build("weir_end", 0, 1, "colliery", 1, 1).link("rookscar", "tallow_hill", 0).link("rookscar", "weir_end", 1)
    t.do(BUILD, site("rookscar", 1), IND["forge"], RK)
    assert t.v["phase"] == "source" and {a for a, _ in t.options(SOURCE)} == {site("tallow_hill", 0), site("weir_end", 0), MARKET}
    t.do(SOURCE, site("weir_end", 0))
    assert t.at("weir_end", 0)["est"] and t.me(1)["income"] == 3 and t.me(0)["cash"] == 93 and t.at("rookscar", 1)["stock"] == 3
def test_unconnected_colliery_cannot_be_used():
    t = T().build("tallow_hill", 0, 0, "colliery", 1, 2).do(BUILD, site("rookscar", 1), IND["forge"], RK)
    assert t.options(SOURCE) == [(MARKET, 0)]
def test_market_price_and_porters():
    t = T().do(BUILD, site("rookscar", 1), IND["forge"], RK).do(SOURCE, MARKET); assert t.me()["cash"] == 100 - 7 - 2 - 2
    t = T(hand=("cinderfall",) * 6).link("cinderfall", "hill_fair", 1).do(BUILD, site("cinderfall", 1), IND["forge"], card("cinderfall")).do(SOURCE, MARKET)
    assert t.me()["cash"] == 100 - 7 - 2 and t.v["market"][0]["units"] == 9
def test_market_gets_dearer_and_never_runs_out():
    t = T(hand=("cinderfall",) * 6).link("cinderfall", "hill_fair", 1); t.g._set_tiles(0, IND["kiln"], [0, 0, 1]); t.g._set_market(1, 7)
    t.do(BUILD, site("cinderfall", 2), IND["kiln"], card("cinderfall"))
    for _ in range(3): t.do(SOURCE, MARKET)
    assert t.me()["cash"] == 100 - 22 - 6 - 8 - 8 and t.v["market"][0]["units"] == 0
def test_cannot_strand_yourself_with_a_dear_source():
    # 3 fuel needed, 2 free ones nearby, and only enough money to buy one
    t = T(cash=24, hand=("cinderfall",) * 6).link("cinderfall", "hill_fair", 1).link("cinderfall", "tallow_hill", 1).build("tallow_hill", 0, 1, "colliery", 1, 2)
    t.g._set_tiles(0, IND["kiln"], [0, 0, 1]); t.do(BUILD, site("cinderfall", 2), IND["kiln"], card("cinderfall"))
    t.do(SOURCE, MARKET); assert t.me()["cash"] == 0 and t.options(SOURCE) == [(site("tallow_hill", 0), 0)]

# ---- link
def test_boat_link():
    t = T().build("rookscar", 0, 0, "colliery", 1, 3)
    assert t.can(LINK, route("rookscar", "tallow_hill"), 0, RK) and not t.can(LINK, route("old_ferry", "hill_fair"), 0, RK)
    assert not t.can(LINK, route("rookscar", "cinderfall"), 0, RK)                       # rail only
    t.do(LINK, route("rookscar", "tallow_hill"), 0, RK); assert t.me()["cash"] == 97 and t.me()["tokens"] == 11 and t.v["phase"] == "main" and t.v["actions_left"] == 1
    assert not t.can(LINK, route("rookscar", "tallow_hill"), 0, RK) and t.can(LINK, route("tallow_hill", "forkwater"), 0, RK)
def test_first_link_can_start_anywhere_and_closed_routes_stay_closed():
    t = T(); r = {a for a, _ in t.options(LINK)}
    assert route("old_ferry", "hill_fair") in r and route("old_ferry", "heronsgate") not in r and len(r) == 21
def test_no_tokens_no_link():
    t = T().build("rookscar", 0, 0, "colliery", 1, 3); t.g._set_misc(0, 1, 0, 0); assert LINK not in {a & 255 for a in t.g.legal_actions()}
def test_high_water_river_two_boats():
    t = T(rnd=4).build("rookscar", 0, 0, "colliery", 1, 3).do(LINK, route("rookscar", "tallow_hill"), 0, RK)
    assert t.v["phase"] == "more_link" and t.can(STOP); t.do(LINK, route("tallow_hill", "forkwater"))
    assert t.me()["cash"] == 94 and t.v["phase"] == "main" and t.v["actions_left"] == 1 and t.me()["cards"] == 5
def rail(**k):
    t = T(era="rail", **k).build("rookscar", 0, 0, "colliery", 2, 4); return t
def test_rail_costs_and_second_link():
    t = rail().do(LINK, route("rookscar", "tallow_hill"), 0, RK).do(SOURCE, site("rookscar", 0))
    assert t.me()["cash"] == 94 and t.v["phase"] == "more_link"
    t.do(LINK, route("tallow_hill", "cinderfall")).do(SOURCE, site("rookscar", 0)); assert t.me()["cash"] == 85 and t.at("rookscar", 0)["stock"] == 2 and t.v["phase"] == "main"
def test_rail_stop_after_one():
    t = rail().do(LINK, route("rookscar", "tallow_hill"), 0, RK).do(SOURCE, MARKET).do(STOP); assert t.v["actions_left"] == 1 and t.me()["cash"] == 100 - 6 - 4
def test_new_rail_link_counts_as_laid_for_fuel():
    t = T(era="rail").build("rookscar", 1, 0, "forge", 2, 4).build("tallow_hill", 0, 1, "colliery", 2, 1).do(LINK, route("rookscar", "tallow_hill"), 0, RK)
    assert (site("tallow_hill", 0), 0) in t.options(SOURCE)
def test_long_route_needs_tea():
    r = route("rookscar", "nine_wells"); t = rail(); t.g._set_misc(0, 0, 12, 0); assert not t.can(LINK, r, 0, RK)
    t.g._set_misc(0, 1, 12, 0); t.do(LINK, r, 0, RK).do(SOURCE, site("rookscar", 0)); assert t.options(SOURCE) == [(FLASK, 0)]; t.do(SOURCE, FLASK); assert t.me()["flasks"] == 0
    t = rail().build("nine_wells", 0, 1, "teahouse", 2, 1); t.g._set_misc(0, 0, 12, 0); t.do(LINK, r, 0, RK).do(SOURCE, site("rookscar", 0)).do(SOURCE, site("nine_wells", 0))
    assert t.me()["cash"] == 100 - 6 - 2 and t.me(1)["cash"] == 102 and t.at("nine_wells", 0)["est"] and t.me()["spent"] == 8
def test_high_water_rail_closes_low_routes():
    for rnd, ok in ((4, False), (5, True)):
        t = T(era="rail", rnd=rnd).build("forkwater", 0, 0, "forge", 2, 4); assert t.can(LINK, route("forkwater", "lanternquay"), 0, RK) == ok

# ---- upgrade
def test_upgrade_two_tiles():
    t = T().build("rookscar", 1, 0, "forge", 1, 3).do(UPGRADE, IND["loom"], 0, RK).do(SOURCE, site("rookscar", 1))
    assert t.v["phase"] == "more_upgrade"; t.do(UPGRADE, IND["loom"]).do(SOURCE, site("rookscar", 1))
    assert t.me()["tiles"][IND["loom"]] == (0, 3, 3) and t.v["phase"] == "main" and t.me()["cards"] == 5
def test_upgrade_without_network_uses_porters():
    t = T(cash=5).do(UPGRADE, IND["loom"], 0, RK).do(SOURCE, MARKET); assert t.me()["cash"] == 5 - 3 - 2 and t.v["phase"] == "main"
    assert UPGRADE not in {a & 255 for a in T(cash=4).g.legal_actions()}
def test_upgrade_can_empty_an_industry():
    t = T(); t.g._set_tiles(0, IND["kiln"], [0, 0, 0]); assert (IND["kiln"], 0) not in t.options(UPGRADE)

# ---- sell
def seller(**k):
    t = T(**k).build("old_ferry", 0, 0, "loom", 1).link("old_ferry", "hill_fair", 0); t.g._set_demand(0, [CLOTH, SHUT], [0, 0], -1); return t
def test_sell_goods():
    t = seller().do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, FLASK)
    assert t.me()["cash"] == 104 and t.me()["income"] == 3 and t.at("old_ferry", 0)["est"] and t.v["stalls"][0][0] == (CLOTH, 1) and t.v["phase"] == "main"
@pytest.mark.parametrize("sold,pay", [(0, 4), (1, 2), (2, 0)])
def test_stall_payments(sold, pay):
    t = seller(); t.g._set_demand(0, [ANY, SHUT], [sold, 0], -1); t.do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, FLASK); assert t.me()["cash"] == 100 + pay
@pytest.mark.parametrize("goods,sold", [([POTTERY, GLASS], [0, 0]), ([SHUT, SHUT], [0, 0]), ([CLOTH, ANY], [3, 3])])
def test_no_stall_no_sale(goods, sold):
    t = seller(); t.g._set_demand(0, goods, sold, -1); assert "sell" not in t.kinds()
def test_no_tea_no_sale():
    t = seller(); t.g._set_misc(0, 0, 11, 0); assert "sell" not in t.kinds()
    t.build("cinderfall", 0, 1, "teahouse", 1, 1); assert "sell" not in t.kinds()        # not connected
    t.link("cinderfall", "hill_fair", 1); assert "sell" in t.kinds()                       # connected through the demand house
def test_not_connected_no_sale():
    t = T().build("old_ferry", 0, 0, "loom", 1); t.g._set_demand(0, [CLOTH, ANY], [0, 0], -1); assert "sell" not in t.kinds()
def test_tea_fee_must_be_affordable():
    t = seller(cash=1).build("cinderfall", 0, 1, "teahouse", 1, 1).link("cinderfall", "hill_fair", 1); t.g._set_misc(0, 0, 11, 0); assert "sell" not in t.kinds()
    t.g._set_player(0, 2, 0, [RK] * 6); t.do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, site("cinderfall", 0)); assert t.me()["cash"] == 4 and t.me(1)["cash"] == 3
def test_ship_stock():
    t = T().build("cinderfall", 0, 0, "colliery", 1, 3).link("cinderfall", "hill_fair", 0); t.g._set_market(3, 7)
    t.do(SELL, 0, 0, RK).do(SHIP, site("cinderfall", 0), 2); assert t.me()["cash"] == 108 and t.v["market"][0]["units"] == 5 and t.can(STOP)
    t.do(SHIP, site("cinderfall", 0), 1); assert t.me()["cash"] == 112 and t.at("cinderfall", 0)["est"] and t.me()["income"] == 3 and t.v["phase"] == "main"
def test_ship_needs_room_and_connection():
    t = T().build("cinderfall", 0, 0, "colliery", 1, 3); t.g._set_market(3, 7); assert "sell" not in t.kinds()
    t.link("cinderfall", "hill_fair", 0); t.g._set_market(12, 7); assert "sell" not in t.kinds()
    t.g._set_market(11, 7); t.do(SELL, 0, 0, RK); assert t.options(SHIP) == [(site("cinderfall", 0), 1)]
def test_must_make_one_sale_before_stopping():
    t = seller().do(SELL, 0, 0, RK); assert not t.can(STOP)
B = {b: i for i, b in enumerate(N.bonuses)}
@pytest.mark.parametrize("bonus,field,gain", [("purse", "cash", 4 + 8), ("patron", "points", 4), ("contract", "income", 3 + 2), ("caddy", "flasks", -1 + 2)])
def test_bonuses(bonus, field, gain):
    t = seller(); t.g._set_demand(0, [CLOTH, SHUT], [0, 0], B[bonus]); a = t.me()[field]
    t.do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, FLASK); assert t.me()[field] - a == gain and t.v["bonuses"][0] == -1
def test_workshop_bonus_is_optional():
    for stop in (True, False):
        t = seller(); t.g._set_demand(0, [CLOTH, SHUT], [0, 0], B["workshop"]); t.do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, FLASK); assert t.v["phase"] == "workshop"
        t.do(STOP) if stop else t.do(FREEUP, IND["kiln"]); assert t.me()["tiles"][IND["kiln"]] == ((1, 2, 1) if stop else (0, 2, 1)) and t.v["phase"] == "main"

# ---- borrow, scout, pass
L = ECO["loans"]
def test_borrow():
    k = L["max_notes"]; t = T(cash=0).do(BORROW, k, 0, RK); assert t.me()["cash"] == k * L["cash_per_note"] and t.me()["income"] == k * L["income_per_note"]
    t.g._set_player(0, 0, ECO["income_min"] + 1, [RK] * 6); assert t.options(BORROW) == [(1, 0)]
    t.g._set_player(0, 0, ECO["income_min"], [RK] * 6); assert t.options(BORROW) == []
def test_bank_closes():
    last = 9 - L["closed_last_rail_rounds"]                 # 9 rounds with 2 players
    assert T(era="rail", rnd=last).options(BORROW) and not T(era="rail", rnd=last + 1).options(BORROW) and T(era="river", rnd=9).options(BORROW)
def test_scout():
    t = T(hand=("rookscar", "loom", "loom", "kiln", "forge", "forge")).do(SCOUT, card("loom"), 1, RK); h = t.g.hand(0)
    assert sorted(h) == sorted([card("loom"), card("kiln"), card("forge"), card("forge"), WILD_IND]) and "scout" not in t.kinds()
def test_scout_needs_two_cards():
    t = T(hand=("rookscar",)); assert "scout" not in t.kinds()
def test_pass():
    t = T().do(PASS, 0, 0, RK); assert t.me()["cards"] == 5 and t.v["discards"][RK] == 1

# ---- a round
def finish_round(t):
    while True:
        r = t.v["round"], t.v["era"]
        a = [x for x in t.g.legal_actions() if x & 255 in (PASS, END)]; t.g.apply(a[0])
        if t.v["phase"] == "over" or (t.v["round"], t.v["era"]) != r: return t
def test_turn_order_lowest_spender_first_ties_keep_order():
    t = T(n=4)
    for p, s in enumerate((5, 0, 5, 0)): t.g._set_misc(p, 1, 12, s)
    assert finish_round(t).v["order"] == [1, 3, 0, 2]
def test_income_and_unpaid_interest():
    t = T(); t.g._set_player(0, 1, -4, [RK] * 6); t.g._set_player(1, 10, 5, [RK] * 6); finish_round(t)
    assert (t.me(0)["cash"], t.me(0)["points"]) == (0, 3 * ECO["unpaid_interest_points"]) and t.me(1)["cash"] == 15
def test_opening_round_has_one_action():
    g = Game(2, 5); a = next(x for x in g.legal_actions() if x & 255 == PASS); g.apply(a); assert g.full_view()["phase"] == "end"
    g.apply(act(END)); assert g.full_view()["seats"][g.full_view()["order"][0]]["cards"] == 6

# ---- end of an era
def last_round(era, n=2):
    t = T(n=n, era=era, rnd=9 if n < 4 else 8, hand=("rookscar",) * 2); return t
def test_link_scoring_example_from_the_rulebook():
    t = T().build("old_ferry", 0, 0, "loom", 1, 0, True).build("old_ferry", 1, 1, "teahouse", 1, 0, True).build("millers_rest", 0, 1, "loom", 2).link("old_ferry", "millers_rest", 0)
    assert t.me(0)["era_links"] == 3 and t.me(1)["era_links"] == 0 and t.me(1)["era_buildings"] == 2
def test_house_end_is_worth_one(): assert T().link("old_ferry", "hill_fair", 0).me()["era_links"] == 1
def advance_era(t):
    t.g._set_clock(0, 9, 0, 2, [0, 1])
    # empty the deck by playing on until the era changes
    while t.v["era"] == "river":
        a = [x for x in t.g.legal_actions() if x & 255 in (PASS, END)]
        if not a: break
        t.g.apply(a[0])
        if t.v["round"] > 9: break
    return t
def test_river_to_rail():
    t = T(hand=("rookscar",) * 2).build("rookscar", 0, 0, "colliery", 1, 0, True).build("rookscar", 1, 1, "forge", 2, 2).build("old_ferry", 0, 0, "loom", 2, 0, True).link("old_ferry", "millers_rest", 0)
    t.g._set_market(2, 9); t.g._set_misc(0, 0, 3, 0); advance_era(t); v = t.v
    assert v["era"] == "rail" and v["round"] == 1 and v["actions_left"] == 2 and all(x == -1 for x in v["links"])
    assert t.at("rookscar", 0) is None and t.at("rookscar", 1)["stock"] == 2 and t.at("old_ferry", 0)["est"]
    assert t.me()["points"] == 1 + 7 + 1 and t.me()["tokens"] == 12 and t.me()["flasks"] == 1
    assert [m["units"] for m in v["market"]] == [10, 9] and v["deck"] == 36 - 12 and sum(v["discards"]) == 0
def test_game_end_no_final_income():
    t = T(era="rail", rnd=9, hand=("rookscar",) * 2); t.g._set_player(0, 5, 7, [RK] * 2)
    while not t.g.over: t.g.apply(next(x for x in t.g.legal_actions() if x & 255 in (PASS, END)))
    assert t.me()["cash"] == 5 and t.g.legal_actions() == []
def test_tie_breaks():
    t = T(era="rail"); t.g._set_player(0, 5, 3, [RK]); t.g._set_player(1, 9, 2, [RK]); assert t.g.winners() == [0]
    t.g._set_player(1, 9, 3, [RK]); assert t.g.winners() == [1]
    t.g._set_player(1, 5, 3, [RK]); assert t.g.winners() == [0, 1]
def test_income_cap():
    t = seller(); t.g._set_player(0, 5, 29, [RK] * 6); t.do(SELL, 0, 0, RK).do(SALE, site("old_ferry", 0), 0).do(SOURCE, FLASK); assert t.me()["income"] == 30
