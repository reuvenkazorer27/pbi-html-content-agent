# -*- coding: utf-8 -*-
"""English per-floor dashboard of one office tower, written into an existing PBIP as page `tower`.

  python -I gen_tower.py <folder holding X.pbip>          write tables, measures, page (run `npm run build` first)
  python -I gen_tower.py --query <dir>                    DAX test queries of the shell (all / one month / one use / empty)

Design language: Night grid ops (skills/motion-design-dashboards #7) - near-black ground, faint grid, cool-to-hot
intensity ramp, one amber flag colour. Hero device: the tower in 3D, one slab per floor, colour = energy intensity.
Shape: after 30 St Mary Axe, London (approximate). Data: INVENTED - every energy, occupancy and alert number is generated
below (seeded); none of it is the real building's."""
import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
from gen_demo import (kpi_chip, pin_css, plate, PLATE_CSS, KPI_ICON_CSS, REGULAR, VC_SCHEMA, lit, column, measure, chrome, measure_field, column_field, dax_str, tag)

HERE = os.path.dirname(os.path.abspath(__file__))
SECURE = "htmlContent443BE3AD55E043BF878BED274D3A6865"
PAGE_ID = "tower"
BUILDING = "30 St Mary Axe"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
YEAR = 2026

# Night grid ops palette; ramp = monthly energy intensity, cool (low) to hot (high), readable on the dark ground
BG, PANEL, LINE, GRIDC = "#070b12", "#0c131d", "#1c2938", "#0f1824"
TX, TX2, TX3 = "#e8eef6", "#a7b6c8", "#8494a8"
KPI_ICON = {"Energy": "chart", "Energy intensity": "clock", "Occupancy": "people", "Floors in top band": "list", "Open alerts": "alert", "Meter coverage": "check"}
PAGE_NAME, VPFX = "Tower floors", "tw"
REPL = []      # (old, new) swaps on the model and the shell (never the 3D body): lets another tower reuse this file
QV = None      # test filters for --query (None = this tower's)


def sub(t):
    for a, b in REPL:
        t = t.replace(a, b)
    return t


RAMP = ["#4d6a99", "#6e5cc6", "#b24fb4", "#ec6a5e", "#ffc857"]
NODATA, FLAG, TEAL = "#4b5563", "#f59e0b", "#2dd4bf"
UP, DOWN = "#ff7b72", "#5eead4"          # more energy = worse (warm), less = better (teal)

# ---------------------------------------------------------------- synthetic tower
# Shape after 30 St Mary Axe, London (public figures: 180 m, 40 floors above ground, about 49 m across at street
# level, widest about 56.5 m near level 17, tapering to a glass dome). Every floor is a circle with six triangular
# light wells; each floor is turned 5 degrees against the one below, which draws the dark spirals up the facade.
# Proportions are approximate, built from photos and published dimensions, not from drawings.
N_FLOORS, TOP = 40, 180.0
R_BASE, R_MAX, Z_MAX = 24.5, 28.25, 72.0


def radius(z):
    if z <= Z_MAX:
        return R_BASE + (R_MAX - R_BASE) * math.sin(math.pi / 2 * z / Z_MAX)
    t = (z - Z_MAX) / (TOP - Z_MAX)
    return R_MAX * max(0.0, math.cos(min(t, 1) * math.pi / 2)) ** 0.5


def floor_poly(r, rot_deg, wells=True):
    pts = []
    for k in range(120):
        a = math.radians(k * 3)
        rr = r
        if wells and r > 14:
            for w in range(6):                       # V-shaped light well, 7 m deep, 10 degrees each side
                d = abs((math.degrees(a) - rot_deg - w * 60 + 180) % 360 - 180)
                if d < 10:
                    rr = min(rr, r - min(7.0, r * 0.26) * (1 - d / 10))
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return pts


def area(poly):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1]))) / 2


def use_of(f):
    if f == 1: return "Lobby"
    if f == 12: return "Data center"
    if 13 <= f <= 15: return "Trading"
    if 35 <= f <= 37: return "Mechanical"
    if f >= 38: return "Hospitality"
    return "Office"


HEIGHTS = [6.0] + [4.15] * 36 + [4.6, 5.5, 4.5]         # L01..L40; the glass dome above L40 runs to 180 m
DOME_Z = sum(HEIGHTS)
FLOORS = []           # (floor, label, use, footprint, z, h, area)
z = 0.0
for f in range(1, N_FLOORS + 1):
    h = HEIGHTS[f - 1]
    r = radius(z + h / 2)
    fp = floor_poly(r, f * 5, wells=False)            # the facade is flush; the light wells read as dark glass bands
    FLOORS.append((f, f"L{f:02d}", use_of(f), " ".join(f"{x:.1f},{y:.1f}" for x, y in fp), round(z, 2), round(h, 2), round(area(fp))))
    z += h


def diagrid():
    """the steel diagrid: nodes every two floors at 36 angles, members cross diagonally between node rings"""
    zs = [fl[4] for fl in FLOORS[::2]] + [DOME_Z]
    seg = []
    for i in range(len(zs) - 1):
        z0, z1 = zs[i], zs[i + 1]
        r0, r1 = radius(z0) + 0.35, radius(z1) + 0.35
        for k in range(36):
            a0, a1, a2 = math.radians(k * 10 + i * 5), math.radians(k * 10 + i * 5 + 5), math.radians(k * 10 + i * 5 - 5)
            for a in (a1, a2):
                seg += [r0 * math.cos(a0), z0, r0 * math.sin(a0), r1 * math.cos(a), z1, r1 * math.sin(a)]
    return [round(v, 2) for v in seg]


BASE = {"Office": 11.5, "Trading": 19.0, "Data center": 72.0, "Mechanical": 27.0, "Lobby": 17.0, "Hospitality": 24.0}
OCC = {"Office": 0.71, "Trading": 0.86, "Data center": 0.08, "Mechanical": 0.0, "Lobby": 0.35, "Hospitality": 0.52}
VACANT = {21, 22}                          # nearly empty floors: low energy, low occupancy
LEFT_ON = {26}                             # the exception: high energy at low occupancy
METER_GAP = {(27, 9), (27, 10), (9, 1)}    # meter faults: no reading (shown grey, never zero)


