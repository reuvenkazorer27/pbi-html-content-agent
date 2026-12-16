# -*- coding: utf-8 -*-
"""English game-night dashboard of an indoor arena, written into an existing PBIP as page `garden`. Reuses the stadium
engine (gen_stadium.py) by swapping its geometry, data, palette and wording.

  python -I gen_arena.py <folder holding X.pbip>        write tables, measures, page (run `node build.mjs` first)
  python -I gen_arena.py --query <dir>                  DAX test queries of the shell (all / one game type / one level / empty)

Shape: after Madison Square Garden, New York (public figures: a round drum about 124 m across under a cable-hung roof,
a 28.65 x 15.24 m NBA court, a lower 100 level, a suite ring and an upper 200 level, about 19,800 seats for basketball).
Approximate, from photos and published dimensions. Data: INVENTED - 25 home games with no opponents named; every
ticket, scan, spend and incident number is generated below (seeded), none of it the real team's or venue's.
Colours: team-style blue, orange and silver on a LIGHT ground; no logos or marks."""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
import gen_demo
import gen_stadium as gs

P, se, quad, noise, area = gs.P, gs.se, gs.quad, gs.noise, gs.area

# ---------------------------------------------------------------- palette: light ground, team blue and orange
BLUE, ORANGE, SILVER = "#006bb6", "#f58426", "#9aa3ad"
gs.BG, gs.PANEL, gs.LINE, gs.GRIDC = "#eef2f7", "#ffffff", "#d3dbe6", "#e4eaf2"
gs.TX, gs.TX2, gs.TX3 = "#0e1a2b", "#46566e", "#66768d"
gs.RED, gs.GOLD = BLUE, ORANGE
gs.RAMP = ["#cfe1f3", "#8dbbe6", "#4a8fd0", "#0f63ad", "#003d78"]          # occupancy, low (pale) to full (deep blue)
gs.NODATA = "#a3a9b3"
gs.UP, gs.DOWN = "#c2410c", "#0f63ad"
gs.COMP_COL = {"Regular season": BLUE, "NBA Cup": ORANGE, "Preseason": SILVER}
gs.TRACK, gs.GLOW, gs.BADGE_GLOW, gs.MODEBG, gs.ACCENT, gs.ON_ACCENT = "#e6ebf2", "rgba(0,107,182,.10)", "rgba(0,107,182,.30)", "rgba(255,255,255,.92)", BLUE, "#ffffff"
gs.ICON_SOFT = "rgba(0,107,182,.12)"
gs.PAGE_ID, gs.PAGE_NAME, gs.VPFX, gs.MONO = "garden", "Garden", "mg", "MSG"
gs.VENUE, gs.SEASON = "Madison Square Garden", "2026/27"

# ---------------------------------------------------------------- geometry
gs.A0, gs.B0, gs.NEXP = 19.5, 12.5, 2.4          # bowl's inner edge: a rounded rectangle just outside the court
gs.TOTAL_SEATS = 19812
DRUM, ROOF_Z = 62.0, 45.0
TIERS = [("100 Level", "1", 0.0, 15.0, 0.0, 1.0, 8.5, 24, 1.0),
         ("Suites", "S", 15.6, 19.0, 9.6, 1.1, 1.8, 16, 0.35),
         ("200 Level", "2", 19.6, 36.0, 12.0, 1.6, 15.5, 24, 1.0)]


def side_of(x, y):
    if abs(x) / gs.A0 >= abs(y) / gs.B0:
        return "8th Ave End" if x > 0 else "7th Ave End"
    return "33rd St Side" if y > 0 else "31st St Side"


BLOCKS = []
for tier, code, d0, d1, z0, h0, rise, nb, w in TIERS:
    for k in range(nb):
        t0, t1 = 2 * math.pi * (k - 0.5) / nb + 0.008, 2 * math.pi * (k + 0.5) / nb - 0.008
        ts = [t0 + (t1 - t0) * i / 6 for i in range(7)]
        poly = [se(d0, t) for t in ts] + [se(d1, t) for t in reversed(ts)]
        cx, cy = se((d0 + d1) / 2, (t0 + t1) / 2)
        key = f"{code}{k + 1:02d}"
        BLOCKS.append([key, ("Suite " if code == "S" else "Section ") + key, side_of(cx, cy), tier,
                       " ".join(f"{x:.1f},{y:.1f}" for x, y in poly), z0, h0, f"{gs.A0},{gs.B0},{gs.NEXP},{d0},{d1},{rise}", area(poly) * w])
