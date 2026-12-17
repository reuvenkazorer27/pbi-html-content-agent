# -*- coding: utf-8 -*-
"""A central railway station on two crossing levels: an upper east-west level on a viaduct under a long glass barrel
roof (platforms 11-16) and a lower north-south level in a cut below the street (platforms 1-8). After the public shape
of Berlin Hauptbahnhof, simplified and approximate (rounded lengths, spacing and heights; from photos and published
descriptions, not drawings). Metric: load factor = passengers counted / seats offered, per platform sector per hour,
05:00 to midnight on an average weekday. INVENTED demo data (seeded): none of it is the railway's or the station's.
Trains are decoration; they carry no data. No logos or marks."""
import math
from scene import box, cyl, ext, tube, vault, rect, noise
import gen_demo

# ---------------------------------------------------------------- levels and lines (x east, y north, z up; metres)
UP_Z, PL_H, STREET = 23.4, 1.0, 14.0      # upper deck top, platform height, street level (lower level floor = 0)
UP_Y = (-18.0, 0.0, 18.0)                 # upper island platforms 11/12, 13/14, 15/16
LO_X = (-27.0, -9.0, 9.0, 27.0)           # lower island platforms 1/2, 3/4, 5/6, 7/8
HALF, SECT, ISL = 140.0, "ABCDE", 4.6     # platform half length, sectors, island half width
CUT_X, CUT_Y = 42.0, 150.0                # the cut-away over the lower level (in reality it lies under the street)
DECK_Y, DECK_X = 31.0, 260.0              # half width / half length of the viaduct in the picture
ROOF_X, ROOF_SPAN, ROOF_RISE, ROOF_Z = 160.0, 66.0, 15.0, UP_Z + 7.5

parts, values, base = [], {}, {}
HOURS = list(range(5, 25))
LAB = [f"{h % 24:02d}:00" for h in HOURS]
PER = ["Peak" if h in (7, 8, 9, 16, 17, 18) else ("Evening" if h >= 21 else "Daytime") for h in HOURS]
DEMAND = {5: .22, 6: .48, 7: .92, 8: 1.0, 9: .74, 10: .52, 11: .5, 12: .56, 13: .55, 14: .56, 15: .66, 16: .9, 17: .98,
          18: .86, 19: .62, 20: .48, 21: .38, 22: .3, 23: .22, 24: .14}
SEATS = {"11/12": 2100, "13/14": 2100, "15/16": 3000, "1/2": 1500, "3/4": 1800, "5/6": 1800, "7/8": 1500}   # per hour, all sectors
PLAT_K = {"11/12": .80, "13/14": .86, "15/16": 1.05, "1/2": .70, "3/4": .82, "5/6": .78, "7/8": .64}
SECT_K = {"A": .78, "B": .98, "C": 1.16, "D": 1.04, "E": .80}          # stairs and lifts sit at the middle
UNDER = {"7-8E"}                       # works narrow this platform end: counts well under the usual
GAPS = {("3-4B", 2), ("13-14E", 11)}  # passenger-counter faults (slot index): no count, grey, never zero


def add(key, plat, level, g):
    sc = key[-1]
    seats = SEATS[plat] // 5
    vals = []
    for i, h in enumerate(HOURS):
        load = DEMAND[h] * PLAT_K[plat] * SECT_K[sc] * (1 + 0.05 * noise(i, len(key), ord(sc), ord(key[0])))
        if key in UNDER and 8 <= h <= 20:
            load *= 0.74
        vals.append(None if (key, i) in GAPS else round(seats * load * (1 + 0.03 * noise(i, ord(sc), 3))))
    parts.append({"k": key, "n": f"Platform {plat} · sector {sc}", "l": key, "grp": f"Platform {plat}", "kind": level,
                  "g": {**g, "m": "paving"}, "cap": seats})
    values[key], base[key] = vals, seats


