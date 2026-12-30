"""Walk through the interactive lesson, build and link by clicking the map, and try undo, tiles, rules and sound.
usage: python tests/browser_tutorial.py [output folder]"""
import os, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
R = Path(__file__).resolve().parent.parent; OUT = Path(sys.argv[1] if len(sys.argv) > 1 else R / "docs/screenshots"); OUT.mkdir(parents=True, exist_ok=True); PORT = 8124; bad = []
srv = subprocess.Popen([sys.executable, "run.py", "--dev", "--no-browser", "--port", str(PORT)], cwd=R, env=dict(os.environ, IW_FAST_BOTS="1"), stdout=subprocess.DEVNULL)
for _ in range(100):
    try: urllib.request.urlopen(f"http://localhost:{PORT}/api/data"); break
    except OSError: time.sleep(.3)
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"), args=["--no-sandbox"]); p = b.new_page(viewport=dict(width=1366, height=768)); p.set_default_timeout(15000)
        p.on("pageerror", lambda e: bad.append(str(e))); p.on("console", lambda m: bad.append(m.text) if m.type == "error" else None)
        p.goto(f"http://localhost:{PORT}"); p.click("text=Learn by playing"); p.wait_for_selector(".lesson"); assert "Step 1" in p.inner_text(".lesson"); p.click(".lesson .go"); p.click(".lesson .go"); assert "Build something" in p.inner_text(".lesson")
        p.wait_for_selector(".kinds button:has-text('Build')"); p.click(".kinds button:has-text('Build')"); p.wait_for_selector(".inds"); p.wait_for_timeout(200); p.screenshot(path=OUT / "7-lesson.png")
        p.click(".inds button:not([disabled])"); p.wait_for_timeout(200)
        if p.query_selector(".site.can"): p.screenshot(path=OUT / "8-choose-site.png"); p.click(".site.can"); p.wait_for_timeout(200)
        if p.query_selector(".card.can"): p.click(".card.can")
        p.wait_for_selector("text=Turn finished"); p.wait_for_selector(".tile"); p.click(".foot button:has-text('Undo')"); p.wait_for_selector("text=Choose one"); assert "End your turn" in p.inner_text(".lesson") or "Build" in p.inner_text(".lesson")
        p.click(".kinds button:has-text('Build')"); p.click(".inds button:not([disabled])"); p.wait_for_timeout(200)
        if p.query_selector(".site.can"): p.click(".site.can"); p.wait_for_timeout(200)
        if p.query_selector(".card.can"): p.click(".card.can")
        p.click("text=End turn"); p.wait_for_selector("text=2 actions left"); p.wait_for_selector("text=Reach a demand house")
        p.click(".kinds button:has-text('Link')"); p.wait_for_timeout(200); p.focus(".route.can .hit"); p.keyboard.press("Enter"); p.wait_for_selector(".card.can"); p.click(".card.can"); p.wait_for_selector("text=1 action left"); p.wait_for_selector("text=Sell, or build")
        p.click(".log button.link"); p.wait_for_selector(".log em"); p.click(".tools >> text=Tiles"); p.wait_for_selector(".modal table"); p.screenshot(path=OUT / "9-tiles.png"); p.keyboard.press("Escape")
        p.click(".tools >> text=Rules"); p.frame_locator(".rules").locator("h1").wait_for(); p.screenshot(path=OUT / "10-rules.png"); p.click(".modal header button"); p.click("text=Sound on"); p.wait_for_selector("text=Sound off")
        p.click(".foot >> text=Hint"); p.wait_for_selector(".hint"); p.screenshot(path=OUT / "11-hint.png"); print("lesson and controls work; browser errors:", bad or "none"); b.close()
finally: srv.terminate(); srv.wait()
sys.exit(bool(bad))