scale = gs.TOTAL_SEATS / sum(b[8] for b in BLOCKS)
for b in BLOCKS:
    b[8] = int(round(b[8] * scale))
BLOCKS[0][8] += gs.TOTAL_SEATS - sum(b[8] for b in BLOCKS)
GAPS = {("208", 6), ("S05", 15)}                 # gate scanner faults: no scan count (grey, never zero)
COMPS = {1: "Preseason", 2: "Preseason", 8: "NBA Cup", 12: "NBA Cup"}
MATCHES = [(m, f"G{m:02d}", COMPS.get(m, "Regular season")) for m in range(1, 26)]
SOLD = {"Regular season": 0.986, "NBA Cup": 0.992, "Preseason": 0.80}
SPEND = {"100 Level": 41.0, "Suites": 185.0, "200 Level": 27.0}

ROWS = []
for key, _, side, tier, _, _, _, _, cap in BLOCKS:
    for m, ml, comp in MATCHES:
        s = SOLD[comp] + 0.008 * noise(m, len(key), ord(key[1]) + ord(key[2]), 4)
        sold = int(round(cap * min(1.0, s)))
        ns = 0.026 + 0.014 * (noise(m, ord(key[2]), 7) + 1) / 2
        if comp == "Preseason":
            ns += 0.045
        if tier == "Suites" and comp == "Preseason":
            ns += 0.09                        # corporate suites sold for preseason nights, then left empty
        att = int(round(sold * (1 - ns)))
        spend = SPEND[tier] * (1.08 if comp == "NBA Cup" else 1.0) * (1 + 0.07 * noise(m, ord(key[1]), ord(key[2]), 11))
        inc = max(0, int(round(0.2 + 1.0 * noise(m, ord(key[2]), 13))))
        ROWS.append((key, side, tier, cap, m, ml, comp, sold, None if (key, m) in GAPS else att, round(att * spend, 2), inc))
gs.BLOCKS, gs.ROWS = BLOCKS, ROWS
gs.GROUPS = [(s, t) for s in ("7th Ave End", "33rd St Side", "8th Ave End", "31st St Side") for t in ("200 Level", "Suites", "100 Level")]
gs.SHORT = {"7th Ave End": "7th Ave", "33rd St Side": "33rd St", "8th Ave End": "8th Ave", "31st St Side": "31st St"}


# ---------------------------------------------------------------- static structure
FAR = (math.radians(135), math.radians(315))     # the half of the drum away from the camera: a cutaway, seats stay visible


def circle_wall(r, z0, z1, n=72, span=FAR):
    t = []
    for k in range(n):
        a0, a1 = span[0] + (span[1] - span[0]) * k / n, span[0] + (span[1] - span[0]) * (k + 1) / n
        quad(t, P(r * math.cos(a0), r * math.sin(a0), z0), P(r * math.cos(a1), r * math.sin(a1), z0),
             P(r * math.cos(a1), r * math.sin(a1), z1), P(r * math.cos(a0), r * math.sin(a0), z1))
    return t


def circle_ring(r0, r1, z, n=144, span=(0.0, 2 * math.pi)):
    t = []
    for k in range(n):
        a0, a1 = span[0] + (span[1] - span[0]) * k / n, span[0] + (span[1] - span[0]) * (k + 1) / n
        quad(t, P(r0 * math.cos(a0), r0 * math.sin(a0), z), P(r0 * math.cos(a1), r0 * math.sin(a1), z),
             P(r1 * math.cos(a1), r1 * math.sin(a1), z), P(r1 * math.cos(a0), r1 * math.sin(a0), z))
    return t