for i, y0 in enumerate(UP_Y):
    plat = f"{11 + 2 * i}/{12 + 2 * i}"
    for j, sc in enumerate(SECT):
        x0 = -HALF + j * 2 * HALF / 5
        add(f"{11 + 2 * i}-{12 + 2 * i}{sc}", plat, "Upper", box((x0 + HALF / 5, y0), 2 * HALF / 5 - 1.2, 2 * ISL, PL_H, z=UP_Z))
for i, x0 in enumerate(LO_X):
    plat = f"{1 + 2 * i}/{2 + 2 * i}"
    for j, sc in enumerate(SECT):
        y1 = HALF - j * 2 * HALF / 5                                  # sector A at the north end
        add(f"{1 + 2 * i}-{2 + 2 * i}{sc}", plat, "Lower", box((x0, y1 - HALF / 5), 2 * ISL, 2 * HALF / 5 - 1.2, PL_H, z=0))

# ---------------------------------------------------------------- the structure (static)
BALLAST = {"c": "#6f6a64", "r": 0.95}
GROUND = {"c": "#d6d4cf", "r": 0.95}
static = []
def S(g, m, **k):
    static.append({"g": g, "m": m, **k})

# the street: a thin surface, not a podium. The lower level really lies under it; here it is cut open to show the platforms
GZ = STREET - 0.6
RIV0, RIV1, BAS0, BAS1 = -215.0, -165.0, -238.0, -198.0      # the river along the south, the harbour basin to the west
for x0, y0, x1, y1 in ((-DECK_X, CUT_Y, DECK_X, 205), (-DECK_X, RIV1, DECK_X, -CUT_Y), (BAS1, -CUT_Y, -CUT_X, CUT_Y),
                       (CUT_X, -CUT_Y, DECK_X, CUT_Y), (-DECK_X, RIV1, BAS0, CUT_Y)):
    S(box(((x0 + x1) / 2, (y0 + y1) / 2), x1 - x0, y1 - y0, 0.6, z=GZ), GROUND, ctx=True, ed=0)
S(box((0, (RIV0 + RIV1) / 2), 2 * DECK_X, RIV1 - RIV0, 0.4, z=9.6), "water", ctx=True, ed=0)
S(box(((BAS0 + BAS1) / 2, (RIV1 + CUT_Y) / 2 + 2), BAS1 - BAS0, CUT_Y - RIV1 + 4, 0.4, z=9.6), "water", ctx=True, ed=0)
for y in (RIV1,):                                                       # quay walls
    S(box((0, y), 2 * DECK_X, 1.0, STREET - 9.6, z=9.6), "concrete", ctx=True, ed=0)
for x in (BAS0, BAS1):
    S(box((x, (RIV1 + CUT_Y) / 2), 1.0, CUT_Y - RIV1, STREET - 9.6, z=9.6), "concrete", ctx=True, ed=0)
# the cut-away: its floor, retaining walls, end walls with tunnel portals
S(box((0, 0), 2 * CUT_X, 2 * CUT_Y, 0.2, z=-0.2), BALLAST, ed=0)
for sx in (-1, 1):
    S(box((sx * CUT_X, 0), 1.2, 2 * CUT_Y, STREET), "concrete")
    S(box((0, sx * CUT_Y), 2 * CUT_X + 1.2, 1.2, STREET), "concrete")
    for x0 in LO_X:
        for d in (-7, 7):
            S(box((x0 + d, sx * (CUT_Y - 0.7)), 5.2, 0.3, 6.2), {"c": "#1f242b", "r": 0.9}, ed=0)
# the viaduct: deck, piers on land, a steel truss where it crosses the basin
for x0, x1, ctx in ((-DECK_X, -185, True), (-185, 185, False), (185, DECK_X, True)):
    S(box(((x0 + x1) / 2, 0), x1 - x0, 2 * DECK_Y, 2.4, z=UP_Z - 2.4), "concrete", ctx=ctx)
