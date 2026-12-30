"""A full game in real browsers: a laptop, a phone and two bots, played through the buttons on screen.
usage: python tests/browser_game.py [output folder]    (needs `pip install playwright` and Chrome)"""
import os, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
R = Path(__file__).resolve().parent.parent; OUT = Path(sys.argv[1] if len(sys.argv) > 1 else R / "docs/screenshots"); OUT.mkdir(parents=True, exist_ok=True); PORT = 8123
srv = subprocess.Popen([sys.executable, "run.py", "--dev", "--no-browser", "--port", str(PORT)], cwd=R, env=dict(os.environ, IW_FAST_BOTS="1"))
for _ in range(100):
    try: urllib.request.urlopen(f"http://localhost:{PORT}/api/data"); break
    except OSError: time.sleep(.3)
problems = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"])
        lap = b.new_context(viewport=dict(width=1366, height=768)).new_page(); ph = b.new_context(viewport=dict(width=390, height=844), device_scale_factor=2, has_touch=True, is_mobile=True).new_page()
        for p, n in ((lap, "laptop"), (ph, "phone")):
            p.on("pageerror", lambda e, n=n: problems.append(f"{n}: {e}")); p.on("console", lambda m, n=n: problems.append(f"{n}: {m.text}") if m.type == "error" else None)
        lap.goto(f"http://localhost:{PORT}"); lap.wait_for_selector("text=Create a room"); lap.wait_for_timeout(300); lap.screenshot(path=OUT / "1-home.png"); lap.click("text=Create a room")
        lap.select_option("text=Players >> select", "4"); lap.fill(".name input", "Asha"); lap.click("li:nth-child(1) >> text=Sit here")
        lap.select_option("[aria-label='Seat 3']", "medium"); lap.select_option("[aria-label='Seat 4']", "hard"); url = lap.inner_text(".invite span")
        ph.goto(url); ph.fill(".name input", "Ben"); ph.click("li:nth-child(2) >> text=Sit here"); lap.wait_for_selector("text=Ben"); lap.screenshot(path=OUT / "2-lobby.png"); lap.click("text=Start the game")
        lap.wait_for_timeout(2500); lap.screenshot(path=OUT / "x1.png"); ph.screenshot(path=OUT / "x2.png"); print("started", flush=True)
        t0 = time.time(); n = 0; shots = set(); reloaded = False
        while time.time() - t0 < 900:
            over = 0
            for p, who in ((lap, "laptop"), (ph, "phone")):
                if p.query_selector(".modal .end"): over += 1; continue
                e = p.query_selector("text=End turn")
                if e and e.is_visible(): e.click(); n += 1; print(who, p.inner_text('.gauge').split()[0], p.inner_text('.gauge li.now'), flush=True); p.wait_for_timeout(60); continue
                h = p.query_selector(".foot >> text=Hint")
                if h and h.is_visible() and h.is_enabled():
                    g = p.inner_text(".gauge"); key = (who, g.split()[0])
                    if key not in shots and int(p.inner_text(".gauge li.now")) >= 5: shots.add(key); p.wait_for_timeout(400); p.screenshot(path=OUT / f"{'3' if key[1] == 'River' else '4'}-{key[1].lower()}-{who}.png")
                    if who == "phone" and not reloaded and n > 12: p.reload(); p.wait_for_selector(".hand"); reloaded = True; continue     # reconnect in the middle of a game
                    try: h.click(timeout=1000); p.wait_for_selector("text=Do this", timeout=6000); p.click("text=Do this", timeout=1500); n += 1; p.wait_for_timeout(80)
                    except Exception as x:
                        if "Timeout" not in str(x): raise
            if over == 2: break
            lap.wait_for_timeout(40)
        assert over == 2, "the game did not finish"
        lap.wait_for_selector(".miss"); lap.screenshot(path=OUT / "5-end.png"); ph.wait_for_timeout(300); ph.screenshot(path=OUT / "5-end-phone.png"); print(lap.inner_text(".end table"))
        lap.click("text=Watch the replay"); lap.wait_for_selector(".replay .bar"); lap.fill(".bar input", "60"); lap.wait_for_timeout(700); lap.screenshot(path=OUT / "6-replay.png")
        print(f"finished in {time.time() - t0:.0f} s, {n} clicks through the interface, phone reloaded mid-game: {reloaded}, browser errors: {problems or 'none'}")
        b.close()
finally: srv.terminate(); srv.wait()
sys.exit(bool(problems))