def noise(*k):
    """deterministic pseudo-random in [-1, 1]"""
    v = math.sin(sum((i + 1) * 12.9898 * x for i, x in enumerate(k)) + 78.233) * 43758.5453
    return (v - math.floor(v)) * 2 - 1


ROWS = []             # (floor, month, use, energy kWh or None, occupancy, alerts)
for f, _, use, _, _, _, a in FLOORS:
    for m in range(1, 13):
        season = 1 + 0.24 * math.cos(2 * math.pi * (m - 7.5) / 12) + 0.07 * math.cos(2 * math.pi * (m - 1) / 12)
        if use == "Data center":
            season = 1 + 0.05 * math.cos(2 * math.pi * (m - 7.5) / 12)
        base = BASE[use] * (0.35 if f in VACANT else 1) * (1.85 if f in LEFT_ON else 1)
        e = base * season * (1 + 0.06 * noise(f, m)) * a
        occ = OCC[use] * (0.12 if f in VACANT else 1) * (0.48 if f in LEFT_ON else 1) * (1 + 0.05 * noise(m, f, 3))
        if use in ("Office", "Trading") and m in (7, 8):
            occ *= 0.88                     # summer holidays
        alerts = max(0, int(round(1.2 + 1.6 * noise(f, m, 7) + (2 if use == "Mechanical" else 0) + (3 if f in LEFT_ON and m >= 6 else 0))))
        ROWS.append((f, m, use, None if (f, m) in METER_GAP else round(e), round(min(occ, 0.98), 3), alerts))

def tri_quad(out, a, b, c, d):
    out += a + b + c + a + c + d


def spiral_bands():
    """the six dark spirals: on every floor the light-well glazing, turned 5 degrees per floor"""
    t = []
    for f, _, _, _, z0, h, _ in FLOORS:
        r = radius(z0 + h / 2) + 0.12
        for w in range(6):
            c = f * 5 + w * 60
            angs = [math.radians(c + d) for d in (-9, -3, 3, 9)]
            for a0, a1 in zip(angs, angs[1:]):
                p = lambda a, zz: [r * math.cos(a), zz, r * math.sin(a)]
                tri_quad(t, p(a0, z0), p(a1, z0), p(a1, z0 + h), p(a0, z0 + h))
    return [round(v, 2) for v in t]


def dome():
    """the glass dome over the top floor, following the tower's own profile to the apex"""
    t, n, rings = [], 36, 8
    zs = [DOME_Z + (TOP - DOME_Z) * math.sin(i / rings * math.pi / 2) for i in range(rings + 1)]
    for z0, z1 in zip(zs, zs[1:]):
        r0, r1 = radius(z0), radius(z1)
        for k in range(n):
            a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
            p = lambda r, a, zz: [r * math.cos(a), zz, r * math.sin(a)]
            tri_quad(t, p(r0, a0, z0), p(r0, a1, z0), p(r1, a1, z1), p(r1, a0, z1))
    return [round(v, 2) for v in t]


def plaza():
    """the open plaza the tower stands on (a disc, 46 m radius), slightly lighter than the panel"""
    t, n, r = [], 72, 46.0
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        t += [0, 0.03, 0, r * math.cos(a1), 0.03, r * math.sin(a1), r * math.cos(a0), 0.03, r * math.sin(a0)]
    return [round(v, 2) for v in t]


def context():
    """neighbouring blocks as faint generic massing, so the tower stands in a city rather than in a void.
    They are NOT the real neighbours and carry no data."""
    solids, lines = [], []
    for i in range(-4, 5):
        for j in range(-4, 5):
            cx, cy = i * 34 + 7 * noise(i, j, 1), j * 34 + 7 * noise(j, i, 2)
            d = math.hypot(cx, cy)
            if d < 58 or d > 128:
                continue
            w, dd = 18 + 6 * noise(i, j, 3), 18 + 6 * noise(i, j, 4)
            h = max(9.0, (46 - 0.22 * d) * (0.7 + 0.3 * noise(i, j, 5)))
            x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - dd / 2, cy + dd / 2
            P = lambda x, y, z: [x, z, y]
            c = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            for (ax, ay), (bx, by) in zip(c, c[1:] + c[:1]):
                tri_quad(solids, P(ax, ay, 0), P(bx, by, 0), P(bx, by, h), P(ax, ay, h))
                lines += P(ax, ay, h) + P(bx, by, h) + P(ax, ay, 0) + P(ax, ay, h)
            tri_quad(solids, P(x0, y0, h), P(x1, y0, h), P(x1, y1, h), P(x0, y1, h))
    return [round(v, 2) for v in solids], [round(v, 2) for v in lines]


# ---------------------------------------------------------------- layout (1920 x 1080), used for the shell AND the native visuals
M, G = 24, 16
HEADER = (M, M, 1872, 72)
SLOT_MONTH = (1920 - M - 220, M + 16, 220, 40)
SLOT_USE = (SLOT_MONTH[0] - G - 220, M + 16, 220, 40)
KPI_Y, KPI_H, KPI_N = 112, 124, 6
BODY_Y = KPI_Y + KPI_H + G
BODY_H = 1080 - M - BODY_Y
HERO = (M, BODY_Y, 720, BODY_H)
HERO_HEAD = 56
SCENE = (0, HERO[1] - 8, HERO[0] + HERO[2] + 8, 1080 - HERO[1] + 8)   # no frame: the scene runs to the page edge
C2X, C2W = HERO[0] + HERO[2] + G, 560
C3X = C2X + C2W + G
C3W = 1920 - M - C3X
TREND = (C2X, BODY_Y, C2W, 250)
HEAT = (C2X, BODY_Y + 250 + G, C2W, BODY_H - 250 - G)
MIX = (C3X, BODY_Y, C3W, 250)
RANK = (C3X, BODY_Y + 250 + G, C3W, 268)
EXC = (C3X, RANK[1] + RANK[3] + G, C3W, 1080 - M - (RANK[1] + RANK[3] + G))

