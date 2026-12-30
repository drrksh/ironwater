"""Rooms, reconnecting, undo, saving, replay, and above all: nothing hidden ever reaches a client."""
import json, os, random, time
os.environ["IW_FAST_BOTS"] = "1"
import pytest
from fastapi.testclient import TestClient
from helpers import *
from server import app as A, rooms, brains
@pytest.fixture(autouse=True)
def tmp(tmp_path, monkeypatch): monkeypatch.setattr(rooms, "SAVES", tmp_path); A.hub.rooms.clear(); yield

class Client:
    def __init__(s, http, code, token="", name="P"):
        s.cm = http.websocket_connect(f"/ws/{code}"); s.ws = s.cm.__enter__(); s.raw = []; s.send(type="hello", token=token, name=name); s.last = None; s.other = []
        s.token = json.loads(s.recv())["token"]; s.wait()
    def send(s, **m): s.ws.send_text(json.dumps(m))
    def recv(s): t = s.ws.receive_text(); s.raw.append(t); return t
    def wait(s, kind="state"):
        while True:
            m = json.loads(s.recv())
            if m["type"] == "state": s.last = m
            else: s.other.append(m)
            if m["type"] == kind: return m
    def close(s): s.cm.__exit__(None, None, None)
def room(http, n=2): j = http.post(f"/api/rooms?players={n}").json(); A.hub.rooms[j["code"]].pause = 0; return j["code"], j["token"]

def test_lobby_rules():
    with TestClient(A.app) as http:
        code, host = room(http); a = Client(http, code, host, "Asha"); assert len(code) == 6 and a.last["room"]["host"]
        a.send(type="sit", seat=0, name="Asha"); assert a.wait()["room"]["you"] == 0
        b = Client(http, code, "", "Ben"); a.wait(); assert not b.last["room"]["host"]
        b.send(type="start"); assert "Only the person" in b.wait("error")["text"]
        b.send(type="sit", seat=0, name="Ben"); assert b.wait("error"); b.send(type="sit", seat=1, name="<b>Ben</b>"); assert b.wait()["room"]["seats"][1]["name"] == "bBen/b"; a.wait()
        a.send(type="seat", seat=1, kind="bot", level="easy"); assert a.wait("error"); a.send(type="start"); assert a.wait()["game"]["round"] == 1
        assert http.get(f"/api/rooms/{code}/replay").status_code == 403 and http.get(f"/api/rooms/{code}/frames").status_code == 403 and http.get(f"/api/rooms/{code}/analysis").status_code == 403
        a.send(type="nonsense"); assert a.wait("error"); a.ws.send_text("[1,2"); assert a.wait("error"); a.close(); b.close()

def test_whole_game_leaks_nothing():
    """Two people, a bot and a spectator. Every byte sent to each of them is checked against the true hidden state."""
    with TestClient(A.app) as http:
        code, host = room(http, 3); a = Client(http, code, host); b = Client(http, code); w = Client(http, code, name="Watcher")
        a.send(type="sit", seat=0, name="Asha"); a.wait(); b.send(type="sit", seat=1, name="Ben"); b.wait()
        a.send(type="seat", seat=2, kind="bot", level="medium"); a.send(type="start"); r = A.hub.rooms[code]; rng = random.Random(4); truth = {}
        while r.game is None: time.sleep(.01)
        seed = r.seed; people = {0: a, 1: b}; steps = 0
        for c in (a, b, w):
            while not c.last.get("game"): c.wait()
        while r.status == "playing":
            for i, c in people.items():
                if r.status != "playing" or r.game.current != i: continue
                while c.last["room"]["version"] != r.version: c.wait()
                if not c.last["legal"]: continue
                truth[r.version] = [r.game.hand(p) for p in range(3)]
                l = c.last["legal"]; k = rng.choice(sorted({x & 255 for x in l})); c.send(type="act", code=rng.choice([x for x in l if x & 255 == k]), version=c.last["room"]["version"]); v = c.last["room"]["version"]
                while c.last["room"]["version"] == v: c.wait()
                steps += 1
        for c in (a, b, w):
            while c.last["room"]["status"] != "over": c.wait()
        assert steps > 60 and len(a.raw) > 100
        for who, c in ((0, a), (1, b), (-1, w)):
            blob = "\n".join(c.raw); assert str(seed) not in blob and '"seed"' not in blob and host not in (blob if c is not a else "")
            for t in (x for x in (a.token, b.token, w.token) if x != c.token): assert t not in blob
            for raw in c.raw:
                m = json.loads(raw)
                if m["type"] != "state" or "game" not in m: continue
                assert set(m) == {"type", "room", "game", "log", "legal", "can_undo", "seconds", "thinking"}
                for p, s in enumerate(m["game"]["seats"]):
                    assert ("hand" in s) == (p == who)
                    if p == who and m["room"]["version"] in truth: assert sorted(s["hand"]) == truth[m["room"]["version"]][p]
                if m["legal"]: assert m["game"]["current"] == who
        rep = http.get(f"/api/rooms/{code}/replay").json(); assert rep["seed"] == str(seed)
        fr = http.get(f"/api/rooms/{code}/frames").json(); assert fr["frames"][-1]["game"]["phase"] == "over"
        assert http.post("/api/replay", json=rep).status_code == 200 and http.post("/api/replay", json=dict(rep, actions=rep["actions"][1:])).status_code == 400
        an = http.get(f"/api/rooms/{code}/analysis").json(); assert len(an) == 3 and an[0]["missed"] and an[0]["missed"][0]["better"]
        for c in (a, b, w): c.close()

