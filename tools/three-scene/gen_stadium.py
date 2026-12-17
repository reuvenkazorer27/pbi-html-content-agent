# -*- coding: utf-8 -*-
"""English matchday dashboard of a football stadium, written into an existing PBIP as page `stadium`.

  python -I gen_stadium.py <folder holding X.pbip>        write tables, measures, page (run `node build.mjs` first)
  python -I gen_stadium.py --query <dir>                  DAX test queries of the shell (all / one comp / one tier / empty)

Shape: after Emirates Stadium, London (public figures: 105 x 68 m pitch, three tiers - lower, club level, upper -
about 60,700 seats, an oval bowl under a ring roof carried by two pairs of long trusses). Approximate, built from
photos and published dimensions, not from drawings.
Data: INVENTED - 25 matchdays with no opponents named; every ticket, scan, spend and incident number is generated
below (seeded). None of it is the real club's. Colours: club-style red, white, navy and gold; no crest, no marks."""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
from gen_demo import (kpi_chip, pin_css, plate, PLATE_CSS, KPI_ICON_CSS, REGULAR, VC_SCHEMA, lit, column, measure, chrome, measure_field, column_field, dax_str, tag)

HERE = os.path.dirname(os.path.abspath(__file__))
SECURE = "htmlContent443BE3AD55E043BF878BED274D3A6865"
PAGE_ID = "stadium"
VENUE = "Emirates Stadium"
SEASON = "2025/26"

# palette: deep navy ground, club red, gold, white
BG, PANEL, LINE, GRIDC = "#120609", "#1f0a10", "#46141f", "#1a080d"     # near-black with a red cast, not navy
TX, TX2, TX3 = "#fbf5f5", "#dcbfc3", "#b39599"
RED, GOLD, NAVY = "#ef0107", "#d9a943", "#063672"           # club red, gold trim, navy (only in the cup colour)
RAMP = ["#5e1a26", "#8f1a28", "#c2121f", "#ef0107", "#ffffff"]     # occupancy, low (dark red) to full (white, the home kit)
NODATA = "#6b6f7a"
UP, DOWN = "#ff9b93", "#f2c66a"            # worse / better
TRACK, GLOW, BADGE_GLOW, MODEBG, ACCENT, ON_ACCENT = "#3a121b", "rgba(239,1,7,.16)", "rgba(239,1,7,.45)", "rgba(18,6,9,.82)", RED, "#ffffff"
ICON_SOFT = "rgba(239,1,7,.16)"     # KPI icon chip tint (glyph in ACCENT)
KPI_ICON = {"Average attendance": "people", "Occupancy": "chart", "No-show rate": "alert", "Spend per head": "money",
            "Matchdays in view": "list", "Scan coverage": "check"}
PAGE_NAME, VPFX, MONO = "Stadium", "sd", "ES"
REPL = []      # (old, new) text swaps applied to the model and the shell (never to the 3D body): lets another venue reuse this file


QV = None      # test filters for --query (None = the stadium's)


def sub(t):
    for a, b in REPL:
        t = t.replace(a, b)
    return t


COMP_COL = {"League": RED, "Europe": GOLD, "FA Cup": "#ffffff", "League Cup": "#7f9bd6"}

# ---------------------------------------------------------------- geometry (metres; x along the pitch length)
A0, B0, NEXP = 59.0, 42.0, 2.6            # bowl's inner edge: a superellipse just outside the pitch
TOTAL_SEATS = 60704


def se(d, th):
    a, b = A0 + d, B0 + d
    c, s = math.cos(th), math.sin(th)
    return (a * math.copysign(abs(c) ** (2 / NEXP), c), b * math.copysign(abs(s) ** (2 / NEXP), s))


def area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def noise(*k):
    v = math.sin(sum((i + 1) * 12.9898 * x for i, x in enumerate(k)) + 78.233) * 43758.5453
    return (v - math.floor(v)) * 2 - 1


# tier: name, code, d0, d1, base z, front height, rise to the back, blocks, seat weight (club seats are wider)
TIERS = [("Lower", "L", 0.0, 24.0, 0.0, 1.4, 11.0, 28, 1.0),
         ("Club", "C", 24.6, 31.0, 12.6, 1.2, 3.4, 20, 0.62),
         ("Upper", "U", 31.6, 58.0, 17.4, 2.2, 20.5, 28, 1.0)]


def stand_of(x, y):
    if abs(x) / A0 >= abs(y) / B0:
        return "North Bank" if x > 0 else "Clock End"
    return "East Stand" if y > 0 else "West Stand"


BLOCKS = []           # (key, label, stand, tier, footprint, z, h, rake, area)
for tier, code, d0, d1, z0, h0, rise, nb, w in TIERS:
    for k in range(nb):
        t0, t1 = 2 * math.pi * (k - 0.5) / nb + 0.006, 2 * math.pi * (k + 0.5) / nb - 0.006
        ts = [t0 + (t1 - t0) * i / 6 for i in range(7)]
        poly = [se(d0, t) for t in ts] + [se(d1, t) for t in reversed(ts)]
        cx, cy = se((d0 + d1) / 2, (t0 + t1) / 2)
        BLOCKS.append([f"{code}{k + 1:02d}", f"Block {code}{k + 1:02d}", stand_of(cx, cy), tier,
                       " ".join(f"{x:.1f},{y:.1f}" for x, y in poly), z0, h0, f"{A0},{B0},{NEXP},{d0},{d1},{rise}", area(poly) * w])
scale = TOTAL_SEATS / sum(b[8] for b in BLOCKS)
for b in BLOCKS:
    b[8] = int(round(b[8] * scale))
BLOCKS[0][8] += TOTAL_SEATS - sum(b[8] for b in BLOCKS)
AWAY = {b[0] for b in BLOCKS if b[3] == "Lower" and b[2] == "Clock End"}
AWAY = set(sorted(AWAY)[-2:])               # the away allocation: two lower blocks in one end
GAPS = {("U07", 9), ("L20", 17), ("C04", 21)}   # turnstile scanner faults: no scan count (grey, never zero)

COMPS = {4: "Europe", 7: "Europe", 9: "League Cup", 11: "Europe", 13: "FA Cup", 15: "Europe", 18: "FA Cup"}
MATCHES = [(m, f"M{m:02d}", COMPS.get(m, "League")) for m in range(1, 26)]
NM = 25                # matches (columns of the heat map and bars of the trend)
TICK = lambda m: m if m % 4 == 1 else ""      # heat-map column labels
BAR_LABEL = '"M" & FORMAT ( [Value], "00" )'   # DAX: the trend's tick label
SOLD = {"League": 0.994, "Europe": 0.972, "FA Cup": 0.935, "League Cup": 0.87}
SPEND = {"Lower": 9.4, "Club": 34.0, "Upper": 7.9}

