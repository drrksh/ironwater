import gamedata
from engine import *
from engine import core
N = gamedata.Names(); M = N.d["map"]; ECO = N.d["economy"]
IND = {n: i for i, n in enumerate(N.inds)}
TOWN = {t: i for i, t in enumerate(N.towns)}; HOUSE = {h: i for i, h in enumerate(N.houses)}
CLOTH, POTTERY, GLASS, ANY, SHUT = range(5)
def site(town, k=0): return N.sites.index((town, k))
def route(a, b): return next(i for i, r in enumerate(M["routes"]) if {r["a"], r["b"]} == {a, b})
def card(x): return TOWN[x] if x in TOWN else CARD_IND + IND[x] if x in IND else {"wt": WILD_TOWN, "wi": WILD_IND}[x]

class T:
    """A two player (or n player) position set up by hand. Player 0 is to move with 2 actions."""
    def __init__(s, n=2, era="river", rnd=2, cash=100, hand=("rookscar",) * 6, left=2):
        s.g = Game(n, 7); s.e = 0 if era == "river" else 1
        s.g._set_clock(s.e, rnd, 0, left, list(range(n)))
        for p in range(n): s.g._set_player(p, cash, 0, [card(c) for c in hand])
        for h in range(5): s.g._set_demand(h, [SHUT, SHUT], [0, 0], -1)
    def build(s, town, k, who, ind, tier, stock=0, est=False): s.g._set_building(site(town, k), who, IND[ind], tier, stock, est); return s
    def link(s, a, b, who): s.g._set_link(route(a, b), who); return s
    def can(s, *a): return act(*a) in s.g.legal_actions()
    def do(s, *a): s.g.apply(act(*a)); return s
    def kinds(s): return {KINDS[a & 255] for a in s.g.legal_actions()}
    def options(s, kind): return sorted({parts(a)[1:3] for a in s.g.legal_actions() if a & 255 == kind})
    @property
    def v(s): return s.g.full_view()
    def me(s, p=0): return s.v["seats"][p]
    def at(s, town, k): return s.v["buildings"][site(town, k)]
