# -*- coding: utf-8 -*-
"""A data-centre hall: four rows of twelve racks on a raised floor, cold aisles (perforated tiles) and a contained hot
aisle, CRAC cooling units along both side walls, cable trays over every row, and a generator yard outside. Metric: rack
power draw in kW, per rack per hour over one day (00 to 23). Lower is better. INVENTED demo data (seeded), a generic
hall, not a real one; shapes are approximate."""
from scene import box, cyl, ext, tube, rect, noise

ROWS = ["Row A", "Row B", "Row C", "Row D"]
NR = 12                                              # racks per row
RW, RD, RH = 0.6, 1.2, 2.2                           # rack width, depth, height (m)
FZ = 0.6                                             # raised floor height
ROW_Y = [-4.2, -1.8, 0.6, 3.0]                       # rack row centres: cold A|B, hot B|C, cold C|D
X0 = -(NR - 1) * RW / 2
HOURS = [f"{i:02d}" for i in range(24)]
PERIOD = ["Night"] * 7 + ["Day"] * 12 + ["Evening"] * 5

parts, values = [], {}
for ri, row in enumerate(ROW_Y):
    for i in range(NR):
        k = f"{'ABCD'[ri]}{i + 1:02d}"
        gpu = ri == 2 and i in (6, 7)                  # two GPU racks in row C
        kind = "GPU rack" if gpu else ("Network rack" if i == 0 else "Server rack")
        parts.append({"k": k, "n": f"{kind} {k}", "l": k, "grp": ROWS[ri], "kind": kind,
                      "g": {**box((X0 + i * RW, row), RW - 0.04, RD, RH, z=FZ), "m": "darkSteel"}})
        base = (3.2 if i == 0 else 5.6 + 0.6 * ri) + 0.9 * noise(ri, i)
        vals = []
        for h in range(24):
            load = 0.82 + 0.22 * max(0.0, 1 - abs(h - 14) / 8)          # busy afternoon
            v = base * load + 0.35 * noise(ri, i, h)
            if gpu:
                v = 11.5 + 2.2 * max(0.0, 1 - abs(h - 3) / 6) + 0.6 * noise(i, h)   # night training job
            vals.append(round(max(0.5, v), 2))
        values[k] = vals
values["B05"][9] = None                               # PLC log gaps: no data, never zero
values["B05"][10] = None
values["D11"][17] = None

# ---------------------------------------------------------------- the hall and the yard (static)
HX0, HX1, HY0, HY1, HH = -6.6, 6.6, -6.4, 5.2, 3.2
static = [
    {"g": ext(rect(-22, -9.5, 9.5, 8.5), 0.05), "m": "paving", "ctx": True},
    {"g": ext(rect(HX0, HY0, HX1, HY1), FZ), "m": {"c": "#d9dde2", "r": 0.8}, "fit": True},       # raised floor
]
for y0, y1 in ((-3.6, -2.4), (1.2, 2.4)):                                                       # cold aisles: perforated tiles
    static.append({"g": box((0, (y0 + y1) / 2), NR * RW, y1 - y0, 0.02, z=FZ), "m": {"c": "#7fb4dc", "r": 0.6}, "ed": 0})