def rect(x0, y0, x1, y1, z):
    t = []
    quad(t, P(x0, y0, z), P(x1, y0, z), P(x1, y1, z), P(x0, y1, z))
    return t


def court_lines():
    s, z = [], 0.12
    seg = lambda x0, y0, x1, y1: s.extend(P(x0, y0, z) + P(x1, y1, z))
    L, W = 14.325, 7.62
    for a in ((-L, -W, L, -W), (L, -W, L, W), (L, W, -L, W), (-L, W, -L, -W), (0, -W, 0, W)):
        seg(*a)

    def arc(cx, cy, r, a0, a1, n=24):
        for k in range(n):
            p0, p1 = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
            seg(cx + r * math.cos(p0), cy + r * math.sin(p0), cx + r * math.cos(p1), cy + r * math.sin(p1))
    arc(0, 0, 1.83, 0, 2 * math.pi, 32)
    for sg in (1, -1):
        hx = sg * (L - 1.575)                                   # the basket
        ft = sg * (L - 5.79)
        seg(sg * L, -2.44, ft, -2.44); seg(ft, -2.44, ft, 2.44); seg(ft, 2.44, sg * L, 2.44)
        arc(ft, 0, 1.83, 0, 2 * math.pi, 28)
        cut = math.asin(6.71 / 7.24)                            # three-point line: straights 0.91 m in from each side
        sx = hx - sg * 7.24 * math.cos(cut)
        seg(sg * L, -6.71, sx, -6.71); seg(sg * L, 6.71, sx, 6.71)
        b0 = (math.pi - cut) if sg > 0 else -cut
        b1 = (math.pi + cut) if sg > 0 else cut
        arc(hx, 0, 7.24, b0, b1, 30)
    return s


def drum_lines():
    s = []
    for k in range(49):                                        # vertical cladding fins, far half only
        a = FAR[0] + (FAR[1] - FAR[0]) * k / 48
        s += P(DRUM * math.cos(a), DRUM * math.sin(a), 0.3) + P(DRUM * math.cos(a), DRUM * math.sin(a), ROOF_Z - 0.4)
    for z in (0.3, ROOF_Z):                                    # the whole outline at the base and the roof edge
        for k in range(144):
            a0, a1 = 2 * math.pi * k / 144, 2 * math.pi * (k + 1) / 144
            s += P(DRUM * math.cos(a0), DRUM * math.sin(a0), z) + P(DRUM * math.cos(a1), DRUM * math.sin(a1), z)
    return s


def roof_lines():
    s = []
    for k in range(25):                                        # the cable-hung roof: radial cables, far half only
        a = FAR[0] + (FAR[1] - FAR[0]) * k / 24
        s += P(5 * math.cos(a), 5 * math.sin(a), ROOF_Z + 0.4) + P(DRUM * math.cos(a), DRUM * math.sin(a), ROOF_Z + 0.4)
    for r in (5.0,):
        for k in range(96):
            a0, a1 = 2 * math.pi * k / 96, 2 * math.pi * (k + 1) / 96
            s += P(r * math.cos(a0), r * math.sin(a0), ROOF_Z + 0.4) + P(r * math.cos(a1), r * math.sin(a1), ROOF_Z + 0.4)
    return s


def static_layers():
    floor = []
    for k in range(144):                                       # arena floor inside the bowl's front edge
        a0, a1 = 2 * math.pi * k / 144, 2 * math.pi * (k + 1) / 144
        floor += P(0, 0, 0.04) + P(*se(-0.3, a1), 0.04) + P(*se(-0.3, a0), 0.04)
    key = rect(14.325 - 5.79, -2.44, 14.325, 2.44, 0.09) + rect(-14.325, -2.44, -14.325 + 5.79, 2.44, 0.09)
    lines = [{"s": court_lines(), "c": "#ffffff", "o": 0.95},
             {"s": drum_lines(), "c": "#7f8da0", "o": 0.45, "f": 1},
             {"s": roof_lines(), "c": "#7f8da0", "o": 0.5, "f": 1}]
    solids = [{"t": floor, "c": "#0b3f78", "r": 0.8},                                        # blue apron
              {"t": rect(-14.325, -7.62, 14.325, 7.62, 0.07), "c": "#d9a86a", "r": 0.55},  # maple court
              {"t": key, "c": BLUE, "r": 0.6},
              {"t": circle_ring(0.0, DRUM, 0.01), "c": "#dde3ea", "r": 0.9},               # concourse floor
              {"t": circle_wall(DRUM, 0.0, ROOF_Z), "c": "#c9d2dd", "o": 0.55, "r": 0.5, "m": 0.1, "f": 1},
              {"t": circle_ring(DRUM - 4.0, DRUM + 0.4, ROOF_Z, 72, FAR), "c": "#e9edf2", "o": 0.95, "r": 0.5, "f": 1},
              ]
    return lines, solids