def start_two(http, timer=0):
    code, host = room(http); a = Client(http, code, host); a.send(type="sit", seat=0, name="Asha"); a.wait(); a.send(type="seat", seat=1, kind="bot", level="easy"); a.wait()
    a.send(type="start")
    while not a.last.get("legal"): a.wait()
    return code, a, A.hub.rooms[code]
def test_undo_and_stale_moves():
    with TestClient(A.app) as http:
        code, a, r = start_two(http); before = r.game.raw(); v = a.last["room"]["version"]; a.send(type="act", code=a.last["legal"][0], version=v); a.wait()
        assert r.game.raw() != before and a.last["can_undo"]; a.send(type="act", code=a.last["legal"][0], version=v); assert "changed" in a.wait("error")["text"]
        while a.last["can_undo"]: a.send(type="undo"); a.wait()
        assert r.game.raw() == before and not r.log[len(r.log):]
        while a.last["game"]["phase"] != "end": a.send(type="act", code=a.last["legal"][0], version=a.last["room"]["version"]); a.wait()
        a.send(type="act", code=act(END), version=a.last["room"]["version"]); a.wait(); assert not r.undo; a.send(type="undo"); a.close()
def test_hint_and_explain():
    with TestClient(A.app) as http:
        code, a, r = start_two(http); a.send(type="hint"); h = a.wait("hint"); assert h["actions"][0] in a.last["legal"] and h["text"].startswith("I would")
        while not any(e["bot"] for e in a.last["log"]):
            a.send(type="act", code=a.last["legal"][0], version=a.last["room"]["version"]); v = a.last["room"]["version"]
            while a.last["room"]["version"] == v or not a.last["legal"]: a.wait()
        i = next(e["id"] for e in a.last["log"] if e["bot"]); a.send(type="explain", id=i); assert a.wait("explain")["why"]; a.close()
def test_reconnect_cover_and_hand_back(monkeypatch):
    with TestClient(A.app) as http:
        code, a, r = start_two(http); tok = a.token; hand = a.last["game"]["seats"][0]["hand"]; a.close(); time.sleep(.1); assert not r.online(0)
        a = Client(http, code, tok); assert a.last["room"]["you"] == 0 and a.last["game"]["seats"][0]["hand"] == hand
        monkeypatch.setattr(A, "AWAY_SECONDS", 0); w = Client(http, code, name="W"); n = len(r.actions); a.close(); t = time.time()
        while len(r.actions) < n + 4 and time.time() - t < 15: time.sleep(.05)
        assert len(r.actions) >= n + 4 and r.seats[0]["cover"]; a = Client(http, code, tok); assert not r.seats[0]["cover"] or r.status == "over"; a.close(); w.close()
def test_timer_finishes_the_turn():
    with TestClient(A.app) as http:
        code, a, r = start_two(http); r.timer = 60; n = len(r.actions); r.deadline = time.time() - 1; t = time.time()
        while len(r.actions) == n and time.time() - t < 10: time.sleep(.05)
        assert len(r.actions) > n and any("ran out of time" in e["text"] for e in r.log); a.close()
def test_save_and_load():
    with TestClient(A.app) as http:
        code, a, r = start_two(http)
        for _ in range(40):
            if a.last["room"]["status"] != "playing": break
            if a.last["legal"]: a.send(type="act", code=a.last["legal"][-1], version=a.last["room"]["version"])
            a.wait()
        a.close(); time.sleep(.3); r.save(); raw, tok = r.game.raw(), a.token; A.hub.rooms.clear(); q = A.hub.get(code)
        assert q.game.raw() == raw and [e["text"] for e in q.log if e["seat"] >= 0] == [e["text"] for e in r.log if e["seat"] >= 0]; assert q.seat_of(tok) == 0
def test_files_outside_the_web_folder_are_not_served():
    with TestClient(A.app) as http: assert "seed" not in http.get("/../server/rooms.py").text and "class Room" not in http.get("/%2e%2e/server/rooms.py").text
