# -*- coding: utf-8 -*-
"""English floor-energy dashboard of a supertall tower, written into an existing PBIP as page `burj`. Reuses the tower
engine (gen_tower.py) by swapping its geometry, data, palette, layout and wording.

  python -I gen_burj.py <folder holding X.pbip>        write tables, measures, page (run `node build.mjs` first)
  python -I gen_burj.py --query <dir>                  DAX test queries of the shell (all / one month / one use / empty)

Shape: after Burj Khalifa, Dubai (public figures: 828 m to the spire tip, 163 floors, a Y-shaped plan of three wings
around a hexagonal core; the wings step back one after another as the tower rises, in a spiral, and the core runs on
into the spire). Approximate, from photos and published figures, not drawings. The 163 floors are drawn and reported as
41 bands of four floors so the heat map stays readable.
Data: INVENTED - every energy, occupancy and alert number is generated below (seeded); none of it is the real
building's. Uses by band are approximate (hotel, residences, corporate suites, observation decks, mechanical floors)."""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
import gen_demo
import gen_tower as gt

noise, area, tri_quad = gt.noise, gt.area, gt.tri_quad

# ---------------------------------------------------------------- palette: light sand, deep teal accent
gt.BG, gt.PANEL, gt.LINE, gt.GRIDC = "#f3eee6", "#ffffff", "#e2d8c8", "#ebe4d8"
gt.TX, gt.TX2, gt.TX3 = "#231c14", "#5a4e40", "#74675a"
gt.RAMP = ["#fdebc8", "#f6c17f", "#ea8a4e", "#c9553a", "#7c2b33"]       # energy intensity, low (pale sand) to high (deep red)
gt.NODATA, gt.FLAG, gt.TEAL = "#a8a29e", "#0e7490", "#0e6b80"
gt.UP, gt.DOWN = "#b42318", "#0e7490"
gt.PAGE_ID, gt.PAGE_NAME, gt.VPFX = "burj", "Burj Khalifa", "bk"
gt.BUILDING = "Burj Khalifa"

# ---------------------------------------------------------------- layout: a narrow column for a very tall tower, wide panels beside it
M, G = gt.M, gt.G
gt.HERO = (M, gt.BODY_Y, 400, gt.BODY_H)
gt.SCENE = (0, gt.HERO[1] - 8, gt.HERO[0] + gt.HERO[2] + 8, 1080 - gt.HERO[1] + 8)
gt.C2X = gt.HERO[0] + gt.HERO[2] + G
gt.C2W = (1920 - M - gt.C2X - G) // 2
gt.C3X = gt.C2X + gt.C2W + G
gt.C3W = 1920 - M - gt.C3X
gt.TREND = (gt.C2X, gt.BODY_Y, gt.C2W, 250)
gt.HEAT = (gt.C2X, gt.BODY_Y + 250 + G, gt.C2W, gt.BODY_H - 250 - G)
gt.MIX = (gt.C3X, gt.BODY_Y, gt.C3W, 250)
gt.RANK = (gt.C3X, gt.BODY_Y + 250 + G, gt.C3W, 268)
gt.EXC = (gt.C3X, gt.RANK[1] + gt.RANK[3] + G, gt.C3W, 1080 - M - (gt.RANK[1] + gt.RANK[3] + G))

# ---------------------------------------------------------------- geometry
N_BANDS, BAND_H = 41, 14.3          # four floors of about 3.6 m each; the occupied tower tops out near 586 m
TOP_OCC = N_BANDS * BAND_H
TIP = 828.0
WINGS = (90.0, 210.0, 330.0)
L0, L_MIN = 54.0, 17.0              # centre-to-tip length of a wing at the base and where its setbacks end
SETBACKS = [(40.0 + 20.0 * k, k % 3) for k in range(27)]       # 27 setbacks, each in the next wing round: the spiral


def wing_len(i, z):
    n = sum(1 for zz, w in SETBACKS if w == i and zz <= z)
    return max(L_MIN, L0 - n * (L0 - L_MIN) / 9)