gs.static_layers = static_layers
gs.badge = lambda: (f"<div class='mk' style='width:54px;height:54px;border-radius:50%;background-color:{BLUE};border:3px solid {ORANGE};"
                    "color:#ffffff;font:800 15px Segoe UI,sans-serif;display:flex;align-items:center;justify-content:center'>MSG</div>")
gs.CFG = {**gs.CFG,
          "ramp": gs.RAMP, "noDataColor": gs.NODATA, "bg": gs.BG, "fogColor": gs.BG, "fogNear": 2.3, "fogFar": 3.6,
          "shadowOpacity": 0.09, "edge": "#ffffff", "edgeOpacity": 0.55, "ghostColor": "#7d8ca3", "ghostOpacity": 0.12,
          "ghostEdgeOpacity": 0.3, "flagEdge": ORANGE, "glass": "#2f63a8", "glassRough": 0.8,
          "modes": [{"id": "photo", "label": "Photo"}, {"id": "facade", "label": "Garden"}, {"id": "energy", "label": "Occupancy"}], "mode": "photo",
          "plate": gen_demo.plate("msg", width=1100, quality=72, pos="50% 40%"),
          "fitScale": 0.72, "elev": 0.62, "targetY": 0.3, "sun": 1.25, "hemi": 1.25,
          "tipBg": "rgba(255,255,255,.97)", "tipText": gs.TX}

# ---------------------------------------------------------------- wording and names (model and shell only)
gs.REPL = [("StadiumBlock", "ArenaSection"), ("BlockMatch", "SectionGame"), ("Stadium Shell", "Arena Shell"), ("Block Row", "Section Row"),
           ("Matchday operations", "Knicks game nights"), ("76 seating blocks in 3D", f"{len(BLOCKS)} seating sections in 3D"),
           ("shape after the real stadium", "shape after the real arena"), ("The stadium · seating blocks", "The Garden · seating sections"),
           ("Attendance by matchday", "Attendance by game"), ("stand, tier, matchday", "side, level, game"),
           ("Occupancy by stand", "Occupancy by side"), ("Emptiest blocks", "Emptiest sections"), ("No blocks in view", "No sections in view"),
           ("blocks with scanner gaps", "sections with scanner gaps"), ("on a block", "on a section"), ("Block ", "Section "),
           ("turnstile", "gate"), ("All tiers", "All levels"), ('" tier"', '" level"'), ("All competitions", "All game types"),
           ('>M" & FORMAT', '>G" & FORMAT'), ("/ match", "/ game"), ("per match", "per game"), ("matches with scans", "games with scans"),
           ("No matches in view", "No games in view"), ("Matchdays in view", "Games in view"), ("£", "$"),
           (">Tier<", ">Level<"), (">Competition<", ">Game type<")]
gs.QV = {"all": None, "comp": 'BlockMatch[Competition] = "Preseason"', "tier": 'BlockMatch[Tier] = "Suites"', "empty": 'BlockMatch[Block] = "none"'}
_tag = gen_demo.tag
gen_demo.tag = gs.tag = lambda name: _tag(gs.sub(name))   # own lineage tags, never the stadium's

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        gs.query(sys.argv[2])
    else:
        gs.main(sys.argv[1] if len(sys.argv) > 1 else ".")