CFG = {
    "dir": "ltr", "title": "Energy intensity", "unit": "kWh/m² per month", "noData": "No meter data", "filtered": "Outside filter",
    "upTo": "under", "andUp": "and above", "heightLabel": "Height", "heightUnit": "m",
    "ramp": RAMP, "noDataColor": NODATA, "overlay": None, "legend": False, "debug": False,
    "bg": PANEL, "ground": "#000000", "grid": "#1e3142", "transparent": True, "shadowOpacity": 0.45, "fogColor": BG, "fogNear": 2.7, "fogFar": 3.7, "edge": "#9fd3ff", "edgeOpacity": 0.16, "ghostColor": "#9fb3c8",
    "ghostOpacity": 0.07, "ghostEdgeOpacity": 0.22, "toneMap": False, "sun": 1.25, "hemi": 1.05,
    "floorGap": 0.35, "mullion": 0, "overlayColor": "#e6eef2", "overlayOpacity": 0.42,
    "modes": [{"id": "photo", "label": "Photo"}, {"id": "facade", "label": "Facade"}, {"id": "energy", "label": "Energy"}], "mode": "photo",
    # the real tower, photographed (Wikimedia Commons, credit in the corner); pins sit at each floor's height on it
    "plate": plate("gherkin", width=900, quality=74, pos="30% 40%", map={"x": 700, "z0": 0, "y0": 2355, "z1": 180, "y1": 99}),
    "glass": "#8fb0ba", "glassRough": 0.2, "glassMetal": 0.3,
    "facadeTex": {"w": 3.0, "h": 4.15, "frame": "#dfe7ea", "spandrel": "rgba(20,30,40,.6)", "lit": 0.14},   # dusk: a few lit offices "fitScale": 0.86, "elev": 0.34, "targetY": 0.48, "flagEdge": FLAG,
    "tipBg": "rgba(12,19,29,.96)", "tipText": TX,
    "pins": {"n": 3, "order": "desc"}, "pinName": True, "pinSide": "right", "pinUnit": "kWh/m²", "pinDigits": 1,   # the three most intense floors
}

# ---------------------------------------------------------------- model
def floorgeo_tmdl():
    rows = ",\n".join("\t\t\t\t\t\t{" + ", ".join([str(f), dax_str(lab), dax_str(use), dax_str(fp), str(z), str(h), str(a)]) + "}"
                      for f, lab, use, fp, z, h, a in FLOORS)
    m = ""
    eui = """
VAR _f = SELECTEDVALUE ( FloorGeo[Floor] )
VAR _e = CALCULATE ( SUM ( FloorMonth[EnergyKWh] ), TREATAS ( { _f }, FloorMonth[Floor] ) )
VAR _n = CALCULATE ( COUNTROWS ( FILTER ( FloorMonth, NOT ISBLANK ( FloorMonth[EnergyKWh] ) ) ), TREATAS ( { _f }, FloorMonth[Floor] ) )
RETURN DIVIDE ( DIVIDE ( _e, _n ), SELECTEDVALUE ( FloorGeo[AreaM2] ) )"""
    m += measure("FloorGeo", "Floor EUI", eui, "#,0.0", "Scene")
    m += measure("FloorGeo", "Tower Row", ROW_DAX, None, "HTML")
    m += measure("FloorGeo", "Tower Shell", shell_dax(), None, "HTML")
    cols = (column("FloorGeo", "Floor", "int64", "0") + column("FloorGeo", "Label", "string") + column("FloorGeo", "Use", "string") +
            column("FloorGeo", "Footprint", "string") + column("FloorGeo", "Z", "double", "0.0") + column("FloorGeo", "H", "double", "0.0") +
            column("FloorGeo", "AreaM2", "double", "#,0"))
    return (f"table FloorGeo\n\tlineageTag: {tag('FloorGeo')}\n\n" + m + cols +
            "\tpartition FloorGeo = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tDATATABLE (\n"
            "\t\t\t\t\t\"Floor\", INTEGER, \"Label\", STRING, \"Use\", STRING, \"Footprint\", STRING, \"Z\", DOUBLE, \"H\", DOUBLE, \"AreaM2\", DOUBLE,\n"
            f"\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t}}\n\t\t\t\t)\n\n")


def floormonth_tmdl():
    # DATATABLE takes constants only: -1 = no meter reading, turned into BLANK (never zero)
    rows = ",\n".join("\t\t\t\t\t\t\t{" + ", ".join([str(f), str(mo), dax_str(MONTHS[mo - 1]), dax_str(use), "-1" if e is None else str(e), str(o), str(al)]) + "}"
                      for f, mo, use, e, o, al in ROWS)
    cols = (column("FloorMonth", "Floor", "int64", "0") + column("FloorMonth", "Month", "int64", "0") +
            column("FloorMonth", "MonthLabel", "string").replace("\t\tsummarizeBy: none\n", "\t\tsummarizeBy: none\n\t\tsortByColumn: Month\n") +
            column("FloorMonth", "Use", "string") + column("FloorMonth", "EnergyKWh", "double", "#,0") +
            column("FloorMonth", "Occupancy", "double", "0%") + column("FloorMonth", "Alerts", "int64", "0"))
    return (f"table FloorMonth\n\tlineageTag: {tag('FloorMonth')}\n\n" + cols +
            "\tpartition FloorMonth = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tSELECTCOLUMNS (\n\t\t\t\t\tDATATABLE (\n"
            "\t\t\t\t\t\t\"Floor\", INTEGER, \"Month\", INTEGER, \"MonthLabel\", STRING, \"Use\", STRING, \"E\", DOUBLE, \"Occupancy\", DOUBLE, \"Alerts\", INTEGER,\n"
            f"\t\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t\t}}\n\t\t\t\t\t),\n"
            "\t\t\t\t\t\"Floor\", [Floor], \"Month\", [Month], \"MonthLabel\", [MonthLabel], \"Use\", [Use],\n"
            "\t\t\t\t\t\"EnergyKWh\", IF ( [E] < 0, BLANK (), [E] ), \"Occupancy\", [Occupancy], \"Alerts\", [Alerts]\n\t\t\t\t)\n\n")