for x in [-DECK_X + 10 + 24 * k for k in range(22)]:
    if abs(x) < CUT_X + 2 or BAS0 - 2 < x < BAS1 + 2:
        continue
    for y in (-DECK_Y + 4, DECK_Y - 4):
        S(box((x, y), 2.6, 2.6, UP_Z - 2.4 - STREET, z=STREET), "concrete", ed=0, ctx=abs(x) > 185)
for y in (-DECK_Y + 4, 0, DECK_Y - 4):                                  # girders carrying the deck over the cut-away
    for sx in (-1, 1):
        S(box((sx * (CUT_X - 1.5), y), 2.0, 2.0, UP_Z - 2.4), "concrete", ed=0)
for y in (-DECK_Y + 1, DECK_Y - 1):                                     # the truss over the basin
    xs = [BAS0 - 6 + k * (BAS1 - BAS0 + 12) / 6 for k in range(7)]
    S(tube([(x, y, UP_Z - 2.4) for x in (xs[0], xs[-1])], 0.5), "darkSteel", ctx=True)
    S(tube([(x, y, 10.5) for x in (xs[0], xs[-1])], 0.5), "darkSteel", ctx=True)
    for a, b in zip(xs, xs[1:]):
        S(tube([(a, y, 10.5), (b, y, UP_Z - 2.4)], 0.35), "darkSteel", ctx=True)
        S(tube([(a, y, UP_Z - 2.4), (b, y, 10.5)], 0.35), "darkSteel", ctx=True)
# tracks: a ballast bed and two rails each
def track_x(x, z, y0, y1):
    S(box((x, (y0 + y1) / 2), 3.4, y1 - y0, 0.35, z=z), BALLAST, ed=0)
    for d in (-0.72, 0.72):
        S(tube([(x + d, y0, z + 0.45), (x + d, y1, z + 0.45)], 0.09), "steel", iso=False)
def track_y(y, z, x0, x1, ctx=False):
    S(box(((x0 + x1) / 2, y), x1 - x0, 3.4, 0.35, z=z), BALLAST, ed=0, ctx=ctx)
    for d in (-0.72, 0.72):
        S(tube([(x0, y + d, z + 0.45), (x1, y + d, z + 0.45)], 0.09), "steel", ctx=ctx, iso=False)
for y0 in UP_Y:
    for d in (-7, 7):
        track_y(y0 + d, UP_Z, -185, 185)
        track_y(y0 + d, UP_Z, -DECK_X, -185, True)
        track_y(y0 + d, UP_Z, 185, DECK_X, True)
for x0 in LO_X:
    for d in (-7, 7):
        track_x(x0 + d, 0.0, -CUT_Y, CUT_Y)
# overhead-line masts on the open deck outside the roof
for x in [s_ * (ROOF_X + 12 + 26 * k) for s_ in (-1, 1) for k in range(4)]:
    for y in (-DECK_Y + 1.5, DECK_Y - 1.5):
        S(box((x, y), 0.5, 0.5, 8.5, z=UP_Z), "darkSteel", ed=0, ctx=abs(x) > 185, iso=False)
    S(tube([(x, -DECK_Y + 1.5, UP_Z + 8.2), (x, DECK_Y - 1.5, UP_Z + 8.2)], 0.22), "darkSteel", ctx=abs(x) > 185, iso=False)

# the upper hall: glazed side walls, the barrel roof with swept-down ends, arched ribs and a diagonal lattice
ROOFG, FRAME = "roofGlass", "frame"
for sy in (-1, 1):
    S(box((0, sy * ROOF_SPAN / 2), 2 * ROOF_X, 0.3, ROOF_Z - UP_Z, z=UP_Z), ROOFG, ed=1)
    S(box((0, sy * ROOF_SPAN / 2), 2 * ROOF_X, 0.9, 0.9, z=ROOF_Z - 0.9), FRAME)
