"""The web server: a few HTTP routes and one WebSocket per player."""
import asyncio, json, secrets, time
from pathlib import Path
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from . import brains
from .rooms import AWAY_SECONDS, MAX_WATCHERS, Hub, Refused, Room, clean, frames
from engine import END, act as _act
import gamedata
WEB = Path(__file__).resolve().parents[1] / "web/dist"
app = FastAPI(title="Ironwater", docs_url=None, redoc_url=None); app.add_middleware(GZipMiddleware, minimum_size=1000); hub = Hub()

async def broadcast(r: Room):
    r.version += 1; r.touched = time.time()
    async def one(ws, c):
        try: await asyncio.wait_for(ws.send_json(r.view_for(c["token"])), 5)
        except Exception: r.clients.pop(ws, None)
    await asyncio.gather(*(one(w, c) for w, c in list(r.clients.items())))
    if r.bot_now() and (r.task is None or r.task.done()): r.task = asyncio.create_task(run_bots(r))
    if r.status == "playing" and (r.clock is None or r.clock.done()): r.clock = asyncio.create_task(watch(r))

async def run_bots(r: Room):
    """Play every bot turn that is due. Thinking happens in a thread so the server stays responsive."""
    while r.bot_now():
        g, p = r.game, r.game.current; x = r.seats[p]; n = len(r.actions); began = time.time()
        codes = [_act(END)] if g.phase == 6 else await asyncio.to_thread(brains.decide, g.observation(p), x["level"] if x["kind"] == "bot" else "medium")
        if codes[0] & 255 != END: await asyncio.sleep(max(0, r.pause - (time.time() - began)))
        async with r.lock:
            if r.game is not g or not r.bot_now() or len(r.actions) != n: continue
            for c in codes: r.play(c, by_bot=True)
            if r.game.phase == 6 and not r.game.over: r.play(_act(END), by_bot=True)
            await broadcast(r)

async def watch(r: Room):
    """Turn timer, and cover for people who have been away for a while."""
    gone = {}
    while r.status == "playing":
        await asyncio.sleep(1); now = time.time(); change = False
        async with r.lock:
            if r.status != "playing": break
            for i, x in enumerate(r.seats):
                if x["kind"] == "human" and not r.online(i): gone.setdefault(i, now)
                else: gone.pop(i, None)
            i = r.game.current; x = r.seats[i]
            if x["kind"] == "human" and not x["cover"]:
                if i in gone and now - gone[i] > AWAY_SECONDS and r.clients: x["cover"] = True; change = True; r.note(f'{x["name"]} is away, so a bot is playing for now.')
                elif r.deadline and now > r.deadline:
                    r.note(f'{x["name"]} ran out of time. A bot finished the turn.'); change = True; turn = (r.game.full_view()["round"], i)
                    while r.status == "playing" and r.game.current == i and (r.game.full_view()["round"], i) == turn:
                        for c in ([_act(END)] if r.game.phase == 6 else brains.decide(r.game.observation(i), "easy")): r.play(c, by_bot=True)
                        if r.game.phase == 6: r.play(_act(END), by_bot=True); break
            if not r.clients and now - r.touched > 3600: break
            if change: await broadcast(r)

def room(code):
    r = hub.get(code)
    if not r: raise HTTPException(404, "There is no room with that code.")
    return r
@app.post("/api/rooms")
async def create(players: int = 2):
    if players not in (2, 3, 4): raise HTTPException(400, "2 to 4 players")
    try: r = hub.create(players)
    except Refused as e: raise HTTPException(503, str(e))
    return dict(code=r.code, token=r.host)
@app.get("/api/rooms/{code}")
async def info(code: str): r = room(code); return dict(code=r.code, status=r.status)
@app.get("/api/data")
async def rules(): d = gamedata.raw(); return dict(map=d["map"], industries=d["industries"], cards=d["cards"], demand=d["demand"], economy=d["economy"], levels=brains.LEVEL_INFO)
@app.get("/api/rooms/{code}/replay")
async def replay(code: str):
    try: return JSONResponse(room(code).replay(), headers={"Content-Disposition": f'attachment; filename="ironwater-{code}.json"'})
    except Refused as e: raise HTTPException(403, str(e))
@app.get("/api/rooms/{code}/frames")
async def replay_frames(code: str):
    try: rep = room(code).replay()
    except Refused as e: raise HTTPException(403, str(e))
    return dict(names=rep["names"], frames=await asyncio.to_thread(frames, rep))