ROWS = []             # (key, stand, tier, cap, match, label, comp, sold, attended or None, sales, incidents)
for key, _, stand, tier, _, _, _, _, cap in BLOCKS:
    for m, ml, comp in MATCHES:
        s = SOLD[comp] + 0.006 * noise(m, len(key), ord(key[1]) + ord(key[2]))
        if key in AWAY:
            s = {"League": 0.99, "Europe": 0.86, "FA Cup": 0.64, "League Cup": 0.48}[comp]
        sold = int(round(cap * min(1.0, s)))
        ns = 0.024 + 0.012 * (noise(m, ord(key[2]), 5) + 1) / 2
        if comp != "League":
            ns += 0.028
        if tier == "Club" and comp == "Europe":
            ns += 0.095                     # corporate seats sold for weeknight European games, then unused
        att = int(round(sold * (1 - ns)))
        spend = SPEND[tier] * (1.12 if comp == "Europe" else 1.0) * (1 + 0.07 * noise(m, ord(key[1]), ord(key[2]), 9))
        inc = max(0, int(round(0.3 + 1.1 * noise(m, ord(key[2]), 3) + (1.6 if key in AWAY else 0))))
        ROWS.append((key, stand, tier, cap, m, ml, comp, sold, None if (key, m) in GAPS else att, round(att * spend, 2), inc))

# ---------------------------------------------------------------- static structure (lines and solids for the runtime)
def quad(out, a, b, c, d):
    out += a + b + c + a + c + d


def P(x, y, z):
    return [round(x, 2), round(z, 2), round(y, 2)]          # runtime order: x, height, y


def ring(d0, d1, z0, z1, n=144):
    t = []
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p00, p01, p10, p11 = se(d0, a0), se(d0, a1), se(d1, a0), se(d1, a1)
        quad(t, P(*p00, z0), P(*p01, z0), P(*p11, z1), P(*p10, z1))
    return t


def wall(d, z0, z1, n=144):
    t = []
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p0, p1 = se(d, a0), se(d, a1)
        quad(t, P(*p0, z0), P(*p1, z0), P(*p1, z1), P(*p0, z1))
    return t


def disc(d, z, n=144):
    t = []
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        t += P(0, 0, z) + P(*se(d, a1), z) + P(*se(d, a0), z)
    return t


def pitch_stripes():
    a, b = [], []
    for i in range(14):
        x0, x1 = -52.5 + 7.5 * i, -52.5 + 7.5 * (i + 1)
        quad(a if i % 2 else b, P(x0, -34, 0.06), P(x1, -34, 0.06), P(x1, 34, 0.06), P(x0, 34, 0.06))
    return a, b


def markings():
    s, z = [], 0.1
    seg = lambda x0, y0, x1, y1: s.extend(P(x0, y0, z) + P(x1, y1, z))
    for x0, y0, x1, y1 in ((-52.5, -34, 52.5, -34), (52.5, -34, 52.5, 34), (52.5, 34, -52.5, 34), (-52.5, 34, -52.5, -34), (0, -34, 0, 34)):
        seg(x0, y0, x1, y1)
    for sg in (1, -1):
        for depth, half in ((16.5, 20.16), (5.5, 9.16)):
            x = sg * (52.5 - depth)
            seg(sg * 52.5, -half, x, -half); seg(x, -half, x, half); seg(x, half, sg * 52.5, half)
        cx = sg * (52.5 - 11)
        for k in range(16):                                   # the arc outside the penalty area
            a0, a1 = math.radians(-53 + 106 * k / 16), math.radians(-53 + 106 * (k + 1) / 16)
            seg(cx - sg * 9.15 * math.cos(a0), 9.15 * math.sin(a0), cx - sg * 9.15 * math.cos(a1), 9.15 * math.sin(a1))
        seg(cx - 0.3, 0, cx + 0.3, 0)
    for k in range(48):
        a0, a1 = 2 * math.pi * k / 48, 2 * math.pi * (k + 1) / 48
        seg(9.15 * math.cos(a0), 9.15 * math.sin(a0), 9.15 * math.cos(a1), 9.15 * math.sin(a1))
    return s


ROOF_IN, ROOF_MID, ROOF_OUT = 7.0, 30.0, 66.0


def roof_z(d):
    return 46.0 - 3.0 * (d - ROOF_IN) / (ROOF_OUT - ROOF_IN)


def roof_lines():
    s = []
    for k in range(72):                                       # radial ribs
        a = 2 * math.pi * k / 72
        p0, p1 = se(ROOF_IN, a), se(ROOF_OUT, a)
        s += P(*p0, roof_z(ROOF_IN) + 0.2) + P(*p1, roof_z(ROOF_OUT) + 0.2)
    for d in (ROOF_IN, ROOF_MID, ROOF_OUT):                   # edge rings
        for k in range(144):
            a0, a1 = 2 * math.pi * k / 144, 2 * math.pi * (k + 1) / 144
            s += P(*se(d, a0), roof_z(d) + 0.2) + P(*se(d, a1), roof_z(d) + 0.2)
    # two pairs of long primary trusses (top and bottom chords, zig-zag web)
    def truss(x0, y0, x1, y1):
        n = int(math.hypot(x1 - x0, y1 - y0) / 8)
        for i in range(n):
            xa, ya = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
            xb, yb = x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n
            s.extend(P(xa, ya, 50.5) + P(xb, yb, 50.5) + P(xa, ya, 46.4) + P(xb, yb, 46.4))
            s.extend(P(xa, ya, 50.5 if i % 2 else 46.4) + P(xb, yb, 46.4 if i % 2 else 50.5))
    for sg in (1, -1):
        truss(-112, sg * 66, 112, sg * 66)
        truss(sg * 92, -86, sg * 92, 86)
    return s


def facade_lines():
    s = []
    for k in range(120):
        a = 2 * math.pi * k / 120
        p = se(60.2, a)
        s += P(*p, 0.5) + P(*p, 18.5)
    return s


def context():
    """the neighbourhood as faint generic massing: low terraces and blocks, not the real buildings, no data"""
    solids, lines = [], []
    for i in range(-6, 7):
        for j in range(-5, 6):
            cx, cy = i * 30 + 6 * noise(i, j, 1), j * 30 + 6 * noise(j, i, 2)
            if (abs(cx) / (A0 + 84)) ** 2.6 + (abs(cy) / (B0 + 84)) ** 2.6 < 1 or math.hypot(cx, cy) > 230:
                continue
            w, dd = 16 + 6 * noise(i, j, 3), 16 + 6 * noise(i, j, 4)
            h = max(7.0, 13 + 7 * noise(i, j, 5))
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - dd / 2, cy + dd / 2
            c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):
                quad(solids, P(ax, ay, 0), P(bx, by, 0), P(bx, by, h), P(ax, ay, h))
                lines += P(ax, ay, h) + P(bx, by, h)
            quad(solids, P(x0, y0, h), P(x1, y0, h), P(x1, y1, h), P(x0, y1, h))
    return solids, lines


