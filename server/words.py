"""Turn action codes and evaluation terms into plain sentences. Uses public information only."""
import gamedata
from engine import *
from engine import core
N = gamedata.Names(); D = N.d
TOWN = [t["name"] for t in D["map"]["towns"].values()]; HOUSE = [h["name"] for h in D["map"]["demand_houses"].values()]
IND = [i["name"].lower() for i in D["industries"].values()]; BONUS = [b["name"] for b in D["demand"]["bonuses"].values()]
MAKES = [i.get("makes") or i["sells"] for i in D["industries"].values()]
place = lambda x: HOUSE[x - 20] if x >= 20 else TOWN[x]
ROUTES = [(N.node[r["a"]], N.node[r["b"]]) for r in D["map"]["routes"]]
def card(c): return TOWN[c] if c < 20 else IND[c - 20].capitalize() if c < 26 else "Wild town" if c == 26 else "Wild industry"
def site(i): return TOWN[N.towns.index(N.sites[i][0])]

def describe(view, codes, tense="past"):
    """view is the position before the first code. Returns one sentence for the whole action."""
    out, me = [], view["current"]; P = tense == "past"; b = view["buildings"]; tiles = [list(t) for t in view["seats"][me]["tiles"]]
    top = lambda i: next((t + 1 for t, c in enumerate(tiles[i]) if c), 0); bought, flasks, queue, own, ships = {}, 0, [], {}, {}; tile = lambda i, k: list(D["industries"].values())[i]["tiers"][k - 1]
    for x in codes:
        t, a, bb, c = parts(x)
        if t == BUILD: k = top(bb); queue = ["fuel"] * tile(bb, k)["fuel"] + ["ore"] * tile(bb, k)["ore"]; out.append(f'{"built" if P else "build"} a tier {k} {IND[bb]} at {site(a)}')
        elif t == LINK: r = ROUTES[a]; queue = ["fuel", "tea"] if view["era"] == "rail" else []; out.append(f'{"laid" if P else "lay"} {"rail" if view["era"] == "rail" else "a boat link"} from {place(r[0])} to {place(r[1])}')
        elif t in (UPGRADE, FREEUP):
            k = top(a); queue = ["ore"]; out.append(f'{"cleared" if P else "clear"} a tier {k} {IND[a]} tile')
            if k: tiles[a][k - 1] -= 1
        elif t == BORROW: out.append(f'{"borrowed" if P else "borrow"} {a * D["economy"]["loans"]["cash_per_note"]} cowries')
        elif t == SCOUT: out.append(f'{"scouted" if P else "scout"} for a wild {"industry" if bb else "town"} card')
        elif t == PASS: out.append("passed" if P else "pass")
        elif t == SALE: q = b[a]; queue = ["tea"] * 2; out.append(f'{"sold" if P else "sell"} {MAKES[q["ind"]]} from {site(a)} to {HOUSE[bb >> 1]}')
        elif t == SHIP: ships[a] = ships.get(a, 0) + bb
        elif t == SOURCE:
            res = queue.pop(0) if queue else "goods"
            if a == MARKET: bought[res] = bought.get(res, 0) + 1
            elif a == FLASK: flasks += 1
            else: own[a] = own.get(a, 0) + 1
    for a, k in ships.items(): out.append(f'{"shipped" if P else "ship"} {k} {MAKES[b[a]["ind"]]} from {site(a)}')
    s = ", ".join(out[:-1]) + (" and " if len(out) > 1 else "") + out[-1] if out else ("finished the action" if P else "finish the action")
    rival = [a for a in own if b[a] and b[a]["owner"] != me]
    bits = [f'{MAKES[b[a]["ind"]]} from a rival at {site(a)}' for a in rival] + [f"{n} {k} from the market" for k, n in bought.items()] + (["a tea flask"] if flasks else [])
    return s + (f' (using {", ".join(bits)})' if bits else "")

GOOD = {"points": "it scores points at once", "buildings": "it establishes a building that will score", "links": "its links score more", "income": "it raises income",
        "cash": "it brings in money", "goods": "it brings a sale closer", "mines": "it adds fuel or ore that is likely to be used up", "tea": "it adds tea for coming sales",
        "tiles": "it clears the way to better tiles", "reach": "it opens up new sites and demand houses", "debt": "it avoids unpaid interest"}
BAD = {"cash": "it costs money", "income": "it lowers income for good", "tea": "it uses up tea", "goods": "", "mines": "", "links": "", "reach": "it closes off some sites", "tiles": "", "debt": "money will be very tight", "buildings": "", "points": ""}
def reason(before, after):
    """The two biggest gains and the biggest cost, with rough sizes in points."""
    diff = sorted(((after[k] - before[k], k) for k in after), reverse=True)
    up = [(v, k) for v, k in diff if v >= .4][:2]; down = [(v, k) for v, k in reversed(diff) if v <= -.8 and BAD[k]][:1]
    if not up: return "Nothing better was available, so this keeps losses small."
    s = " and ".join(f"{GOOD[k]} (about {v:+.0f})" if abs(v) >= 1 else GOOD[k] for v, k in up)
    return s[0].upper() + s[1:] + (f". On the other side, {BAD[down[0][1]]} (about {down[0][0]:+.0f})." if down else ".")
