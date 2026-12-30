"""Start Ironwater. This is the only command you need:  python run.py
The first run makes a private folder (.venv) for its packages and compiles the engine. Later runs start at once.
Options: --port 8000   --no-browser   --dev (use the Python you are running, without .venv)"""
import argparse, os, socket, subprocess, sys, threading, time, webbrowser
from pathlib import Path
ROOT = Path(__file__).resolve().parent
ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=8000); ap.add_argument("--no-browser", action="store_true"); ap.add_argument("--dev", action="store_true"); o = ap.parse_args()
if sys.version_info < (3, 10): sys.exit("Ironwater needs Python 3.10 or newer. You have " + sys.version.split()[0])

venv = ROOT / ".venv"; py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not o.dev and Path(sys.prefix).resolve() != venv.resolve():
    if not py.exists(): print("Setting up (first run only)..."); subprocess.check_call([sys.executable, "-m", "venv", str(venv)])
    want, have = (ROOT / "requirements.txt").read_text(), venv / "installed.txt"
    if not have.exists() or have.read_text() != want:
        subprocess.check_call([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(ROOT / "requirements.txt")]); have.write_text(want)
    try: sys.exit(subprocess.call([str(py), str(ROOT / "run.py"), *sys.argv[1:]]))
    except KeyboardInterrupt: sys.exit(0)

os.chdir(ROOT); sys.path.insert(0, str(ROOT))
with socket.socket() as s:
    if s.connect_ex(("127.0.0.1", o.port)) == 0: sys.exit(f"Port {o.port} is already in use. Try: python run.py --port {o.port + 1}")
from server.app import app                                   # compiles the engine when needed
import uvicorn
def lan():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s: s.connect(("10.255.255.255", 1)); return s.getsockname()[0]
    except OSError: return None
print(f"\nIronwater is running.\n  On this computer:      http://localhost:{o.port}")
if lan(): print(f"  On the same Wi-Fi:     http://{lan()}:{o.port}")
print("  With friends anywhere: see 'Play with friends' in README.md\nPress Ctrl+C to stop.\n")
if not o.no_browser: threading.Thread(target=lambda: (time.sleep(1.5), webbrowser.open(f"http://localhost:{o.port}")), daemon=True).start()
uvicorn.run(app, host="0.0.0.0", port=o.port, log_level="warning")