def inside(x, y, z):
    w = 30.0 - 12.0 * z / TOP_OCC                  # wing width
    if math.hypot(x, y) <= 15.0 - 5.0 * z / TOP_OCC:
        return True
    for i, th in enumerate(WINGS):
        ux, uy = math.cos(math.radians(th)), math.sin(math.radians(th))
        L = wing_len(i, z) - w / 2
        t = max(0.0, min(L, x * ux + y * uy))
        if math.hypot(x - t * ux, y - t * uy) <= w / 2:
            return True
    return False


def footprint(z):
    """the Y plan at height z: a ray from the core, stepped out to the edge of three capsule wings and the core"""
    pts = []
    for k in range(120):
        a = math.radians(k * 3)
        r = 0.0
        while r < 70 and inside((r + 0.25) * math.cos(a), (r + 0.25) * math.sin(a), z):
            r += 0.25
        pts.append((r * math.cos(a), r * math.sin(a)))
    return pts


def use_of(b):
    if b == 1: return "Lobby"
    if b in (2, 10): return "Hotel"
    if b in (5, 11, 19, 28, 35, 40, 41): return "Mechanical"
    if b in (31, 37): return "Observatory"
    if b >= 29: return "Office"
    return "Residential"


FLOORS = []
for b in range(1, N_BANDS + 1):
    z = (b - 1) * BAND_H
    fp = footprint(z + BAND_H / 2)
    FLOORS.append((b, f"L{4 * b - 3:03d}–{4 * b:03d}", use_of(b), " ".join(f"{x:.1f},{y:.1f}" for x, y in fp),
                   round(z, 2), BAND_H, round(area(fp) * 4)))

BASE = {"Lobby": 24.0, "Hotel": 30.0, "Residential": 13.0, "Office": 15.0, "Observatory": 38.0, "Mechanical": 34.0}
OCC = {"Lobby": 0.45, "Hotel": 0.72, "Residential": 0.78, "Office": 0.66, "Observatory": 0.58, "Mechanical": 0.0}
VACANT = {22}                                  # a residential band under refurbishment: low energy, low occupancy
LEFT_ON = {30}                                 # the exception: an office band with cooling left on at low occupancy
METER_GAP = {(14, 7), (26, 2), (26, 3)}        # meter faults: no reading (grey, never zero)
ROWS = []
for b, _, use, _, _, _, a in FLOORS:
    for m in range(1, 13):
        season = 1 + 0.36 * math.cos(2 * math.pi * (m - 7.5) / 12)          # desert cooling load peaks in July-August
        base = BASE[use] * (0.35 if b in VACANT else 1) * (2.4 if b in LEFT_ON else 1)
        e = base * season * (1 + 0.06 * noise(b, m, 2)) * a
        occ = OCC[use] * (0.12 if b in VACANT else 1) * (0.45 if b in LEFT_ON else 1) * (1 + 0.05 * noise(m, b, 5))
        if use == "Residential" and m in (7, 8):
            occ *= 0.82                        # summer away
        alerts = max(0, int(round(1.0 + 1.6 * noise(b, m, 9) + (2 if use == "Mechanical" else 0) + (3 if b in LEFT_ON and m >= 5 else 0))))
        ROWS.append((b, m, use, None if (b, m) in METER_GAP else round(e), round(min(occ, 0.98), 3), alerts))
gt.FLOORS, gt.ROWS, gt.N_FLOORS = FLOORS, ROWS, N_BANDS


def frustum(z0, z1, r0, r1, n=24):
    t = []
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda r, a, zz: [r * math.cos(a), zz, r * math.sin(a)]
        tri_quad(t, p(r0, a0, z0), p(r0, a1, z0), p(r1, a1, z1), p(r1, a0, z1))
    return t


def spire():
    t = []
    for z0, z1, r0, r1 in ((TOP_OCC, 640, 11.0, 9.0), (640, 700, 8.0, 6.0), (700, 760, 5.4, 3.6), (760, TIP, 3.0, 0.3)):
        t += frustum(z0, z1, r0, r1)
    return [round(v, 2) for v in t]


def fins():
    """vertical stainless fins on the facade: every fifth outline point of each band, the height of the band"""
    s = []
    for b, _, _, fp, z, h, _ in FLOORS:
        pts = [tuple(map(float, p.split(","))) for p in fp.split()]
        for x, y in pts[::5]:
            if math.hypot(x, y) > 2:
                s += [x * 1.01, z + 0.3, y * 1.01, x * 1.01, z + h - 0.3, y * 1.01]
    return [round(v, 2) for v in s]