@app.post("/api/replay")
async def load_replay(rep: dict):
    """Watch a replay file that someone saved earlier."""
    from engine import DATA_ID
    if rep.get("data") != DATA_ID: raise HTTPException(400, "This replay was made with different game numbers.")
    if rep.get("players") not in (2, 3, 4) or not isinstance(rep.get("actions"), list) or len(rep["actions"]) > 4000: raise HTTPException(400, "This is not an Ironwater replay.")
    try: names = [clean(n) for n in rep["names"]][:4]; return dict(names=names, frames=await asyncio.to_thread(frames, dict(rep, names=names)))
    except Exception: raise HTTPException(400, "This replay does not play through.")
@app.get("/api/rooms/{code}/analysis")
async def analysis(code: str):
    r = room(code)
    if r.status != "over": raise HTTPException(403, "The analysis opens when the game is over.")
    if r.analysis is None: r.analysis = await asyncio.to_thread(brains.analyse, len(r.seats), r.seed, list(r.actions))
    return r.analysis

@app.websocket("/ws/{code}")
async def socket(ws: WebSocket, code: str):
    await ws.accept(); r = hub.get(code)
    if not r: await ws.send_json(dict(type="gone", text="There is no room with that code.")); await ws.close(); return
    try:
        hello = json.loads(await asyncio.wait_for(ws.receive_text(), 20)); token = str(hello.get("token") or "")[:64]; name = clean(hello.get("name", "Guest"))
        if len(token) < 16: token = secrets.token_urlsafe(18)
        if r.seat_of(token) < 0 and token != r.host and sum(r.seat_of(c["token"]) < 0 for c in r.clients.values()) >= MAX_WATCHERS: await ws.close(); return
        await ws.send_json(dict(type="welcome", token=token))
        async with r.lock:
            r.clients[ws] = dict(token=token, name=name); i = r.seat_of(token)
            if i >= 0 and r.seats[i]["cover"]: r.seats[i]["cover"] = False; r.note(f'{r.seats[i]["name"]} is back.')
            await broadcast(r)
        while True:
            text = await ws.receive_text()
            if len(text) > 4000: continue
            try: await handle(r, ws, token, json.loads(text))
            except Refused as e: await ws.send_json(dict(type="error", text=str(e)))
            except (ValueError, TypeError, KeyError, AttributeError): await ws.send_json(dict(type="error", text="The server did not understand that."))
    except (WebSocketDisconnect, asyncio.TimeoutError, RuntimeError, ValueError): pass
    finally:
        r.clients.pop(ws, None)
        async with r.lock: await broadcast(r)

async def handle(r, ws, token, m):
    t = m.get("type")
    if t == "ping": await ws.send_json(dict(type="pong")); return
    if t == "hint":
        i = r.seat_of(token); r.need(r.status == "playing" and i >= 0 and r.game.current == i and r.game.phase != 6, "Hints are for your own turn.")
        v = r.version; h = await asyncio.to_thread(brains.hint, r.game.observation(i)); await ws.send_json(dict(type="hint", version=v, **h)); return
    if t == "explain":
        e = r.explains.get(int(m["id"])); r.need(e, "Only bot moves can be explained."); await ws.send_json(dict(type="explain", id=int(m["id"]), **await asyncio.to_thread(brains.explain, *e))); return
    async with r.lock:
        if t == "act": r.act(token, m["code"], m["version"])
        elif t == "undo": r.undo_step(token)
        elif t == "sit": r.sit(token, m.get("name", "Guest"), int(m["seat"]))
        elif t == "stand": r.stand(token)
        elif t == "seat": r.set_seat(token, int(m["seat"]), m["kind"], m.get("level", "medium"))
        elif t == "players": r.set_players(token, int(m["n"]))
        elif t == "timer": r.set_timer(token, int(m["seconds"]))
        elif t == "start": r.start(token)
        elif t == "again": r.again(token)
        elif t == "cover": r.cover(token, int(m["seat"]), bool(m["on"]))
        else: raise Refused("Unknown request.")
        await broadcast(r)

@app.get("/{path:path}")
async def web(path: str):
    f = (WEB / path).resolve()
    if path and f.is_file() and WEB.resolve() in f.parents: return FileResponse(f)
    if (WEB / "index.html").exists(): return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
    return JSONResponse(dict(error="The web client has not been built. Run: cd web && npm install && npm run build"), 503)