# fixed breaks: quintiles of every floor-month intensity in the year, ignoring all filters (colours never shift)
CELLS = """ADDCOLUMNS ( CALCULATETABLE ( FloorMonth, REMOVEFILTERS ( FloorMonth ) ), "@i", DIVIDE ( FloorMonth[EnergyKWh], LOOKUPVALUE ( FloorGeo[AreaM2], FloorGeo[Floor], FloorMonth[Floor] ) ) )"""
BREAKS = "\n".join(f"VAR _b{i} = ROUND ( PERCENTILEX.INC ( FILTER ( {CELLS}, NOT ISBLANK ( [@i] ) ), [@i], {p} ), 1 )" for i, p in enumerate((0.2, 0.4, 0.6, 0.8), 1))


def ramp(v):
    return "SWITCH ( TRUE (), ISBLANK ( " + v + " ), \"" + NODATA + "\", " + ", ".join(f"{v} < _b{i + 1}, \"{c}\"" for i, c in enumerate(RAMP[:-1])) + f", \"{RAMP[-1]}\" )"


ROW_DAX = BREAKS + """
VAR _f = SELECTEDVALUE ( FloorGeo[Floor] )
VAR _in = CALCULATE ( COUNTROWS ( FloorMonth ), TREATAS ( { _f }, FloorMonth[Floor] ) ) > 0
VAR _v = [Floor EUI]
VAR _occ = CALCULATE ( AVERAGE ( FloorMonth[Occupancy] ), TREATAS ( { _f }, FloorMonth[Floor] ) )
VAR _al = CALCULATE ( SUM ( FloorMonth[Alerts] ), TREATAS ( { _f }, FloorMonth[Floor] ) )
VAR _use = SELECTEDVALUE ( FloorGeo[Use] )
VAR _s = IF ( NOT _in, "f", IF ( ISBLANK ( _v ), "n", "v" ) )
VAR _flag = _s = "v" && _v >= _b4 && _occ < 0.5 && _use IN { "Office", "Trading" }
RETURN
    "<i class='ts-d' data-k='" & _f & "' data-n='" & SELECTEDVALUE ( FloorGeo[Label] ) & " · " & _use
        & "' data-p='" & SELECTEDVALUE ( FloorGeo[Footprint] )
        & "' data-z='" & FORMAT ( SELECTEDVALUE ( FloorGeo[Z] ), "0.##", "en-US" )
        & "' data-h='" & FORMAT ( SELECTEDVALUE ( FloorGeo[H] ), "0.##", "en-US" )
        & "' data-v='" & IF ( _s = "v", FORMAT ( _v, "0.0###", "en-US" ) )
        & "' data-f='" & IF ( _s = "v", FORMAT ( _v, "#,0.0", "en-US" ) & " kWh/m² per month" )
        & "' data-t='" & IF ( _s = "f", "", "Occupancy " & FORMAT ( _occ, "0%", "en-US" ) & " · " & _al & " alerts" )
        & "' data-x='" & IF ( _flag, "1", "0" )
        & "' data-s='" & _s
        & "' data-b='" & FORMAT ( _b1, "0.0", "en-US" ) & "," & FORMAT ( _b2, "0.0", "en-US" ) & "," & FORMAT ( _b3, "0.0", "en-US" ) & "," & FORMAT ( _b4, "0.0", "en-US" ) & "'></i>\""""


# ---------------------------------------------------------------- the shell (Secure, live DAX)
def css():
    W, H = 1920, 1080
    return (
        f".tw{{position:relative;line-height:normal;font-size:16px;width:{W}px;height:{H}px;zoom:min(calc(100vw / {W}px),calc(100vh / {H}px));"
        f"overflow:hidden;box-sizing:border-box;font-family:'Segoe UI',sans-serif;color:{TX};background-color:{BG};"
        f"background-image:linear-gradient({GRIDC} 1px,transparent 1px),linear-gradient(90deg,{GRIDC} 1px,transparent 1px);background-size:32px 32px}}"
        ".tw *{box-sizing:border-box}"
        f".pn{{position:absolute;background-color:{PANEL};border:1px solid {LINE};border-radius:10px}}"
        ".hero{border:0;background:radial-gradient(ellipse 58% 46% at 50% 60%,rgba(45,212,191,.12),rgba(110,92,198,.05) 55%,transparent 78%)}"
        ".hero::before,.hero::after{display:none}"
        ".pt{position:absolute;top:14px;left:20px;right:20px;display:flex;justify-content:space-between;align-items:baseline}"
        f".pt b{{font-size:20px;font-weight:600}}.pt span{{font-size:14px;color:{TX2}}}"
        f".hdr{{position:absolute;left:{HEADER[0]}px;top:{HEADER[1]}px;width:{SLOT_USE[0] - HEADER[0] - G}px;height:{HEADER[3]}px;display:flex;align-items:center;gap:22px}}"
        f".hdr h1{{margin:0;font-size:28px;font-weight:700}}.hdr p{{margin:3px 0 0;font-size:14px;color:{TX2}}}"
        f".mk{{width:44px;height:44px;border-radius:10px;flex:none;background:linear-gradient(160deg,{TEAL},#6e5cc6);box-shadow:0 0 24px rgba(45,212,191,.35)}}"
        f".sl{{position:absolute;font-size:13px;color:{TX2}}}"
        ".kp{position:absolute;padding:14px 18px}"
        f"{KPI_ICON_CSS}.kp .l{{font-size:15px;color:{TX2};display:flex;align-items:center}}.kp .v{{font-size:48px;font-weight:700;line-height:1.08;margin-top:4px;font-variant-numeric:tabular-nums}}"
        f".kp .u{{font-size:15px;color:{TX2};margin-left:6px;font-weight:400}}"
        f".kp .c{{font-size:14px;color:{TX2};margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
        f".up{{color:{UP};font-weight:600}}.dn{{color:{DOWN};font-weight:600}}.fl{{color:{FLAG};font-weight:600}}"
        ".scn{position:absolute;background-color:transparent}"
        ".lgd{position:absolute;left:20px;right:20px;bottom:14px;display:flex;gap:12px;white-space:nowrap;align-items:center;font-size:13px;color:" + TX2 + "}"
        ".lgd i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}"
        ".bx{position:absolute;left:20px;right:20px;top:52px;bottom:16px}"
        f".mr{{display:flex;align-items:center;gap:10px;height:30px;font-size:15px}}.mr .n{{width:96px}}"
        f".mr .b{{flex:1;height:10px;background-color:#172331;border-radius:3px;overflow:hidden}}.mr .b u{{display:block;height:100%;background-color:{TEAL}}}"
        ".mr .v{width:118px;text-align:right;font-variant-numeric:tabular-nums}.mr .v small{color:" + TX2 + ";font-size:13px;margin-left:6px}"
        f".rr{{display:flex;align-items:center;gap:10px;height:26px;font-size:15px;border-bottom:1px solid #152130}}"
        ".rr .k{width:42px;font-family:Consolas,monospace;font-size:14px;color:" + TX2 + "}.rr .n{width:104px;color:" + TX2 + "}"
        ".rr i{width:12px;height:12px;border-radius:3px;flex:none}"
        ".rr .b{flex:1;height:8px;background-color:#172331;border-radius:2px;overflow:hidden}.rr .b u{display:block;height:100%}"
        ".rr .v{width:58px;text-align:right;font-weight:600;font-variant-numeric:tabular-nums}"
        ".ex{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid #152130;font-size:15px}"
        f".ex i{{width:8px;height:8px;border-radius:50%;margin-top:7px;flex:none}}.ex small{{display:block;color:{TX2};font-size:14px;margin-top:2px}}"
        f".hg{{position:absolute;left:20px;right:20px;top:56px;bottom:40px;display:grid;grid-template-columns:44px repeat(12,1fr);grid-template-rows:repeat({N_FLOORS},1fr);gap:2px}}"
        ".hg i{display:block;border-radius:2px}.hg b{font-weight:400;font-size:13px;color:" + TX3 + ";font-family:Consolas,monospace;line-height:1;align-self:center}"
        ".hm{position:absolute;left:66px;right:20px;bottom:14px;display:grid;grid-template-columns:repeat(12,1fr);gap:2px;font-size:13px;color:" + TX2 + ";text-align:center}"
        "@keyframes gx{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".mr .b u,.rr .b u{transform-origin:left;animation:gx .9s cubic-bezier(.16,1,.3,1) .2s both}"
        "@keyframes dr{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}"
        ".tl{animation:dr 1.2s cubic-bezier(.45,0,.25,1) .1s both}"
        f"@keyframes pz{{0%,100%{{box-shadow:0 0 0 0 rgba(245,158,11,0)}}50%{{box-shadow:0 0 0 6px rgba(245,158,11,.35)}}}}"
        ".ex.on i{animation:pz 1.2s ease-in-out .8s 2}"
    )