def static_layers():
    sa, sb = pitch_stripes()
    lines = [{"s": markings(), "c": "#ffffff", "o": 0.85},
             {"s": roof_lines(), "c": "#ffffff", "o": 0.5},
             {"s": facade_lines(), "c": "#e9eef7", "o": 0.45}]
    solids = [{"t": disc(-0.5, 0.03), "c": "#2b6a36", "r": 0.95},
              {"t": sa, "c": "#3f8f48", "r": 0.95}, {"t": sb, "c": "#4ca355", "r": 0.95},
              {"t": ring(58.0, 74.0, 0.02, 0.02), "c": "#2a0c13", "r": 0.9},                  # podium
              {"t": wall(60.2, 0.0, 18.6), "c": "#c3c9cf", "o": 0.88, "r": 0.2, "m": 0.35},  # glass facade
              {"t": wall(58.3, 17.4, 40.6), "c": "#dfe5ee", "r": 0.6},                      # rear cladding of the upper tier
              {"t": ring(ROOF_IN, ROOF_MID, roof_z(ROOF_IN), roof_z(ROOF_MID)), "c": "#f4f7fb", "o": 0.3, "r": 0.3, "f": 1},
              {"t": ring(ROOF_MID, ROOF_OUT, roof_z(ROOF_MID), roof_z(ROOF_OUT)), "c": "#eef2f7", "o": 0.93, "r": 0.5, "f": 1}]
    return lines, solids


# ---------------------------------------------------------------- layout (1920 x 1080)
M, G = 24, 16
HEADER = (M, M, 1872, 72)
SLOT_COMP = (1920 - M - 220, M + 16, 220, 40)
SLOT_TIER = (SLOT_COMP[0] - G - 220, M + 16, 220, 40)
KPI_Y, KPI_H, KPI_N = 112, 124, 6
BODY_Y = KPI_Y + KPI_H + G
COLW = 440                                   # side columns; the stadium takes the centre, panels hug it on both sides
CX, CW = M + COLW + G, 1920 - 2 * M - 2 * COLW - 2 * G
RX = CX + CW + G
C3X = RX
HERO = (CX, BODY_Y, CW, 456)
BOT_Y = HERO[1] + HERO[3] + G
HEAT = (CX, BOT_Y, CW, 1080 - M - BOT_Y)
MIX = (M, BODY_Y, COLW, 232)
RANK = (M, MIX[1] + MIX[3] + G, COLW, 1080 - M - (MIX[1] + MIX[3] + G))
TREND = (RX, BODY_Y, COLW, 420)
EXC = (RX, TREND[1] + TREND[3] + G, COLW, 1080 - M - (TREND[1] + TREND[3] + G))
SCENE = (CX - 8, BODY_Y - 8, CW + 16, HERO[3] + 16)      # frameless, sized to the stadium: no empty strips beside it
RANK_N = (RANK[3] - 64) // 28

CFG = {
    "dir": "ltr", "title": "Occupancy", "unit": "of seats", "noData": "No scan data", "filtered": "Outside filter",
    "upTo": "under", "andUp": "and above", "heightLabel": "Height", "heightUnit": "m",
    "ramp": RAMP, "noDataColor": NODATA, "legend": False, "debug": False,
    "bg": BG, "ground": "#000000", "grid": "none", "transparent": True, "shadowOpacity": 0.4,
    "fogColor": BG, "fogNear": 1.9, "fogFar": 2.7,
    "edge": "#2a0a10", "edgeOpacity": 0.55, "ghostColor": "#e8c9cd", "ghostOpacity": 0.1, "ghostEdgeOpacity": 0.3,
    "toneMap": False, "sun": 1.35, "hemi": 1.1, "floorGap": 0, "mullion": 0, "flagEdge": GOLD,
    "modes": [{"id": "photo", "label": "Photo"}, {"id": "facade", "label": "Stadium"}, {"id": "energy", "label": "Occupancy"}], "mode": "photo",
    "plate": plate("emirates", width=1100, quality=72, pos="50% 55%"),       # an aerial photo; the pins stack as a card on it
    "glass": "#b8111d", "glassRough": 0.75, "glassMetal": 0.05,
    "fitScale": 0.52, "elev": 0.55, "targetY": 0.12,
    "tipBg": "rgba(31,10,16,.96)", "tipText": TX,
    "pins": {"n": 3, "order": "asc"}, "pinFmt": "pct", "pinDigits": 1,      # the three emptiest blocks
}

# ---------------------------------------------------------------- model
def block_tmdl():
    rows = ",\n".join("\t\t\t\t\t\t{" + ", ".join([dax_str(k), dax_str(lab), dax_str(st), dax_str(ti), dax_str(fp), str(z), str(h), dax_str(rk), str(cap)]) + "}"
                      for k, lab, st, ti, fp, z, h, rk, cap in BLOCKS)
    m = measure("StadiumBlock", "Block Row", ROW_DAX, None, "HTML") + measure("StadiumBlock", "Stadium Shell", shell_dax(), None, "HTML")
    cols = (column("StadiumBlock", "Block", "string") + column("StadiumBlock", "Label", "string") + column("StadiumBlock", "Stand", "string") +
            column("StadiumBlock", "Tier", "string") + column("StadiumBlock", "Footprint", "string") + column("StadiumBlock", "Z", "double", "0.0") +
            column("StadiumBlock", "H", "double", "0.0") + column("StadiumBlock", "Rake", "string") + column("StadiumBlock", "Seats", "int64", "#,0"))
    return (f"table StadiumBlock\n\tlineageTag: {tag('StadiumBlock')}\n\n" + m + cols +
            "\tpartition StadiumBlock = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tDATATABLE (\n"
            "\t\t\t\t\t\"Block\", STRING, \"Label\", STRING, \"Stand\", STRING, \"Tier\", STRING, \"Footprint\", STRING, \"Z\", DOUBLE, \"H\", DOUBLE, \"Rake\", STRING, \"Seats\", INTEGER,\n"
            f"\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t}}\n\t\t\t\t)\n\n")


def match_tmdl():
    rows = ",\n".join("\t\t\t\t\t\t\t{" + ", ".join([dax_str(k), dax_str(st), dax_str(ti), str(cap), str(m), dax_str(ml), dax_str(cp), str(sold),
                                                     "-1" if att is None else str(att), str(sales), str(inc)]) + "}"
                      for k, st, ti, cap, m, ml, cp, sold, att, sales, inc in ROWS)
    T = "BlockMatch"
    cols = (column(T, "Block", "string") + column(T, "Stand", "string") + column(T, "Tier", "string") + column(T, "Seats", "int64", "#,0") +
            column(T, "Match", "int64", "0") +
            column(T, "Matchday", "string").replace("\t\tsummarizeBy: none\n", "\t\tsummarizeBy: none\n\t\tsortByColumn: Match\n") +
            column(T, "Competition", "string") + column(T, "Sold", "int64", "#,0") + column(T, "Scanned", "int64", "#,0") +
            column(T, "SalesGBP", "double", "#,0") + column(T, "Incidents", "int64", "0"))
    return (f"table {T}\n\tlineageTag: {tag(T)}\n\n" + cols +
            f"\tpartition {T} = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tSELECTCOLUMNS (\n\t\t\t\t\tDATATABLE (\n"
            "\t\t\t\t\t\t\"Block\", STRING, \"Stand\", STRING, \"Tier\", STRING, \"Seats\", INTEGER, \"Match\", INTEGER, \"Matchday\", STRING, \"Competition\", STRING,\n"
            "\t\t\t\t\t\t\"Sold\", INTEGER, \"S\", INTEGER, \"SalesGBP\", DOUBLE, \"Incidents\", INTEGER,\n"
            f"\t\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t\t}}\n\t\t\t\t\t),\n"
            "\t\t\t\t\t\"Block\", [Block], \"Stand\", [Stand], \"Tier\", [Tier], \"Seats\", [Seats], \"Match\", [Match], \"Matchday\", [Matchday],\n"
            "\t\t\t\t\t\"Competition\", [Competition], \"Sold\", [Sold], \"Scanned\", IF ( [S] < 0, BLANK (), [S] ), \"SalesGBP\", [SalesGBP], \"Incidents\", [Incidents]\n\t\t\t\t)\n\n")


