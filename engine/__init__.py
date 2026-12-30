"""Python side of the engine. `from engine import Game, data, act` builds the C++ part when needed."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gamedata
from . import build as _b
_b.build()
from . import _ironwater as core

BUILD, LINK, UPGRADE, SELL, BORROW, SCOUT, PASS, SOURCE, SALE, SHIP, FREEUP, STOP, END = range(13)
KINDS = ["build", "link", "upgrade", "sell", "borrow", "scout", "pass", "source", "sale", "ship", "freeup", "stop", "end"]
NOCARD, MARKET, FLASK, CARD_IND, WILD_TOWN, WILD_IND = 255, 100, 101, 20, 26, 27
data = core.Data(gamedata.flatten())
DATA_ID = gamedata.data_id()

def act(t, a=0, b=0, c=NOCARD): return t | a << 8 | b << 16 | c << 24
def parts(x): return x & 255, x >> 8 & 255, x >> 16 & 255, x >> 24
def Game(players, seed, d=None): return core.Game(d or data, players, seed)