def pos(r):
    return f"left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px"


def shell_dax():
    kw = (1872 - (KPI_N - 1) * G) / KPI_N
    kx = lambda i: round(M + i * (kw + G))
    q = lambda s: s.replace('"', '""')
    # trend chart geometry (SVG inside TREND: inner 520 x 150)
    tw, th = TREND[2] - 40, 150
    kpi = lambda i, label, value, unit, comp: (
        f"""& "<div class='pn kp' style='left:{kx(i)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'>{kpi_chip(KPI_ICON[label], "#ffc857", "rgba(255,200,87,.14)", PANEL)}{label}</div>"""
        f"""<div class='v'>" & {value} & "<span class='u'>{unit}</span></div><div class='c'>" & {comp} & "</div></div>\"\n""")
    delta = lambda cur, base: (f"""IF ( ISBLANK ( {cur} ) || ISBLANK ( {base} ), "–", "<span class='" & IF ( ABS ( DIVIDE ( {cur} - {base}, {base} ) ) < 0.0005, "", IF ( {cur} > {base}, "up", "dn" ) ) & "'>" """
                               f"""& FORMAT ( DIVIDE ( {cur} - {base}, {base} ), "+0.0%;-0.0%;0.0%", "en-US" ) & "</span>" )""")
    return BREAKS + f"""
VAR _nm = COUNTROWS ( VALUES ( FloorMonth[Month] ) )
VAR _selM = VALUES ( FloorMonth[Month] )
VAR _selF = VALUES ( FloorMonth[Floor] )
VAR _year = CALCULATETABLE ( FloorMonth, REMOVEFILTERS ( FloorMonth[Month], FloorMonth[MonthLabel] ) )
VAR _e = SUM ( FloorMonth[EnergyKWh] )
VAR _eY = SUMX ( _year, FloorMonth[EnergyKWh] )
VAR _eM = DIVIDE ( _e, _nm )
VAR _eMY = DIVIDE ( _eY, 12 )
VAR _area = SUMX ( _selF, LOOKUPVALUE ( FloorGeo[AreaM2], FloorGeo[Floor], FloorMonth[Floor] ) )
VAR _int = DIVIDE ( _eM, _area )
VAR _intY = DIVIDE ( _eMY, _area )
VAR _occ = AVERAGEX ( FILTER ( FloorMonth, FloorMonth[Use] <> "Mechanical" ), FloorMonth[Occupancy] )
VAR _occY = AVERAGEX ( FILTER ( _year, FloorMonth[Use] <> "Mechanical" ), FloorMonth[Occupancy] )
VAR _al = SUM ( FloorMonth[Alerts] )
VAR _alY = DIVIDE ( SUMX ( _year, FloorMonth[Alerts] ) , 12 ) * _nm
VAR _rowsN = COUNTROWS ( FloorMonth )
VAR _rowsD = COUNTROWS ( FILTER ( FloorMonth, NOT ISBLANK ( FloorMonth[EnergyKWh] ) ) )
VAR _cov = DIVIDE ( _rowsD, _rowsN )
VAR _floors =
    ADDCOLUMNS (
        _selF,
        "@lab", LOOKUPVALUE ( FloorGeo[Label], FloorGeo[Floor], FloorMonth[Floor] ),
        "@use", LOOKUPVALUE ( FloorGeo[Use], FloorGeo[Floor], FloorMonth[Floor] ),
        "@i", DIVIDE ( DIVIDE ( CALCULATE ( SUM ( FloorMonth[EnergyKWh] ) ), CALCULATE ( COUNTROWS ( FILTER ( FloorMonth, NOT ISBLANK ( FloorMonth[EnergyKWh] ) ) ) ) ), LOOKUPVALUE ( FloorGeo[AreaM2], FloorGeo[Floor], FloorMonth[Floor] ) ),
        "@occ", CALCULATE ( AVERAGE ( FloorMonth[Occupancy] ) ),
        "@gap", CALCULATE ( COUNTROWS ( FILTER ( FloorMonth, ISBLANK ( FloorMonth[EnergyKWh] ) ) ) ),
        "@gapM", CALCULATE ( CONCATENATEX ( FILTER ( FloorMonth, ISBLANK ( FloorMonth[EnergyKWh] ) ), FloorMonth[MonthLabel], ", ", FloorMonth[Month], ASC ) )
    )
VAR _nF = COUNTROWS ( _floors )
VAR _hot = COUNTROWS ( FILTER ( _floors, [@i] >= _b4 ) )
VAR _exc = FILTER ( _floors, [@i] >= _b4 && [@occ] < 0.5 && [@use] IN {{ "Office", "Trading" }} )
VAR _gaps = FILTER ( _floors, [@gap] > 0 )
VAR _imax = MAXX ( FILTER ( {CELLS}, NOT ISBLANK ( [@i] ) ), [@i] )
VAR _period = IF ( _nm = 12 || _nm = 0, "Jan–Dec {YEAR}", IF ( _nm = 1, SELECTEDVALUE ( FloorMonth[MonthLabel] ) & " {YEAR}", _nm & " months of {YEAR}" ) )
VAR _useTxt = IF ( ISFILTERED ( FloorMonth[Use] ), CONCATENATEX ( VALUES ( FloorMonth[Use] ), FloorMonth[Use], ", ", FloorMonth[Use], ASC ), "All uses" )
VAR _trend =
    ADDCOLUMNS (
        GENERATESERIES ( 1, 12, 1 ),
        "@v", SUMX ( FILTER ( _year, FloorMonth[Month] = [Value] ), FloorMonth[EnergyKWh] ) / 1000,
        "@on", [Value] IN _selM
    )
VAR _tmax = MAXX ( _trend, [@v] ) * 1.12
VAR _pts = CONCATENATEX ( _trend, FORMAT ( ( [Value] - 1 ) / 11 * {tw}, "0.0", "en-US" ) & "," & FORMAT ( {th} - DIVIDE ( [@v], _tmax ) * {th}, "0.0", "en-US" ), " ", [Value], ASC )
VAR _dots = CONCATENATEX ( FILTER ( _trend, [@on] ), "<circle cx='" & FORMAT ( ( [Value] - 1 ) / 11 * {tw}, "0.0", "en-US" ) & "' cy='" & FORMAT ( {th} - DIVIDE ( [@v], _tmax ) * {th}, "0.0", "en-US" ) & "' r='4.5' fill='{TEAL}'/>", "", [Value], ASC )
VAR _peak = TOPN ( 1, _trend, [@v], DESC, [Value], ASC )
VAR _peakM = MAXX ( _peak, [Value] )
VAR _mix =
    ADDCOLUMNS ( VALUES ( FloorMonth[Use] ), "@e", CALCULATE ( SUM ( FloorMonth[EnergyKWh] ) ) )
VAR _mixRows =
    CONCATENATEX (
        _mix,
        "<div class='mr'><span class='n'>" & FloorMonth[Use] & "</span><span class='b'><u style='width:" & FORMAT ( DIVIDE ( [@e], MAXX ( _mix, [@e] ), 0 ) * 100, "0.0", "en-US" ) & "%'></u></span>"
            & "<span class='v'>" & FORMAT ( [@e] / 1000, "#,0", "en-US" ) & "<small>" & FORMAT ( DIVIDE ( [@e], _e ), "0%", "en-US" ) & "</small></span></div>",
        "", [@e], DESC, FloorMonth[Use], ASC
    )
VAR _rank =
    CONCATENATEX (
        TOPN ( 8, FILTER ( _floors, NOT ISBLANK ( [@i] ) ), [@i], DESC, FloorMonth[Floor], ASC ),
        "<div class='rr'><span class='k'>" & [@lab] & "</span><i style='background-color:" & {ramp("[@i]")} & "'></i><span class='n'>" & [@use] & "</span>"
            & "<span class='b'><u style='width:" & FORMAT ( DIVIDE ( [@i], _imax, 0 ) * 100, "0.0", "en-US" ) & "%;background-color:" & {ramp("[@i]")} & "'></u></span>"
            & "<span class='v'>" & FORMAT ( [@i], "0.0", "en-US" ) & "</span></div>",
        "", [@i], DESC, FloorMonth[Floor], ASC
    )
VAR _excRows =
    CONCATENATEX (
        _exc,
        "<div class='ex on'><i style='background-color:{FLAG}'></i><div><b>" & [@lab] & " · " & [@use] & "</b> runs in the top band at " & FORMAT ( [@occ], "0%", "en-US" ) & " occupancy"
            & "<small>" & FORMAT ( [@i], "0.0", "en-US" ) & " kWh/m² per month · top band from " & FORMAT ( _b4, "0.0", "en-US" ) & "</small></div></div>",
        "", [@i], DESC
    )
    & CONCATENATEX (
        _gaps,
        "<div class='ex'><i style='background-color:{NODATA}'></i><div><b>" & [@lab] & "</b> has no meter reading for " & [@gapM]
            & "<small>shown grey, not counted as zero · intensity uses the months with data</small></div></div>",
        "", FloorMonth[Floor], ASC
    )
VAR _cells = ADDCOLUMNS ( {CELLS}, "@on", FloorMonth[Month] IN _selM && FloorMonth[Floor] IN _selF )
VAR _heat =
    CONCATENATEX (
        ADDCOLUMNS ( VALUES ( FloorGeo[Floor] ), "@lab", CALCULATE ( SELECTEDVALUE ( FloorGeo[Label] ) ) ),
        "<b>" & IF ( MOD ( FloorGeo[Floor], 5 ) = 0 || FloorGeo[Floor] = 1 || FloorGeo[Floor] = {N_FLOORS}, [@lab], "" ) & "</b>"
            & CONCATENATEX (
                FILTER ( _cells, FloorMonth[Floor] = FloorGeo[Floor] ),
                "<i style='background-color:" & {ramp("[@i]")} & IF ( [@on], "", ";opacity:.22" ) & "'></i>",
                "", FloorMonth[Month], ASC
            ),
        "", FloorGeo[Floor], DESC
    )
RETURN
    "<div class='tw' lang='en' dir='ltr'><style>{q(css())}</style>"
    & "<div class='hdr'><div class='mk'></div><div><h1>{BUILDING} · Floor energy</h1><p>" & _period & " · " & _useTxt & " · London · 40 floors · invented demo data, shape after the real tower</p></div></div>"
    & "<span class='sl' style='left:{SLOT_USE[0]}px;top:{M - 2}px'>Use</span><span class='sl' style='left:{SLOT_MONTH[0]}px;top:{M - 2}px'>Month</span>"
    {kpi(0, "Energy", 'FORMAT ( _e / 1000, "#,0", "en-US" )', "MWh", 'IF ( _nm = 12, "Full year · " & FORMAT ( _e / _area, "0", "en-US" ) & " kWh/m² in view", "Monthly avg " & ' + delta("_eM", "_eMY") + ' & " vs year avg" )')}
    {kpi(1, "Energy intensity", 'IF ( ISBLANK ( _int ), "–", FORMAT ( _int, "0.0", "en-US" ) )', "kWh/m²·mo", 'IF ( _nm = 12, "Monthly mean, full year", ' + delta("_int", "_intY") + ' & " vs year" ) & " · " & FORMAT ( _area, "#,0", "en-US" ) & " m²"')}
    {kpi(2, "Occupancy", 'IF ( ISBLANK ( _occ ), "–", FORMAT ( _occ, "0%", "en-US" ) )', "avg", delta("_occ", "_occY").replace('"up"', '"__u"').replace('"dn"', '"up"').replace('"__u"', '"dn"') + ' & " vs year · excl. mechanical"')}
    {kpi(3, "Floors in top band", "_hot + 0", "of \" & _nF & \"", '"Top fifth of all floor-months · ≥ " & FORMAT ( _b4, "0.0", "en-US" )')}
    {kpi(4, "Open alerts", "_al + 0", "", '"Year pace for this period: " & FORMAT ( _alY, "0", "en-US" )')}
    {kpi(5, "Meter coverage", 'FORMAT ( _cov, "0.0%", "en-US" )', "", 'COUNTROWS ( _gaps ) + 0 & " floors with gaps · grey in 3D"')}
    & "<div class='pn hero' style='{pos(HERO)}'><div class='pt'><b>The tower · facade and floor energy</b><span></span></div>"
    & ""
    & "<div class='lgd' style='top:112px;bottom:auto;right:auto;flex-direction:column;align-items:flex-start;gap:9px'><span>Energy view</span>"
    & "<span><i style='background-color:{RAMP[0]}'></i>&lt; " & FORMAT ( _b1, "0.0", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[1]}'></i>" & FORMAT ( _b1, "0.0", "en-US" ) & "–" & FORMAT ( _b2, "0.0", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[2]}'></i>" & FORMAT ( _b2, "0.0", "en-US" ) & "–" & FORMAT ( _b3, "0.0", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[3]}'></i>" & FORMAT ( _b3, "0.0", "en-US" ) & "–" & FORMAT ( _b4, "0.0", "en-US" ) & "</span>"
    & "<span><i style='background-color:{RAMP[4]}'></i>≥ " & FORMAT ( _b4, "0.0", "en-US" ) & "</span>"
    & "<span><i style='background-color:{NODATA}'></i>no data</span><span><i style='background-color:transparent;border:1px solid {FLAG}'></i>flagged</span></div></div>"
    & "<div class='pn' style='{pos(TREND)}'><div class='pt'><b>Monthly energy, MWh</b><span>peak " & SWITCH ( _peakM, {", ".join(f'{i + 1}, "{m}"' for i, m in enumerate(MONTHS))} ) & " · dots = months in view</span></div>"
    & "<svg class='tl' style='position:absolute;left:20px;top:58px' width='{tw}' height='{th + 30}' viewBox='-6 -6 {tw + 12} {th + 36}'>"
    & "<defs><linearGradient id='ta' x1='0' y1='0' x2='0' y2='1'><stop offset='0' stop-color='{TEAL}' stop-opacity='.35'/><stop offset='1' stop-color='{TEAL}' stop-opacity='0'/></linearGradient></defs>"
    & "<polygon points='0,{th} " & _pts & " {tw},{th}' fill='url(#ta)'/><polyline points='" & _pts & "' fill='none' stroke='{TEAL}' stroke-width='2.5' stroke-linejoin='round'/>" & _dots
    & "{"".join(f"<text x='{i / 11 * tw:.1f}' y='{th + 22}' fill='{TX2}' font-size='13' text-anchor='middle'>{m}</text>" for i, m in enumerate(MONTHS))}</svg></div>"
    & "<div class='pn' style='{pos(HEAT)}'><div class='pt'><b>Floor × month intensity</b><span>same scale as the 3D · dim = outside filter</span></div>"
    & "<div class='hg'>" & _heat & "</div><div class='hm'>{"".join(f"<span>{m[0]}</span>" for m in MONTHS)}</div></div>"
    & "<div class='pn' style='{pos(MIX)}'><div class='pt'><b>Energy by use, MWh</b><span>share of period</span></div><div class='bx'>" & _mixRows & "</div></div>"
    & "<div class='pn' style='{pos(RANK)}'><div class='pt'><b>Highest-intensity floors</b><span>kWh/m² per month</span></div><div class='bx'>" & IF ( _nF = 0, "<div class='rr'>No floors in view</div>", _rank ) & "</div></div>"
    & "<div class='pn' style='{pos(EXC)}'><div class='pt'><b>Exceptions</b><span>" & COUNTROWS ( _exc ) + 0 & " flagged · " & COUNTROWS ( _gaps ) + 0 & " data gaps</span></div><div class='bx'>"
    & IF ( COUNTROWS ( _exc ) + COUNTROWS ( _gaps ) = 0, "<div class='ex'><div>No exceptions in view<small>rule: top band and occupancy under 50%, office and trading floors</small></div></div>", _excRows ) & "</div></div>"
    & "</div>\""""


