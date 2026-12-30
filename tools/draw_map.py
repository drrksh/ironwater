"""Draw docs/map.svg from data/map.yaml. For the rulebook only; the web client has its own map."""
from pathlib import Path
import yaml
R = Path(__file__).resolve().parent.parent
M = yaml.safe_load((R / "data/map.yaml").read_text()); T, H = M["towns"], M["demand_houses"]
REG = {"uplands": "#c9a26b", "midriver": "#8fb8a8", "coast": "#7fb0d6", "west_arm": "#b79bd0", "east_fens": "#d79a94"}
AB = {"colliery": "C", "forge": "F", "teahouse": "T", "loom": "L", "kiln": "K", "glassworks": "G"}
W, Hh = M["canvas"]; o = []
a = o.append
a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Hh+110}" font-family="Helvetica, Arial, sans-serif">')
a(f'<rect width="{W}" height="{Hh+110}" fill="#12161a"/>')
at = lambda n: (T.get(n) or H[n])["at"]
def line(x1, y1, x2, y2, eras, r):
    if eras == ["river"]: s = 'stroke="#4f9fd8" stroke-width="5"'
    elif eras == ["rail"]: s = 'stroke="#8b939b" stroke-width="4" stroke-dasharray="3 8" stroke-linecap="round"'
    else: s = 'stroke="#56616b" stroke-width="6"'
    a(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" {s}/>')
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    for k, t, c in (("long", "+tea", "#e3b75f"), ("low", "low", "#6fc0e8")):
        if r.get(k):
            a(f'<rect x="{mx-19}" y="{my-10}" width="38" height="20" rx="10" fill="#12161a" stroke="{c}"/>'
              f'<text x="{mx}" y="{my+4.5}" font-size="13" text-anchor="middle" fill="{c}">{t}</text>')
for r in M["routes"]: line(*at(r["a"]), *at(r["b"]), r["eras"], r)
for t in T.values():
    x, y = t["at"]; n = len(t["sites"]); w = 38; c = REG[t["region"]]; tw = max(n * (w + 4) + 10, len(t["name"]) * 9 + 18)
    a(f'<rect x="{x-tw/2}" y="{y-34}" width="{tw}" height="68" rx="9" fill="#1d242a" stroke="{c}" stroke-width="2"/>')
    a(f'<text x="{x}" y="{y-15}" font-size="16" font-weight="bold" text-anchor="middle" fill="{c}">{t["name"]}</text>')
    for i, s in enumerate(t["sites"]):
        sx = x + (i - (n - 1) / 2) * (w + 4)
        a(f'<rect x="{sx-w/2}" y="{y-6}" width="{w}" height="32" rx="5" fill="#2b343b"/>'
          f'<text x="{sx}" y="{y+16}" font-size="16" text-anchor="middle" fill="#e8ecef">{"/".join(AB[q] for q in s)}</text>')
for h in H.values():
    x, y = h["at"]; w = len(h["name"]) * 8.2 + 24; mp = h["min_players"]
    a(f'<rect x="{x-w/2}" y="{y-24}" width="{w}" height="48" rx="24" fill="#e8ecef"/>'
      f'<text x="{x}" y="{y-1}" font-size="15" font-weight="bold" text-anchor="middle" fill="#12161a">{h["name"]}</text>'
      f'<text x="{x}" y="{y+15}" font-size="12" text-anchor="middle" fill="#3b454d">{"always open" if mp == 2 else f"{mp}+ players" if mp < 4 else "4 players"}</text>')
y = Hh + 25
for x, e, t in ((40, ["river", "rail"], "boat, then rail"), (270, ["rail"], "rail only"), (450, ["river"], "boat only")):
    line(x, y, x + 50, y, e, {}); a(f'<text x="{x+62}" y="{y+5}" font-size="15" fill="#e8ecef">{t}</text>')
a(f'<text x="640" y="{y+5}" font-size="15" fill="#e8ecef"><tspan fill="#e3b75f">+tea</tspan> rail here uses 1 tea    '
  f'<tspan fill="#6fc0e8" dx="14">low</tspan> no new rail in the high-water round</text>')
a(f'<text x="40" y="{y+36}" font-size="15" fill="#e8ecef">C colliery   F forge   T teahouse   L loom   K kiln   G glassworks. One box is one building site; C/F means either fits.</text>')
x = 40
for k, v in M["regions"].items():
    a(f'<rect x="{x}" y="{y+52}" width="14" height="14" rx="3" fill="{REG[k]}"/><text x="{x+20}" y="{y+64}" font-size="15" fill="#e8ecef">'
      f'{v["name"]} ({"always open" if v["min_players"] == 2 else "3+ players" if v["min_players"] == 3 else "4 players"})</text>'); x += 225
a("</svg>"); (R / "docs/map.svg").write_text("\n".join(o))