def podium():
    t, n, r = [], 72, 92.0
    for k in range(n):
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        t += [0, 0.03, 0, r * math.cos(a1), 0.03, r * math.sin(a1), r * math.cos(a0), 0.03, r * math.sin(a0)]
    return [round(v, 2) for v in t]


gt.static_cfg = lambda: {"overlay": fins(), "lines": [],
                         "solids": [{"t": podium(), "c": "#e6dccb", "o": 0.9, "r": 0.9},
                                    {"t": spire(), "c": "#dce4ea", "r": 0.35, "m": 0.1}]}
gt.CFG = {**gt.CFG,
          "ramp": gt.RAMP, "noDataColor": gt.NODATA, "bg": gt.BG, "fogColor": gt.BG, "fogNear": 3.2, "fogFar": 4.8,
          "shadowOpacity": 0.12, "edge": "#ffffff", "edgeOpacity": 0.3, "ghostColor": "#8a7f70", "ghostOpacity": 0.1,
          "ghostEdgeOpacity": 0.25, "flagEdge": gt.FLAG, "floorGap": 0.5, "overlayColor": "#6f7d88", "overlayOpacity": 0.35,
          "glass": "#dbe4ec", "glassRough": 0.3, "glassMetal": 0.15, "facadeTex": {"w": 3.2, "h": 3.575, "frame": "#f6f7f9", "spandrel": "rgba(120,130,142,.35)"}, "fitScale": 1.06, "elev": 0.14, "targetY": 0.6,
          "sun": 1.3, "hemi": 1.2, "tipBg": "rgba(255,255,255,.97)", "tipText": gt.TX,
          "plate": gen_demo.plate("burj", crop=(560, 0, 1180, 947), width=620, map={"x": 884, "z0": 0, "y0": 905, "z1": 828, "y1": 128})}
_body = gt.body_template
gt.body_template = lambda: _body().replace("rgba(7,11,18,.8)", "rgba(255,255,255,.92)").replace("color:#04211d", "color:#ffffff")

# ---------------------------------------------------------------- wording, names and the tower page's dark details (model and shell only)
gt.REPL = [("FloorGeo", "BurjBand"), ("FloorMonth", "BandMonth"), ("Tower Shell", "Burj Shell"), ("Tower Row", "Burj Row"),
           ("Floor EUI", "Band EUI"), ("London · 40 floors", "Dubai · 163 floors in 41 bands of four"),
           ("Floors in top band", "Bands in top fifth"), ("floors with gaps", "bands with gaps"), ("No floors in view", "No bands in view"),
           ("Highest-intensity floors", "Highest-intensity bands"), ("Floor × month intensity", "Band × month intensity"),
           ('"Office", "Trading"', '"Office", "Residential"'), ("office and trading floors", "office and residential bands"),
           ("#ffc857", gt.TEAL), ("rgba(255,200,87,.14)", "rgba(14,107,128,.10)"), ("#172331", "#efe7da"), ("#152130", "#efe7da"),
           ("rgba(45,212,191,.12)", "rgba(14,107,128,.07)"), ("rgba(110,92,198,.05)", "rgba(201,85,58,.04)"),
           ("rgba(45,212,191,.35)", "rgba(14,107,128,.3)"), ("#6e5cc6", "#c9553a"),
           ("grid-template-columns:44px repeat(12,1fr)", "grid-template-columns:76px repeat(12,1fr)"), (".hm{position:absolute;left:66px", ".hm{position:absolute;left:98px"),
           (".rr .k{width:42px", ".rr .k{width:84px")]
gt.QV = {"all": None, "month": 'FloorMonth[MonthLabel] = "Aug"', "use": 'FloorMonth[Use] = "Residential"', "empty": "FloorMonth[Floor] = -1"}
_tag = gen_demo.tag
gen_demo.tag = gt.tag = lambda name: _tag(gt.sub(name))   # own lineage tags, never the Gherkin page's

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        gt.query(sys.argv[2])
    else:
        gt.main(sys.argv[1] if len(sys.argv) > 1 else ".")