S(vault((0, 0), 2 * ROOF_X, ROOF_SPAN, ROOF_RISE, z=ROOF_Z, n=40), ROOFG)
for sx in (-1, 1):                                                       # the ends sweep down in two steps
    for k, (ln, rise, span) in enumerate(((10.0, 11.5, ROOF_SPAN - 2), (9.0, 7.5, ROOF_SPAN - 6))):
        S(vault((sx * (ROOF_X + 10.0 * k + ln / 2), 0), ln, span, rise, z=ROOF_Z - (0 if k == 0 else 1.5), n=32), ROOFG)
for k in range(17):
    x = -ROOF_X + k * 2 * ROOF_X / 16
    arc = [(x, ROOF_SPAN / 2 * math.cos(math.pi * t / 16), ROOF_Z + ROOF_RISE * math.sin(math.pi * t / 16)) for t in range(17)]
    S(tube(arc, 0.45), FRAME)
def on_roof(x, t):
    return (x, ROOF_SPAN / 2 * math.cos(t), ROOF_Z + ROOF_RISE * math.sin(t) + 0.15)
STEP = 2 * ROOF_X / 16
for k in range(-2, 17):
    for d in (1, -1):
        pts = [on_roof(-ROOF_X + (k + d * (i / 8.0) * 2) * STEP if d > 0 else -ROOF_X + (k + 2 - (i / 8.0) * 2) * STEP, math.pi * i / 8) for i in range(9)]
        pts = [p for p in pts if -ROOF_X <= p[0] <= ROOF_X]
        if len(pts) > 2:
            S(tube(pts, 0.16), FRAME, iso=False)

# the two office blocks that straddle the hall: legs north and south, a bridge over the roof; steel grid on glass,
# diagonal bracing on the bridge. Semi-transparent glass, so the platforms stay readable through them
OX, OW, OY0, OY1, OTOP, OBR = 56.0, 20.0, DECK_Y + 2, 64.0, STREET + 46.0, 47.0
GRID = "offGrid"
for sx in (-1, 1):
    cx = sx * OX
    for sy in (-1, 1):
        cy = sy * (OY0 + OY1) / 2
        S(box((cx, cy), OW, OY1 - OY0, OTOP - STREET, z=STREET), "offGlass", ed=1)
    S(box((cx, 0), OW, 2 * OY0, OTOP - OBR, z=OBR), "offGlass", ed=1)
    for z in [STREET + 4.2 * k for k in range(1, 11)]:                  # floor bands on the long faces
        for fx in (-1, 1):
            if z < OBR:
                for sy in (-1, 1):
                    S(box((cx + fx * OW / 2, sy * (OY0 + OY1) / 2), 0.35, OY1 - OY0, 0.35, z=z), GRID, ed=0, iso=False)
            else:
                S(box((cx + fx * OW / 2, 0), 0.35, 2 * OY1, 0.35, z=z), GRID, ed=0, iso=False)
    for y in [-OY1 + 6.4 * k for k in range(21)]:                        # mullions
        z0 = STREET if abs(y) >= OY0 else OBR
        for fx in (-1, 1):
            S(box((cx + fx * OW / 2, y), 0.35, 0.35, OTOP - z0, z=z0), GRID, ed=0, iso=False)
    for fx in (-1, 1):                                                   # bracing on the bridge
        for k in range(5):
            y0 = -OY0 + k * 2 * OY0 / 5
            y1 = y0 + 2 * OY0 / 5
            S(tube([(cx + fx * OW / 2, y0, OBR), (cx + fx * OW / 2, y1, OTOP)], 0.3), GRID, iso=False)
            S(tube([(cx + fx * OW / 2, y0, OTOP), (cx + fx * OW / 2, y1, OBR)], 0.3), GRID, iso=False)

# ---------------------------------------------------------------- trains (decoration, never data)
ICE = {"c": "#f4f4f1", "c2": "#27303d", "c3": "#c8102e", "len": 25.0, "w": 2.9, "h": 3.9}
RE = {"c": "#d3122c", "c2": "#2b2f3a", "c3": "#f4f4f1", "len": 26.0, "w": 2.8, "h": 4.3}
SB = {"c": "#9b1d26", "c2": "#2b2f3a", "c3": "#e2a33a", "len": 18.3, "w": 3.0, "h": 3.6}


