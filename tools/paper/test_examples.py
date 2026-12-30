"""Play the three examples from docs/RULES.src.md through the paper model and check the numbers quoted there."""
from paper_sim import Game, B

def setup(n=2, seed=1):
    g = Game(n, seed); g.hand = [[("wild", "town")] * 6 for _ in range(n)]; return g
def route(g, a, b): return next(i for i, r in enumerate(g.routes) if {r["a"], r["b"]} == {a, b})
W = ("wild", "town"); ASHA, BEN = 0, 1

def test_first_turn():
    g = setup(); g.stalls["hill_fair"] = [["cloth", 0], ["shut", 0]]; g.bonus["hill_fair"] = "contract"
    assert g.do(ASHA, ("build", "old_ferry", 0, "loom", W)) and g.cash[ASHA] == 16
    assert g.do(ASHA, ("link", (route(g, "old_ferry", "hill_fair"),), W)) and g.cash[ASHA] == 13
    assert g.do(ASHA, ("sell", W)) and g.cash[ASHA] == 17 and g.flasks[ASHA] == 0
    assert g.inc[ASHA] == 3 + 2 and "hill_fair" not in g.bonus          # loom, then the Contract bonus

def rival_coal():
    g = setup(); c = B(ASHA, "colliery", 0, 1); g.board["cinderfall"][0] = c; g.tiles[BEN]["loom"][0] = 0
    g.links[route(g, "cinderfall", "old_ferry")] = ASHA; g.links[route(g, "old_ferry", "millers_rest")] = ASHA
    return g, c
def test_rival_coal():
    g, c = rival_coal()
    assert g.do(BEN, ("build", "millers_rest", 0, "loom", W)) and g.cash[BEN] == 26 - 14
    assert c.est and g.inc[ASHA] == 3
def test_market_with_and_without_porters():
    g, c = rival_coal(); c.stock = 0; c.est = True
    assert g.do(BEN, ("build", "millers_rest", 0, "loom", W)) and g.cash[BEN] == 26 - 14 - 2 - 2
    g, c = rival_coal(); c.stock = 0; c.est = True; g.links[route(g, "old_ferry", "hill_fair")] = BEN
    assert g.do(BEN, ("build", "millers_rest", 0, "loom", W)) and g.cash[BEN] == 26 - 14 - 2

def test_link_score():
    g = setup(); a, b = B(ASHA, "loom", 0, 0), B(BEN, "teahouse", 0, 0); a.est = b.est = True
    g.board["old_ferry"] = [a, b]; g.board["millers_rest"][0] = B(BEN, "loom", 1, 0)
    lv = g.link_values(); assert lv["old_ferry"] + lv["millers_rest"] == 3

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
