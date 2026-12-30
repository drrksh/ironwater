"""Rooms and the rules of a session. The server owns the Game; clients only ever receive Room.view_for(seat)."""
import asyncio, json, re, secrets, time
from pathlib import Path
from engine import *
from engine import DATA_ID
from . import brains
from .words import describe
SAVES = Path(__file__).resolve().parents[1] / "saves"
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
AWAY_SECONDS, MAX_ROOMS, MAX_WATCHERS = 45, 300, 20
class Refused(Exception): "A request that is not allowed right now. The message is shown to the player."

def new_seat(): return dict(kind="open", name="", level="medium", token=None, cover=False)

class Room:
    def __init__(s, code, players=2):
        s.code, s.host, s.status, s.timer = code, None, "lobby", 0
        s.seats = [new_seat() for _ in range(players)]; s.clients = {}      # websocket -> dict(token, name)
        s.game = s.seed = None; s.actions, s.log, s.undo = [], [], []; s.deadline = None; s.pending = []; s.start_obs = None; s.explains = {}
        s.version = 0; s.task = s.clock = None; s.lock = asyncio.Lock(); s.analysis = None; s.touched = time.time(); s.pause = .7

    # ---- people
    def seat_of(s, token): return next((i for i, x in enumerate(s.seats) if x["token"] and x["token"] == token), -1)
    def online(s, i): return any(c["token"] == s.seats[i]["token"] for c in s.clients.values()) if s.seats[i]["kind"] == "human" else True
    def need(s, ok, why):
        if not ok: raise Refused(why)
    def host_only(s, token): s.need(token == s.host, "Only the person who made the room can do that.")

    def sit(s, token, name, i):
        s.need(s.status == "lobby", "The game has already started."); s.need(0 <= i < len(s.seats) and s.seats[i]["kind"] == "open", "That seat is taken.")
        old = s.seat_of(token)
        if old >= 0: s.seats[old] = new_seat()
        s.seats[i] = dict(new_seat(), kind="human", name=clean(name), token=token)
    def stand(s, token):
        i = s.seat_of(token); s.need(s.status == "lobby" and i >= 0, "You cannot leave your seat now."); s.seats[i] = new_seat()
    def set_seat(s, token, i, kind, level):
        s.host_only(token); s.need(s.status == "lobby" and 0 <= i < len(s.seats), "Not now."); s.need(kind in ("open", "bot") and level in brains.LEVELS, "Unknown choice.")
        s.need(s.seats[i]["kind"] != "human", "Someone is sitting there."); s.seats[i] = dict(new_seat(), kind=kind, level=level, name=BOT_NAMES[i] if kind == "bot" else "")
    def set_players(s, token, n):
        s.host_only(token); s.need(s.status == "lobby" and n in (2, 3, 4), "Not now."); s.need(all(x["kind"] == "open" for x in s.seats[n:]), "Empty the last seats first.")
        s.seats = (s.seats + [new_seat() for _ in range(4)])[:n]
    def set_timer(s, token, sec): s.host_only(token); s.need(s.status == "lobby" and sec in (0, 60, 120, 300), "Not now."); s.timer = sec
    def start(s, token, seed=None):
        s.host_only(token); s.need(s.status == "lobby", "Already started."); s.need(all(x["kind"] != "open" for x in s.seats), "Fill every seat first, with people or bots.")
        s.seed = secrets.randbits(62) if seed is None else seed; s.game = Game(len(s.seats), s.seed); s.status = "playing"; s.new_turn(); s.save()
    def again(s, token):
        s.host_only(token); s.need(s.status == "over", "The game is still going.")
        s.status, s.game, s.seed, s.actions, s.log, s.undo, s.pending, s.explains, s.analysis = "lobby", None, None, [], [], [], [], {}, None

    # ---- playing
    def bot_now(s):
        if s.status != "playing": return False
        x = s.seats[s.game.current]; return x["kind"] == "bot" or x["cover"]
    def new_turn(s): s.undo = []; s.pending = []; s.start_obs = None; s.deadline = time.time() + s.timer if s.timer and not s.game.over else None
    def play(s, code, by_bot=False):
        """Apply one step and keep the log. Raises if it is not legal."""
        p = s.game.current
        if s.start_obs is None: s.start_obs = s.game.observation(p)
        if not by_bot: s.undo.append((s.game.copy(), len(s.actions), len(s.log), list(s.pending), s.start_obs))
        v0 = s.game.full_view(); s.game.apply(code); s.actions.append(code)
        if code & 255 == END:
            v = s.game.full_view()
            if v["era"] != v0["era"]: s.note(f"The River era ends. Points: {s.points(v)}.")
            if s.game.over: s.status = "over"; s.note(f"The game ends. Points: {s.points(v)}.")
            s.new_turn(); s.save(); return
        s.pending.append(code)
        if s.game.phase in (0, 6):                              # the action is complete
            i = len(s.log); s.log.append(dict(id=i, seat=p, text=describe(s.start_obs.view(), s.pending), era=v0["era"], round=v0["round"], bot=by_bot, actions=list(s.pending)))
            if by_bot: s.explains[i] = (s.start_obs, s.game.observation(p), list(s.pending))
            s.pending = []; s.start_obs = None
    def points(s, v): return ", ".join(f'{x["name"]} {q["points"]}' for x, q in zip(s.seats, v["seats"]))
    def note(s, text): s.log.append(dict(id=len(s.log), seat=-1, text=text, era="", round=0, bot=False, actions=[]))
    def act(s, token, code, version):
        i = s.seat_of(token); s.need(s.status == "playing" and i >= 0 and s.game.current == i and not s.seats[i]["cover"], "It is not your turn."); s.need(version == s.version, "The board has just changed. Try again.")
        s.need(isinstance(code, int) and 0 <= code < 2 ** 32 and code in s.game.legal_actions(), "That move is not allowed."); s.play(code)
    def undo_step(s, token):
        i = s.seat_of(token); s.need(s.status == "playing" and i >= 0 and s.game.current == i and s.undo, "There is nothing to undo.")
        s.game, na, nl, s.pending, s.start_obs = s.undo.pop(); del s.actions[na:]; del s.log[nl:]
    def cover(s, token, i, on):
        s.need(s.status == "playing" and 0 <= i < len(s.seats) and s.seats[i]["kind"] == "human", "Not possible.")
        mine = s.seat_of(token) == i; s.need(mine or (s.seat_of(token) >= 0 and on and not s.online(i)), "Only an absent player can be covered."); s.seats[i]["cover"] = on

    # ---- what each client gets. Nothing else is ever sent about a running game.
    def view_for(s, token):
        i = s.seat_of(token)
        room = dict(code=s.code, status=s.status, timer=s.timer, host=token == s.host, you=i, watchers=sum(s.seat_of(c["token"]) < 0 for c in s.clients.values()), version=s.version,
                    seats=[dict(kind=x["kind"], name=x["name"], level=x["level"], online=s.online(k), cover=x["cover"]) for k, x in enumerate(s.seats)], levels=brains.LEVEL_INFO)
        m = dict(type="state", room=room)
        if s.game:
            mine = s.status == "playing" and i == s.game.current and not s.seats[i]["cover"]
            m.update(game=s.game.observation(i).view(), log=s.log, legal=s.game.legal_actions() if mine else [], can_undo=bool(mine and s.undo),
                     seconds=max(0, round(s.deadline - time.time())) if s.deadline else None, thinking=s.bot_now())
        return m

    # ---- saving. The file stays on the server because it contains the seed.
    def save(s):
        SAVES.mkdir(exist_ok=True); f = SAVES / f"{s.code}.json"; t = f.with_suffix(".tmp")
        t.write_text(json.dumps(dict(format=1, data=DATA_ID, code=s.code, host=s.host, timer=s.timer, seats=s.seats, seed=s.seed, actions=s.actions, status=s.status)), encoding="utf-8"); t.replace(f)
    @classmethod
    def load(cls, code):
        f = SAVES / f"{code}.json"
        if not re.fullmatch(r"[A-Z0-9]{6}", code) or not f.exists(): return None
        j = json.loads(f.read_text(encoding="utf-8"))
        if j["data"] != DATA_ID or j["status"] == "lobby": return None                       # numbers have changed since
        r = cls(code, len(j["seats"])); r.host, r.timer, r.seats, r.seed, acts = j["host"], j["timer"], j["seats"], j["seed"], j["actions"]
        r.game = Game(len(r.seats), r.seed); r.status = "playing"; r.new_turn()
        SAVE, r.save = r.save, lambda: None
        for a in acts: r.play(a, by_bot=r.seats[r.game.current]["kind"] == "bot")
        r.save = SAVE; r.undo = []; return r
    def replay(s): s.need(s.status == "over", "The replay opens when the game is over."); return dict(format=1, data=DATA_ID, players=len(s.seats), names=[x["name"] for x in s.seats], seed=str(s.seed), actions=s.actions)