# occupancy = scanned / seats, over the block-matches that HAVE a scan (a scanner gap is missing data, never zero)
ALL = "CALCULATETABLE ( BlockMatch, REMOVEFILTERS ( BlockMatch ) )"
CELLS = f"""ADDCOLUMNS ( FILTER ( {ALL}, NOT ISBLANK ( BlockMatch[Scanned] ) ), "@i", DIVIDE ( BlockMatch[Scanned], BlockMatch[Seats] ) )"""
BREAKS = "\n".join(f"VAR _b{i} = ROUND ( PERCENTILEX.INC ( {CELLS}, [@i], {p} ), 3 )" for i, p in enumerate((0.2, 0.4, 0.6, 0.8), 1))
OCC = "DIVIDE ( SUM ( BlockMatch[Scanned] ), SUMX ( FILTER ( BlockMatch, NOT ISBLANK ( BlockMatch[Scanned] ) ), BlockMatch[Seats] ) )"
NOSHOW = "1 - DIVIDE ( SUM ( BlockMatch[Scanned] ), SUMX ( FILTER ( BlockMatch, NOT ISBLANK ( BlockMatch[Scanned] ) ), BlockMatch[Sold] ) )"


def ramp(v):
    return "SWITCH ( TRUE (), ISBLANK ( " + v + " ), \"" + NODATA + "\", " + ", ".join(f"{v} < _b{i + 1}, \"{c}\"" for i, c in enumerate(RAMP[:-1])) + f", \"{RAMP[-1]}\" )"


ROW_DAX = BREAKS + f"""
VAR _k = SELECTEDVALUE ( StadiumBlock[Block] )
VAR _in = CALCULATE ( COUNTROWS ( BlockMatch ), TREATAS ( {{ _k }}, BlockMatch[Block] ) ) > 0
VAR _v = CALCULATE ( {OCC}, TREATAS ( {{ _k }}, BlockMatch[Block] ) )
VAR _ns = CALCULATE ( {NOSHOW}, TREATAS ( {{ _k }}, BlockMatch[Block] ) )
VAR _sold = CALCULATE ( DIVIDE ( SUM ( BlockMatch[Sold] ), SUM ( BlockMatch[Seats] ) ), TREATAS ( {{ _k }}, BlockMatch[Block] ) )
VAR _sph = CALCULATE ( DIVIDE ( SUM ( BlockMatch[SalesGBP] ), SUM ( BlockMatch[Scanned] ) ), TREATAS ( {{ _k }}, BlockMatch[Block] ) )
VAR _s = IF ( NOT _in, "f", IF ( ISBLANK ( _v ), "n", "v" ) )
VAR _flag = _s = "v" && _ns > 0.1
RETURN
    "<i class='ts-d' data-k='" & _k & "' data-n='" & SELECTEDVALUE ( StadiumBlock[Label] ) & " · " & SELECTEDVALUE ( StadiumBlock[Stand] ) & " · " & SELECTEDVALUE ( StadiumBlock[Tier] )
        & "' data-p='" & SELECTEDVALUE ( StadiumBlock[Footprint] )
        & "' data-z='" & FORMAT ( SELECTEDVALUE ( StadiumBlock[Z] ), "0.##", "en-US" )
        & "' data-h='" & FORMAT ( SELECTEDVALUE ( StadiumBlock[H] ), "0.##", "en-US" )
        & "' data-r='" & SELECTEDVALUE ( StadiumBlock[Rake] )
        & "' data-v='" & IF ( _s = "v", FORMAT ( _v, "0.0####", "en-US" ) )
        & "' data-f='" & IF ( _s = "v", FORMAT ( _v, "0.0%", "en-US" ) & " occupied" )
        & "' data-t='" & IF ( _s = "f", "", FORMAT ( SELECTEDVALUE ( StadiumBlock[Seats] ), "#,0", "en-US" ) & " seats · sold " & FORMAT ( _sold, "0%", "en-US" ) & " · no-show " & FORMAT ( _ns, "0.0%", "en-US" ) & " · £" & FORMAT ( _sph, "0.00", "en-US" ) & " a head" )
        & "' data-x='" & IF ( _flag, "1", "0" )
        & "' data-s='" & _s
        & "' data-b='" & FORMAT ( _b1, "0.###", "en-US" ) & "," & FORMAT ( _b2, "0.###", "en-US" ) & "," & FORMAT ( _b3, "0.###", "en-US" ) & "," & FORMAT ( _b4, "0.###", "en-US" ) & "'></i>\""""


