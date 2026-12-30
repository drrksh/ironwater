"""Load data/*.yaml and flatten it into the list of integers that the C++ engine reads (Data::load)."""
import hashlib
from functools import lru_cache
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
RES, GOODS, ERAS = ["fuel", "ore", "tea"], ["cloth", "pottery", "glass", "any", "shut"], {"river": 1, "rail": 2}
MAXT = 20

@lru_cache
def raw():
    return {n: yaml.safe_load((ROOT / f"data/{n}.yaml").read_text(encoding="utf-8")) for n in ("map", "industries", "cards", "demand", "economy")}

class Names:
    """Ids in the order the engine numbers them."""
    def __init__(s, d=None):
        d = d or raw(); s.d = d
        s.towns, s.houses, s.inds, s.bonuses = list(d["map"]["towns"]), list(d["map"]["demand_houses"]), list(d["industries"]), list(d["demand"]["bonuses"])
        s.sites = [(t, k) for t, v in d["map"]["towns"].items() for k in range(len(v["sites"]))]
        s.node = {**{t: i for i, t in enumerate(s.towns)}, **{h: MAXT + i for i, h in enumerate(s.houses)}}

def flatten(d=None):
    d = d or raw(); n = Names(d); m, ind, c, q, e = (d[k] for k in ("map", "industries", "cards", "demand", "economy"))
    v = [len(n.towns), len(n.houses), len(m["routes"])]
    for t in m["towns"].values():
        v += [m["regions"][t["region"]]["min_players"], len(t["sites"])] + [sum(1 << n.inds.index(i) for i in s) for s in t["sites"]]
    v += [h["min_players"] for h in m["demand_houses"].values()]
    for r in m["routes"]: v += [n.node[r["a"]], n.node[r["b"]], sum(ERAS[x] for x in r["eras"]), int(r.get("long", False)), int(r.get("low", False))]
    assert n.inds == ["colliery", "forge", "teahouse", "loom", "kiln", "glassworks"], "the engine expects this order"
    for i in ind.values():
        v += [RES.index(i["makes"]) if "makes" in i else -1, GOODS.index(i["sells"]) if "sells" in i else -1]
        assert len(i["tiers"]) == 3
        for t in i["tiers"]: v += [int(t.get(k, 0)) for k in ("count", "cost", "fuel", "ore", "stock", "tea", "points", "income", "link_value", "river_only")]
    v += [c["hand_size"], c["wildcards_in_hand_max"]]
    for k in (2, 3, 4): v += [c["rounds_per_era"][k], c["town_copies"][k]] + [c["industry_copies"][k][i] for i in n.inds]
    assert q["stalls_per_house"] == 2
    v += [len(q["stall_pays"]), *q["stall_pays"]]
    for k in (2, 3, 4): v += [q["tokens"][k][g] for g in GOODS]
    v.append(len(n.bonuses))
    for b in q["bonuses"].values(): v += [b.get(k, 0) for k in ("cash", "points", "income", "flasks", "free_upgrades")]
    v += [q["house_link_value"], e["start_cash"], e["start_income"], e["income_min"], e["income_max"], e["flasks_per_era"], e["actions_per_turn"], e["actions_first_round"]]
    for r in ("fuel", "ore"): k = e["market"][r]; v += [len(k["prices"]), *k["prices"], k["start"], k["empty"]]
    L = e["links"]
    v += [e["market"]["porterage"], int(e["market"]["restock_at_rail"]), e["opponent_tea_fee"], L["tokens_per_player"], L["river"]["cost"], L["river"]["per_action"],
          L["river"]["per_action_high_water"], *L["rail"]["cost"], L["rail"]["fuel"], L["rail"]["tea_if_long"], e["high_water_round"],
          e["loans"]["max_notes"], e["loans"]["cash_per_note"], e["loans"]["income_per_note"], e["loans"]["closed_last_rail_rounds"],
          e["upgrade"]["max_tiles"], e["upgrade"]["ore_per_tile"], e["own_buildings_per_town"]["river"], e["own_buildings_per_town"]["rail"], e["unpaid_interest_points"]]
    return v

def data_id(d=None):
    """Short fingerprint of the numbers, stored in saved games so an old save is never replayed on new data."""
    return hashlib.sha256(repr(flatten(d)).encode()).hexdigest()[:12]