BOT_NAMES = ["Heron", "Otter", "Kingfisher", "Mudskipper"]
def clean(name): return re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f<>]", "", str(name))).strip()[:18] or "Guest"

def frames(rep):
    """Every position of a finished game, one per action, for the replay screen."""
    g = Game(rep["players"], int(rep["seed"])); out = [dict(game=g.observation(-1).view(), text="The start")]; v, cur = g.full_view(), []
    for a in rep["actions"]:
        if a & 255 == END: g.apply(a); v, cur = g.full_view(), []; 
        else:
            p = g.current; cur.append(a); g.apply(a)
            if g.phase in (0, 6): out.append(dict(game=g.observation(-1).view(), text=f'{rep["names"][p]} {describe(v, cur)}', actions=list(cur))); v, cur = g.full_view(), []
    out.append(dict(game=g.observation(-1).view(), text="The end")); return out

class Hub:
    def __init__(s): s.rooms = {}
    def create(s, players):
        if len(s.rooms) >= MAX_ROOMS:
            for c, r in sorted(s.rooms.items(), key=lambda x: x[1].touched)[:50]:
                if not r.clients: del s.rooms[c]
            if len(s.rooms) >= MAX_ROOMS: raise Refused("The server is full. Try again later.")
        while (code := "".join(secrets.choice(LETTERS) for _ in range(6))) in s.rooms or (SAVES / f"{code}.json").exists(): pass
        s.rooms[code] = r = Room(code, players); r.host = secrets.token_urlsafe(18); return r
    def get(s, code):
        code = str(code).upper().strip()
        if code not in s.rooms:
            r = Room.load(code)
            if r: s.rooms[code] = r
        return s.rooms.get(code)