# ---------------------------------------------------------------- the shell (Secure, live DAX)
def css():
    W, H = 1920, 1080
    return (
        f".sd{{position:relative;line-height:normal;font-size:16px;width:{W}px;height:{H}px;zoom:min(calc(100vw / {W}px),calc(100vh / {H}px));"
        f"overflow:hidden;box-sizing:border-box;font-family:'Segoe UI',sans-serif;color:{TX};background-color:{BG};"
        f"background-image:radial-gradient(ellipse 52% 46% at 34% 44%,{GLOW},transparent 70%),linear-gradient({GRIDC} 1px,transparent 1px),linear-gradient(90deg,{GRIDC} 1px,transparent 1px);"
        "background-size:auto,32px 32px,32px 32px}"
        ".sd *{box-sizing:border-box}"
        f".pn{{position:absolute;background-color:{PANEL};border:1px solid {LINE};border-radius:10px}}"
        f".pn.hot{{border-top:3px solid {ACCENT}}}"
        ".pt{position:absolute;top:14px;left:20px;right:20px;display:flex;justify-content:space-between;align-items:baseline}"
        f".pt b{{font-size:20px;font-weight:600}}.pt span{{font-size:14px;color:{TX2}}}"
        f".hdr{{position:absolute;left:{HEADER[0]}px;top:{HEADER[1]}px;width:{SLOT_TIER[0] - HEADER[0] - G}px;height:{HEADER[3]}px;display:flex;align-items:center;gap:20px}}"
        f".hdr h1{{margin:0;font-size:28px;font-weight:700}}.hdr p{{margin:3px 0 0;font-size:14px;color:{TX2}}}"
        f".mk{{width:46px;height:54px;flex:none;object-fit:contain;filter:drop-shadow(0 0 14px {BADGE_GLOW})}}"
        f".sl{{position:absolute;font-size:13px;color:{TX2}}}"
        ".kp{position:absolute;padding:14px 18px}"
        f"{KPI_ICON_CSS}.kp .l{{font-size:15px;color:{TX2};display:flex;align-items:center}}.kp .v{{font-size:48px;font-weight:700;line-height:1.08;margin-top:4px;font-variant-numeric:tabular-nums}}"
        f".kp .u{{font-size:15px;color:{TX2};margin-left:6px;font-weight:400}}"
        f".kp .c{{font-size:14px;color:{TX2};margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
        f".up{{color:{UP};font-weight:600}}.dn{{color:{DOWN};font-weight:600}}"
        f".hero{{position:absolute}}.hero .pt{{left:20px;right:auto}}"
        f".lgd{{position:absolute;left:0;right:0;bottom:2px;display:flex;justify-content:center;gap:18px;font-size:13px;color:{TX2};white-space:nowrap}}"
        ".lgd i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}"
        ".bx{position:absolute;left:20px;right:20px;top:52px;bottom:14px}"
        f".mr{{display:flex;align-items:center;gap:10px;height:38px;font-size:15px;border-bottom:1px solid {TRACK}}}.mr .n{{width:110px}}"
        f".mr .b{{flex:1;height:10px;background-color:{TRACK};border-radius:3px;overflow:hidden}}.mr .b u{{display:block;height:100%}}"
        ".mr .v{width:62px;text-align:right;font-weight:600;font-variant-numeric:tabular-nums}.mr .a{width:96px;text-align:right;color:" + TX2 + ";font-size:14px;font-variant-numeric:tabular-nums}"
        f".rr{{display:flex;align-items:center;gap:10px;height:28px;font-size:15px;border-bottom:1px solid {TRACK}}}"
        ".rr .k{width:48px;font-family:Consolas,monospace;font-size:14px;color:" + TX2 + "}.rr .n{width:150px;color:" + TX2 + ";white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
        ".rr i{width:12px;height:12px;border-radius:3px;flex:none}"
        f".rr .b{{flex:1;height:8px;background-color:{TRACK};border-radius:2px;overflow:hidden}}.rr .b u{{display:block;height:100%}}"
        ".rr .v{width:60px;text-align:right;font-weight:600;font-variant-numeric:tabular-nums}"
        f".ex{{display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-bottom:1px solid {TRACK};font-size:15px}}"
        f".ex i{{width:8px;height:8px;border-radius:50%;margin-top:7px;flex:none}}.ex small{{display:block;color:{TX2};font-size:14px;margin-top:2px}}"
        f".hg{{position:absolute;left:20px;right:20px;top:54px;bottom:38px;display:grid;grid-template-columns:118px repeat({NM},1fr);grid-template-rows:repeat({len(GROUPS)},1fr);gap:2px}}"
        f".hg i{{display:block;border-radius:2px}}.hg b{{font-weight:400;font-size:13px;color:{TX2};align-self:center;white-space:nowrap}}"
        f".hm{{position:absolute;left:140px;right:20px;bottom:12px;display:grid;grid-template-columns:repeat({NM},1fr);gap:2px;font-size:13px;color:{TX2};text-align:center}}"
        f".ck{{display:flex;gap:14px;font-size:13px;color:{TX2}}}.ck i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px}}"
        "@keyframes gx{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".mr .b u,.rr .b u{transform-origin:left;animation:gx .9s cubic-bezier(.16,1,.3,1) .2s both}"
        "@keyframes gy{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
        ".br rect.bar{transform-box:fill-box;transform-origin:bottom;animation:gy .8s cubic-bezier(.16,1,.3,1) .1s both}"
        "@keyframes pz{0%,100%{box-shadow:0 0 0 0 rgba(217,169,67,0)}50%{box-shadow:0 0 0 6px rgba(217,169,67,.35)}}"
        ".ex.on i{animation:pz 1.2s ease-in-out .8s 2}"
    )


LOGO = None    # data URI of a logo file the user supplies (--logo); none is bundled


def badge():
    """the user's logo when given; otherwise a neutral placeholder shield (red, white rim, gold line, ES monogram) -
    deliberately NOT the club crest, which is the club's trademark"""
    if LOGO:
        return f"<img class='mk' src='{LOGO}' alt='logo'>"
    return ("<svg class='mk' viewBox='0 0 46 54'><path d='M3 3h40v24c0 13-9 20-20 24C12 47 3 40 3 27Z' fill='#ffffff'/>"
            f"<path d='M7 7h32v20c0 10-7 16-16 19C14 43 7 37 7 27Z' fill='{RED}' stroke='{GOLD}' stroke-width='1.5'/>"
            f"<text x='23' y='32' fill='#ffffff' font-size='15' font-weight='700' text-anchor='middle' font-family='Segoe UI'>{MONO}</text></svg>")


def pos(r):
    return f"left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px"


GROUPS = [(s, t) for s in ("North Bank", "East Stand", "Clock End", "West Stand") for t in ("Upper", "Club", "Lower")]
SHORT = {"North Bank": "North Bank", "East Stand": "East", "Clock End": "Clock End", "West Stand": "West"}