# ---------------------------------------------------------------- body template of the 3D visual (Regular edition)
def static_cfg():
    """the static 3D around the data floors: overlay lines, lines and solids (another tower swaps this function)"""
    return {"overlay": diagrid(), "lines": [{"s": context()[1], "c": "#5b7590", "o": 0.35}],
            "solids": [{"t": plaza(), "c": "#13233a", "o": 0.85, "r": 0.9}, {"t": context()[0], "c": "#16283a", "o": 0.72, "r": 0.85},
                       {"t": spiral_bands(), "c": "#1f3340", "r": 0.25, "m": 0.3, "f": 1}, {"t": dome(), "c": "#b9d3db", "o": 0.9, "r": 0.15, "m": 0.35}]}


def body_template():
    three = open(os.path.join(HERE, "dist", "three-lite.js"), encoding="utf-8").read()
    rt = open(os.path.join(HERE, "dist", "runtime.js"), encoding="utf-8").read()
    c = ("html,body{margin:0;height:100%;background:transparent;overflow:hidden}"
         "#ts-stage{position:relative;width:100vw;height:100vh;overflow:hidden;font-family:'Segoe UI',system-ui,sans-serif}"
         ".ts-d,.htmlViewerEntry{display:none!important}.ts-legend{display:none}"
         ".ts-tip{position:absolute;pointer-events:none;opacity:0;transition:opacity .12s;padding:10px 12px;border-radius:10px;"
         f"border:1px solid {LINE};box-shadow:0 10px 30px rgba(0,0,0,.45);font-size:15px;display:flex;flex-direction:column;gap:3px;min-width:200px}}"
         ".ts-tip b{font-size:16px}"
         ".ts-modes{position:absolute;top:66px;left:44px;display:flex;padding:3px;gap:3px;border-radius:8px;background:rgba(7,11,18,.8);border:1px solid " + LINE + "}"
         ".ts-mode{font:600 14px 'Segoe UI',sans-serif;color:" + TX2 + ";background:transparent;border:0;border-radius:6px;padding:7px 14px;cursor:pointer}"
         ".ts-mode[aria-pressed=true]{background:" + TEAL + ";color:#04211d}")
    return ("<style>" + c + pin_css(PANEL, LINE, TX, TX2, TX3) + PLATE_CSS + "</style><div id='ts-stage' dir='ltr'></div>"
            "<script type='application/json' id='ts-cfg'>" + json.dumps({**CFG, **static_cfg()}, ensure_ascii=False, separators=(",", ":")) + "</script>"
            "<script>if(!window.TS3){" + three + "\n}</script><script>" + rt + "</script>{{content}}")