static += [                                                                                     # hot-aisle containment B|C
    {"g": box((X0 - RW / 2 - 0.03, -0.6), 0.06, 1.2, RH, z=FZ), "m": "glass", "ed": 1},
    {"g": box((-X0 + RW / 2 + 0.03, -0.6), 0.06, 1.2, RH, z=FZ), "m": "glass", "ed": 1},
]
# walls: solid on the two far sides, a low kerb on the camera sides so the rows stay visible
static += [
    {"g": box((0, HY0), HX1 - HX0, 0.25, HH, z=0), "m": "plaster"},
    {"g": box((HX0, (HY0 + HY1) / 2), 0.25, HY1 - HY0, HH, z=0), "m": "plaster"},
    {"g": box((0, HY1), HX1 - HX0, 0.2, FZ + 0.3), "m": "plaster"},
    {"g": box((HX1, (HY0 + HY1) / 2), 0.2, HY1 - HY0, FZ + 0.3), "m": "plaster"},
]
for x in (HX0 + 0.75, HX1 - 0.75):                                                                # CRAC units along both side walls
    for y in (-4.6, -1.2, 2.2):
        static += [{"g": box((x, y), 0.9, 2.4, 2.0, z=FZ), "m": "white"},
                   {"g": box((x + (0.47 if x < 0 else -0.47), y), 0.02, 2.0, 0.5, z=FZ + 1.3), "m": {"c": "#5c6a78", "r": 0.6}, "ed": 0}]
for row in ROW_Y:                                                                               # cable trays over every row, on hangers
    static.append({"g": box((0, row), NR * RW + 0.6, 0.3, 0.08, z=FZ + RH + 0.7), "m": {"c": "#e0a82e", "r": 0.55}, "ed": 0})
    for x in (X0 - 0.2, 0, -X0 + 0.2):
        static.append({"g": box((x, row), 0.05, 0.05, 0.5, z=FZ + RH + 0.65), "m": "steel", "ed": 0})
static.append({"g": box((X0 - 1.0, 0), 0.45, 8.0, 0.1, z=FZ + RH + 0.55), "m": {"c": "#e0a82e", "r": 0.55}, "ed": 0})   # spine tray
# generator yard outside the west wall (behind the hall from the camera): three containerised generators, a belly fuel tank each, exhaust stacks, a fence
GX = -12.0
for i, y in enumerate((-5.5, -0.8, 3.9)):
    static += [{"g": box((GX, y), 6.0, 2.4, 0.6, z=0.05), "m": {"c": "#5a6068", "r": 0.7}},
               {"g": box((GX, y), 6.0, 2.4, 2.5, z=0.65), "m": {"c": "#2f6b4f", "r": 0.55}},
               {"g": cyl((GX - 2.3, y + 0.6), 0.22, 1.6, z=3.15), "m": "steel"}]
static += [{"g": box((GX, -8.5), 10.0, 0.05, 2.0), "m": {"c": "#9aa3ad", "o": 0.5}, "ed": 0, "ctx": True},
           {"g": box((GX, 7.0), 10.0, 0.05, 2.0), "m": {"c": "#9aa3ad", "o": 0.5}, "ed": 0, "ctx": True},
           {"g": box((GX - 5.0, -0.75), 0.05, 16.5, 2.0), "m": {"c": "#9aa3ad", "o": 0.5}, "ed": 0, "ctx": True},
           {"g": tube([(GX + 3.0, -0.8, 1.2), (HX0 - 0.1, -0.8, 1.2)], 0.25), "m": "darkSteel"}]          # power duct into the hall

SCENE = {
    "id": "datahall", "page": "Data hall", "table": "Hall", "prefix": "dh", "monogram": "DH",
    "title": "Data hall 1 · Rack power draw", "subtitle": "48 racks in 3D · invented demo data, a generic hall, shapes approximate",
    "theme": "frost", "layout": "center",
    "metric": {"name": "Power draw", "kind": "mean", "fmt": "num", "digits": 1, "unit": "kW", "good": "low"},
    "part_name": "rack", "part_plural": "racks", "group_name": "Row",
    "slots": {"name": "Hour", "plural": "hours", "labels": HOURS, "period": PERIOD, "period_name": "Period", "every": 3,
              "all_label": "All day", "all_note": "the hours in view"},
    "flag": {"op": ">", "value": 9.0, "text": "draw over 9 kW"},
    "parts": parts, "values": values,
    "static": static, "movers": [],
    "camera": {"fitScale": 0.66, "elev": 0.72, "targetY": 1.1},
    "hero_title": "The hall · racks",
}