def shell_dax():
    kw = (1872 - (KPI_N - 1) * G) / KPI_N
    kx = lambda i: round(M + i * (kw + G))
    q = lambda s: s.replace('"', '""')
    bw, bh = TREND[2] - 40, TREND[3] - 152
    kpi = lambda i, label, value, unit, comp: (
        f"""& "<div class='pn kp' style='left:{kx(i)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'>{kpi_chip(KPI_ICON[label], ACCENT, ICON_SOFT, PANEL)}{label}</div>"""
        f"""<div class='v'>" & {value} & "<span class='u'>{unit}</span></div><div class='c'>" & {comp} & "</div></div>\"\n""")
    delta = lambda cur, base, good_up: (
        f"""IF ( ISBLANK ( {cur} ) || ISBLANK ( {base} ), "–", "<span class='" & IF ( ABS ( {cur} - {base} ) < 0.0005, "", IF ( ( {cur} > {base} ) = {str(good_up).upper()}, "dn", "up" ) ) & "'>" """
        f"""& FORMAT ( ( {cur} - {base} ) * 100, "+0.0;-0.0;0.0", "en-US" ) & " pts</span>" )""")
    heat_rows = []
    for st, ti in GROUPS:
        heat_rows.append(
            f""""<b>{SHORT[st]} · {ti}</b>" & CONCATENATEX ( GENERATESERIES ( 1, {NM}, 1 ),
                VAR _c = FILTER ( _all, BlockMatch[Stand] = "{st}" && BlockMatch[Tier] = "{ti}" && BlockMatch[Match] = [Value] )
                VAR _o = DIVIDE ( SUMX ( _c, BlockMatch[Scanned] ), SUMX ( FILTER ( _c, NOT ISBLANK ( BlockMatch[Scanned] ) ), BlockMatch[Seats] ) )
                RETURN "<i style='background-color:" & {ramp("_o")} & IF ( [Value] IN _selM && "{ti}" IN _selT && "{st}" IN _selS, "", ";opacity:.2" ) & "'></i>",
                "", [Value], ASC )""")
    heat = "\n        & ".join(heat_rows)
    return BREAKS + f"""
VAR _all = {ALL}
VAR _selM = VALUES ( BlockMatch[Match] )
VAR _selT = VALUES ( BlockMatch[Tier] )
VAR _selS = VALUES ( BlockMatch[Stand] )
VAR _nm = COUNTROWS ( _selM )
VAR _scan = SUM ( BlockMatch[Scanned] )
VAR _occ = {OCC}
VAR _ns = {NOSHOW}
VAR _sph = DIVIDE ( SUM ( BlockMatch[SalesGBP] ), _scan )
VAR _occA = CALCULATE ( {OCC}, REMOVEFILTERS ( BlockMatch ) )
VAR _nsA = CALCULATE ( {NOSHOW}, REMOVEFILTERS ( BlockMatch ) )
VAR _sphA = CALCULATE ( DIVIDE ( SUM ( BlockMatch[SalesGBP] ), SUM ( BlockMatch[Scanned] ) ), REMOVEFILTERS ( BlockMatch ) )
VAR _seatsView = SUMX ( VALUES ( BlockMatch[Block] ), CALCULATE ( MAX ( BlockMatch[Seats] ) ) )
VAR _avgAtt = DIVIDE ( _scan, _nm )
VAR _rowsN = COUNTROWS ( BlockMatch )
VAR _gapsT = FILTER ( BlockMatch, ISBLANK ( BlockMatch[Scanned] ) )
VAR _cov = DIVIDE ( _rowsN - COUNTROWS ( _gapsT ), _rowsN )
VAR _inc = SUM ( BlockMatch[Incidents] )
VAR _mix = CONCATENATEX ( ADDCOLUMNS ( SUMMARIZE ( BlockMatch, BlockMatch[Competition] ), "@n", CALCULATE ( DISTINCTCOUNT ( BlockMatch[Match] ) ) ), [@n] & " " & BlockMatch[Competition], " · ", [@n], DESC, BlockMatch[Competition], ASC )
VAR _compTxt = IF ( ISFILTERED ( BlockMatch[Competition] ), CONCATENATEX ( VALUES ( BlockMatch[Competition] ), BlockMatch[Competition], ", ", BlockMatch[Competition], ASC ), "All competitions" )
VAR _tierTxt = IF ( ISFILTERED ( BlockMatch[Tier] ), CONCATENATEX ( VALUES ( BlockMatch[Tier] ), BlockMatch[Tier], ", ", BlockMatch[Tier], ASC ) & " tier", "All tiers" )
VAR _mt =
    ADDCOLUMNS (
        GENERATESERIES ( 1, {NM}, 1 ),
        "@a", SUMX ( FILTER ( _all, BlockMatch[Match] = [Value] ), BlockMatch[Scanned] ),
        "@c", MAXX ( FILTER ( _all, BlockMatch[Match] = [Value] ), BlockMatch[Competition] ),
        "@on", [Value] IN _selM
    )
VAR _bars =
    CONCATENATEX (
        _mt,
        VAR _x = ( [Value] - 1 ) * {bw} / {NM} + 3
        VAR _h = DIVIDE ( [@a], {TOTAL_SEATS} ) * {bh}
        RETURN "<rect class='bar' x='" & FORMAT ( _x, "0.0", "en-US" ) & "' y='" & FORMAT ( {bh} - _h, "0.0", "en-US" ) & "' width='" & FORMAT ( {bw} / {NM} - 6, "0.0", "en-US" )
            & "' height='" & FORMAT ( _h, "0.0", "en-US" ) & "' rx='2' fill='" & SWITCH ( [@c], {", ".join(f'"{k}", "{v}"' for k, v in COMP_COL.items())}, "{TX2}" ) & "'" & IF ( [@on], "", " opacity='.25'" ) & "/>"
            & IF ( MOD ( [Value], 4 ) = 1, "<text x='" & FORMAT ( _x + ( {bw} / {NM} - 6 ) / 2, "0.0", "en-US" ) & "' y='{bh + 20}' fill='{TX2}' font-size='13' text-anchor='middle'>" & {BAR_LABEL} & "</text>", "" ),
        "", [Value], ASC
    )
VAR _blocks =
    ADDCOLUMNS (
        VALUES ( BlockMatch[Block] ),
        "@o", CALCULATE ( {OCC} ),
        "@ns", CALCULATE ( {NOSHOW} ),
        "@st", CALCULATE ( MAX ( BlockMatch[Stand] ) ),
        "@ti", CALCULATE ( MAX ( BlockMatch[Tier] ) ),
        "@gap", CALCULATE ( CONCATENATEX ( FILTER ( BlockMatch, ISBLANK ( BlockMatch[Scanned] ) ), BlockMatch[Matchday], ", ", BlockMatch[Match], ASC ) )
    )
VAR _flagT = FILTER ( _blocks, [@ns] > 0.1 )
VAR _gapB = FILTER ( _blocks, NOT ISBLANK ( [@gap] ) )
VAR _stands =
    ADDCOLUMNS ( VALUES ( BlockMatch[Stand] ), "@o", CALCULATE ( {OCC} ), "@a", DIVIDE ( CALCULATE ( SUM ( BlockMatch[Scanned] ) ), _nm ) )
VAR _standRows =
    CONCATENATEX (
        _stands,
        "<div class='mr'><span class='n'>" & BlockMatch[Stand] & "</span><span class='b'><u style='width:" & FORMAT ( [@o] * 100, "0.0", "en-US" ) & "%;background-color:" & {ramp("[@o]")} & "'></u></span>"
            & "<span class='v'>" & FORMAT ( [@o], "0.0%", "en-US" ) & "</span><span class='a'>" & FORMAT ( [@a], "#,0", "en-US" ) & " / match</span></div>",
        "", [@o], DESC, BlockMatch[Stand], ASC
    )
VAR _rank =
    CONCATENATEX (
        TOPN ( {RANK_N}, FILTER ( _blocks, NOT ISBLANK ( [@o] ) ), [@o], ASC, BlockMatch[Block], ASC ),
        "<div class='rr'><span class='k'>" & BlockMatch[Block] & "</span><i style='background-color:" & {ramp("[@o]")} & "'></i><span class='n'>" & [@st] & " · " & [@ti] & "</span>"
            & "<span class='b'><u style='width:" & FORMAT ( [@o] * 100, "0.0", "en-US" ) & "%;background-color:" & {ramp("[@o]")} & "'></u></span>"
            & "<span class='v'>" & FORMAT ( [@o], "0.0%", "en-US" ) & "</span></div>",
        "", [@o], ASC, BlockMatch[Block], ASC
    )
VAR _excRows =
    CONCATENATEX (
        TOPN ( 3, _flagT, [@ns], DESC, BlockMatch[Block], ASC ),
        "<div class='ex on'><i style='background-color:{GOLD}'></i><div><b>Block " & BlockMatch[Block] & " · " & [@st] & " · " & [@ti] & "</b> no-show " & FORMAT ( [@ns], "0.0%", "en-US" )
            & "<small>tickets sold but not scanned in · flag rule: no-show above 10%</small></div></div>",
        "", [@ns], DESC, BlockMatch[Block], ASC
    )
    & CONCATENATEX (
        _gapB,
        "<div class='ex'><i style='background-color:{NODATA}'></i><div><b>Block " & BlockMatch[Block] & "</b> has no turnstile scan for " & [@gap]
            & "<small>shown grey, not counted as empty · occupancy uses matches with scans</small></div></div>",
        "", BlockMatch[Block], ASC
    )
VAR _nFlag = COUNTROWS ( _flagT ) + 0
VAR _nGap = COUNTROWS ( _gapB ) + 0
RETURN
    "<div class='sd' lang='en' dir='ltr'><style>{q(css())}</style>"
    & "<div class='hdr'>{badge()}<div><h1>{VENUE} · Matchday operations</h1><p>Season {SEASON} · " & _compTxt & " · " & _tierTxt & " · 76 seating blocks in 3D · invented demo data, shape after the real stadium</p></div></div>"
    & "<span class='sl' style='left:{SLOT_TIER[0]}px;top:{M - 2}px'>Tier</span><span class='sl' style='left:{SLOT_COMP[0]}px;top:{M - 2}px'>Competition</span>"
    {kpi(0, "Average attendance", 'IF ( ISBLANK ( _avgAtt ), "–", FORMAT ( _avgAtt, "#,0", "en-US" ) )', "per match", '"of " & FORMAT ( _seatsView, "#,0", "en-US" ) & " seats in view"')}
    {kpi(1, "Occupancy", 'IF ( ISBLANK ( _occ ), "–", FORMAT ( _occ, "0.0%", "en-US" ) )', "", delta("_occ", "_occA", True) + ' & " vs season"')}
    {kpi(2, "No-show rate", 'IF ( ISBLANK ( _ns ), "–", FORMAT ( _ns, "0.0%", "en-US" ) )', "", delta("_ns", "_nsA", False) + ' & " vs season · sold, not scanned"')}
    {kpi(3, "Spend per head", 'IF ( ISBLANK ( _sph ), "–", "£" & FORMAT ( _sph, "0.00", "en-US" ) )', "", 'IF ( ISBLANK ( _sph ), "–", "Season £" & FORMAT ( _sphA, "0.00", "en-US" ) & " · food, drink, retail" )')}
    {kpi(4, "Matchdays in view", "_nm + 0", f"of {NM}", 'IF ( _nm = 0, "–", _mix )')}
    {kpi(5, "Scan coverage", 'IF ( _rowsN = 0, "–", FORMAT ( _cov, "0.0%", "en-US" ) )', "", '_nGap & " blocks with scanner gaps · grey in 3D"')}
    & "<div class='hero' style='{pos(HERO)}'><div class='pt'><b>The stadium · seating blocks</b></div>"
    & "<div class='lgd'><span>Occupancy view</span>"
    & "<span><i style='background-color:{RAMP[0]}'></i>&lt; " & FORMAT ( _b1, "0.0%", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[1]}'></i>" & FORMAT ( _b1, "0.0%", "en-US" ) & "–" & FORMAT ( _b2, "0.0%", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[2]}'></i>" & FORMAT ( _b2, "0.0%", "en-US" ) & "–" & FORMAT ( _b3, "0.0%", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[3]}'></i>" & FORMAT ( _b3, "0.0%", "en-US" ) & "–" & FORMAT ( _b4, "0.0%", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[4]}'></i>≥ " & FORMAT ( _b4, "0.0%", "en-US" ) & "</span>"
    & "<span><i style='background-color:{NODATA}'></i>no scan data</span><span><i style='background-color:transparent;border:1px solid {GOLD}'></i>no-show &gt; 10%</span></div></div>"
    & "<div class='pn hot' style='{pos(TREND)}'><div class='pt'><b>Attendance by matchday</b></div><div class='ck' style='position:absolute;left:20px;top:48px'>{"".join(f"<span><i style='background-color:{c}'></i>{k}</span>" for k, c in COMP_COL.items())}</div>"
    & "<svg class='br' style='position:absolute;left:20px;top:76px;overflow:visible' width='{bw}' height='{bh + 46}' viewBox='0 0 {bw} {bh + 46}'>"
    & "<text x='{bw}' y='12' fill='{TX2}' font-size='13' text-anchor='end'>dashed line = capacity {TOTAL_SEATS:,}</text><g transform='translate(0,18)'><line x1='0' x2='{bw}' y1='0.5' y2='0.5' stroke='{TX3}' stroke-dasharray='4 4'/>"
    & _bars & "</g></svg></div>"
    & "<div class='pn hot' style='{pos(HEAT)}'><div class='pt'><b>Occupancy · stand, tier, matchday</b><span>scale as in 3D</span></div>"
    & "<div class='hg'>"
        & {heat}
    & "</div><div class='hm'>{"".join(f"<span>{TICK(m)}</span>" for m in range(1, NM + 1))}</div></div>"
    & "<div class='pn hot' style='{pos(MIX)}'><div class='pt'><b>Occupancy by stand</b><span>attendance per match</span></div><div class='bx'>" & IF ( _nm = 0, "<div class='mr'>No matches in view</div>", _standRows ) & "</div></div>"
    & "<div class='pn' style='{pos(RANK)}'><div class='pt'><b>Emptiest blocks</b><span>occupancy in view</span></div><div class='bx'>" & IF ( _nm = 0, "<div class='rr'>No blocks in view</div>", _rank ) & "</div></div>"
    & "<div class='pn' style='{pos(EXC)}'><div class='pt'><b>Exceptions</b><span>" & _nFlag & " flagged · " & _nGap & " scan gaps</span></div><div class='bx'>"
    & IF ( _nFlag + _nGap = 0, "<div class='ex'><div>No exceptions in view<small>rule: no-show above 10% on a block</small></div></div>", _excRows ) & "</div></div>"
    & "</div>\""""