# ---------------------------------------------------------------- write
def main(root):
    pbip = [f for f in os.listdir(root) if f.endswith(".pbip")]
    name = pbip[0][:-5]
    sm = os.path.join(root, name + ".SemanticModel", "definition")
    rp = os.path.join(root, name + ".Report", "definition")
    open(os.path.join(sm, "tables", sub("FloorGeo") + ".tmdl"), "w", encoding="utf-8").write(sub(floorgeo_tmdl()))
    open(os.path.join(sm, "tables", sub("FloorMonth") + ".tmdl"), "w", encoding="utf-8").write(sub(floormonth_tmdl()))
    mp = os.path.join(sm, "model.tmdl")
    model = open(mp, encoding="utf-8").read()
    for t in (sub("FloorGeo"), sub("FloorMonth")):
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
        "visualType": SECURE, "query": {"queryState": {"content": {"projections": [measure_field(sub("FloorGeo"), sub("Tower Shell"))]}}},
        "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    tpl = body_template()
    visual(VPFX + "Scene", SCENE, 1000, 3, {
        "visualType": REGULAR,
        "query": {"queryState": {"content": {"projections": [measure_field(sub("FloorGeo"), sub("Tower Row"))]},
                                 "sampling": {"projections": [column_field(sub("FloorGeo"), "Floor")]}}},
        "objects": {"templates": [{"properties": {"bodyTemplate": lit("'" + tpl.replace("'", "''") + "'"), "rowTemplate": lit("'{{row}}'")}}],
                    "contentFormatting": [{"properties": {"renderMode": lit("'reconcile'")}}]},
        "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    for vid, slot, col, t in ((VPFX + "Month", SLOT_MONTH, "MonthLabel", 2), (VPFX + "Use", SLOT_USE, "Use", 1)):
        visual(vid, slot, 2000 + t, t, {
            "visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [{**column_field(sub("FloorMonth"), col), "active": True}]}}},
            "objects": {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
                        "items": [{"properties": {"fontColor": {"solid": {"color": lit(f"'{TX}'")}},
                                                  "background": {"solid": {"color": lit(f"'{PANEL}'")}}}}]},
            "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
    print(f"wrote {name}: tables FloorGeo ({len(FLOORS)} floors), FloorMonth ({len(ROWS)} rows); page {PAGE_ID}")


def query(out_dir):
    expr = "\n".join("\t" + l for l in sub(shell_dax()).strip("\n").split("\n"))
    variants = {k: (sub(v) if v else v) for k, v in (QV or {"all": None, "month": 'FloorMonth[MonthLabel] = "Aug"', "use": 'FloorMonth[Use] = "Office"',
                                                         "empty": "FloorMonth[Floor] = -1"}).items()}
    for n, f in variants.items():
        ev = 'ROW ( "html", [Shell Test] )' if not f else f'CALCULATETABLE ( ROW ( "html", [Shell Test] ), {f} )'
        open(os.path.join(out_dir, f"q_{VPFX}_{n}.dax"), "w", encoding="utf-8").write(f"DEFINE MEASURE {sub('FloorGeo')}[Shell Test] =\n{expr}\nEVALUATE {ev}\n")
    print("queries:", ", ".join(variants))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        query(sys.argv[2])
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else ".")