def train(kind, cars, a, b, cycle, t0, v=24, dwell=22):
    """a train only ever stands on its path, and the path is laid on track that exists, so no car hangs in the air"""
    L = math.dist(a, b)
    tl = cars * (kind["len"] + 0.8)
    pts = [a[0], a[2], a[1], b[0], b[2], b[1]]                         # runtime order: x, height, y
    return {**kind, "cars": cars, "p": [round(c, 2) for c in pts], "stop": round(L / 2 + tl / 2, 1), "cycle": cycle, "t0": t0, "dwell": dwell, "v": v}


movers = []
UPX = DECK_X - 2                                                        # the deck runs the whole width of the picture
for k, (y, d, kind, cars) in enumerate([(UP_Y[0] - 7, 1, ICE, 7), (UP_Y[0] + 7, -1, RE, 5), (UP_Y[1] - 7, 1, ICE, 8),
                                        (UP_Y[1] + 7, -1, ICE, 7), (UP_Y[2] - 7, 1, SB, 4), (UP_Y[2] + 7, -1, SB, 4)]):
    a, b = (-UPX, y, UP_Z + 0.45), (UPX, y, UP_Z + 0.45)
    movers.append(train(kind, cars, *((a, b) if d > 0 else (b, a)), 70 + 9 * k, 13 * k + 4, v=26 if kind is SB else 24))
for k, (x, d, kind, cars) in enumerate([(LO_X[0] - 7, 1, ICE, 7), (LO_X[1] + 7, -1, RE, 5), (LO_X[2] - 7, 1, ICE, 8), (LO_X[3] + 7, -1, RE, 4)]):
    a, b = (x, -CUT_Y + 1, 0.45), (x, CUT_Y - 1, 0.45)                 # out of one tunnel portal, into the other
    movers.append(train(kind, cars, *((a, b) if d > 0 else (b, a)), 82 + 11 * k, 21 * k + 30))

INK = "#3346a8"
SCENE = {
    "id": "station", "page": "Station", "table": "Hbf", "prefix": "hb", "monogram": "HBF",
    "title": "Central station · Platform load", "subtitle": "35 platform sectors in 3D · invented demo data, an average weekday · shape after Berlin Hbf, approximate",
    "theme": "frost", "layout": "center",
    "colors": {"accent": INK, "soft": "#e4e8f6", "flag": "#c8102e"},
    "ramp": ["#dbe5f6", "#a9c0e8", "#7193d6", "#4762b9", "#272d7c"],
    "metric": {"name": "Load factor", "kind": "ratio", "fmt": "pct", "digits": 0, "good": "low"},
    "part_name": "sector", "part_plural": "sectors", "group_name": "Platform",
    "slots": {"name": "Hour", "plural": "hours", "labels": LAB, "period": PER, "period_name": "Period", "every": 4,
              "all_label": "All day", "all_note": "the hours in view", "step": 1100},
    "flag": {"op": ">", "value": 1.0, "text": "more passengers than seats offered"},
    "parts": parts, "values": values, "base": base,
    "static": static, "movers": movers,
    "materials": {"roofGlass": {"c": "#8aa0b2", "o": 0.42, "r": 0.08, "m": 0.35}, "frame": {"c": "#e6eaee", "r": 0.4, "m": 0.4},
                  "offGlass": {"c": "#6f8796", "o": 0.5, "r": 0.06, "m": 0.5}, "offGrid": {"c": "#4b535c", "r": 0.5, "m": 0.5}},
    "real_label": "Station",
    "plate": gen_demo.plate("berlin", width=1100, quality=72, pos="50% 45%"),
    "camera": {"fitScale": 0.5, "elev": 0.42, "targetY": 0.7, "envIntensity": 0.6},
    "iso": {"rot": 0},
    "hero_title": "The station · platform sectors",
}