# ---------------------------------------------------------------- body template of the 3D visual (Regular edition)
def body_template():
    three = open(os.path.join(HERE, "dist", "three-lite.js"), encoding="utf-8").read()
    rt = open(os.path.join(HERE, "dist", "runtime.js"), encoding="utf-8").read()
    lines, solids = static_layers()
    c = ("html,body{margin:0;height:100%;background:transparent;overflow:hidden}"
         "#ts-stage{position:relative;width:100vw;height:100vh;overflow:hidden;font-family:'Segoe UI',system-ui,sans-serif}"
         ".ts-d,.htmlViewerEntry{display:none!important}.ts-legend{display:none}"
         ".ts-tip{position:absolute;pointer-events:none;opacity:0;transition:opacity .12s;padding:10px 12px;border-radius:10px;"
         f"border:1px solid {LINE};box-shadow:0 10px 30px rgba(0,0,0,.45);font-size:15px;display:flex;flex-direction:column;gap:3px;min-width:220px}}"
         ".ts-tip b{font-size:16px}"
         ".ts-modes{position:absolute;top:66px;left:44px;display:flex;padding:3px;gap:3px;border-radius:8px;background:" + MODEBG + ";border:1px solid " + LINE + "}"
         ".ts-mode{font:600 14px 'Segoe UI',sans-serif;color:" + TX2 + ";background:transparent;border:0;border-radius:6px;padding:7px 14px;cursor:pointer}"
         f".ts-mode[aria-pressed=true]{{background:{ACCENT};color:{ON_ACCENT}}}")
    return ("<style>" + c + pin_css(PANEL, LINE, TX, TX2, TX3) + PLATE_CSS + "</style><div id='ts-stage' dir='ltr'></div>"
            "<script type='application/json' id='ts-cfg'>" + json.dumps({**CFG, "lines": lines, "solids": solids}, ensure_ascii=False, separators=(",", ":")) + "</script>"
            "<script>if(!window.TS3){" + three + "\n}</script><script>" + rt + "</script>{{content}}")


