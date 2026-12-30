import sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
for p in (R, R / "tools", R / "tools/paper", R / "tests"): sys.path.insert(0, str(p))