# ---------------------------------------------------------------- write
def main(root):
    name = [f for f in os.listdir(root) if f.endswith(".pbip")][0][:-5]
    sm = os.path.join(root, name + ".SemanticModel", "definition")
    rp = os.path.join(root, name + ".Report", "definition")
    open(os.path.join(sm, "tables", sub("StadiumBlock") + ".tmdl"), "w", encoding="utf-8").write(sub(block_tmdl()))
    open(os.path.join(sm, "tables", sub("BlockMatch") + ".tmdl"), "w", encoding="utf-8").write(sub(match_tmdl()))
    mp = os.path.join(sm, "model.tmdl")
    model = open(mp, encoding="utf-8").read()
    for t in (sub("StadiumBlock"), sub("BlockMatch")):
        if f"ref table {t}\n" not in model:
            model = model.replace("ref cultureInfo", f"ref table {t}\n\nref cultureInfo", 1)
    open(mp, "w", encoding="utf-8").write(model)
    rj = os.path.join(rp, "report.json")
    report = json.load(open(rj, encoding="utf-8"))
    pcv = report.setdefault("publicCustomVisuals", [])
    for v in (REGULAR, SECURE):
        if v not in pcv:
            pcv.append(v)
    json.dump(report, open(rj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    pj = os.path.join(rp, "pages", "pages.json")
    pages = json.load(open(pj, encoding="utf-8"))
    if PAGE_ID not in pages["pageOrder"]:
        pages["pageOrder"].insert(0, PAGE_ID)
    pages["activePageName"] = PAGE_ID
    json.dump(pages, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    pdir = os.path.join(rp, "pages", PAGE_ID)
    os.makedirs(pdir, exist_ok=True)
    bg = {"solid": {"color": lit(f"'{BG}'")}}
    json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
               "name": PAGE_ID, "displayName": PAGE_NAME, "displayOption": "FitToPage", "height": 1080, "width": 1920,
               "objects": {"background": [{"properties": {"color": bg, "transparency": lit("0D")}}],
                           "outspace": [{"properties": {"color": bg, "transparency": lit("0D")}}]}},
              open(os.path.join(pdir, "page.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    def visual(vid, r, z, t, body):
        d = os.path.join(pdir, "visuals", vid)
        os.makedirs(d, exist_ok=True)
        json.dump({"$schema": VC_SCHEMA, "name": vid, "position": {"x": r[0], "y": r[1], "z": z, "width": r[2], "height": r[3], "tabOrder": t},
                   "visual": body}, open(os.path.join(d, "visual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    visual(VPFX + "Shell", (0, 0, 1920, 1080), 0, 0, {
        "visualType": SECURE, "query": {"queryState": {"content": {"projections": [measure_field(sub("StadiumBlock"), sub("Stadium Shell"))]}}},
        "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    tpl = body_template()
    visual(VPFX + "Scene", SCENE, 1000, 3, {
        "visualType": REGULAR,
        "query": {"queryState": {"content": {"projections": [measure_field(sub("StadiumBlock"), sub("Block Row"))]},
                                 "sampling": {"projections": [column_field(sub("StadiumBlock"), sub("Block"))]}}},
        "objects": {"templates": [{"properties": {"bodyTemplate": lit("'" + tpl.replace("'", "''") + "'"), "rowTemplate": lit("'{{row}}'")}}],
                    "contentFormatting": [{"properties": {"renderMode": lit("'reconcile'")}}]},
        "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    for vid, slot, col, t in ((VPFX + "Comp", SLOT_COMP, "Competition", 2), (VPFX + "Tier", SLOT_TIER, "Tier", 1)):
        visual(vid, slot, 2000 + t, t, {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [{**column_field(sub("BlockMatch"), sub(col)), "active": True}]}}},
            "objects": {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
                        "items": [{"properties": {"fontColor": {"solid": {"color": lit(f"'{TX}'")}},
                                                  "background": {"solid": {"color": lit(f"'{PANEL}'")}}}}]},
            "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    print(f"wrote {name}: StadiumBlock ({len(BLOCKS)} blocks, {sum(b[8] for b in BLOCKS):,} seats), BlockMatch ({len(ROWS)} rows); "
          f"page {PAGE_ID}; body template {len(tpl) / 1024:.0f} KB")


def query(out_dir):
    expr = "\n".join("\t" + l for l in sub(shell_dax()).strip("\n").split("\n"))
    variants = {k: (sub(v) if v else v) for k, v in (QV or {"all": None, "comp": 'BlockMatch[Competition] = "Europe"', "tier": 'BlockMatch[Tier] = "Club"',
                                                         "empty": 'BlockMatch[Block] = "none"'}).items()}
    for n, f in variants.items():
        ev = 'ROW ( "html", [Shell Test] )' if not f else f'CALCULATETABLE ( ROW ( "html", [Shell Test] ), {f} )'
        open(os.path.join(out_dir, f"q_{VPFX}_{n}.dax"), "w", encoding="utf-8").write(f"DEFINE MEASURE {sub('StadiumBlock')}[Shell Test] =\n{expr}\nEVALUATE {ev}\n")
    print("queries:", ", ".join(variants))


if __name__ == "__main__":
    if "--logo" in sys.argv:
        import base64
        i = sys.argv.index("--logo"); lp = sys.argv.pop(i + 1); sys.argv.pop(i)
        mime = {".png": "image/png", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}[os.path.splitext(lp)[1].lower()]
        LOGO = f"data:{mime};base64," + base64.b64encode(open(lp, "rb").read()).decode()
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        query(sys.argv[2])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else ".")
