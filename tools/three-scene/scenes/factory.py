# -*- coding: utf-8 -*-
"""A machining plant: four production lines of six machines in one hall, conveyors between them, a tank farm and
loading docks outside, forklifts on the aisles. Metric: utilisation = run minutes / planned minutes, per machine per
hour over one day (06:00 to 05:00, three shifts). INVENTED demo data (seeded), a generic plant, not a real one."""
from scene import box, cyl, ext, tube, lathe, rect, noise

LINES = ["Line A", "Line B", "Line C", "Line D"]
KINDS = [("Saw", 5.0, 3.8, 2.6), ("CNC mill", 5.4, 4.4, 3.6), ("CNC lathe", 6.2, 3.4, 3.0),
         ("Robot cell", 5.0, 5.0, 3.8), ("Wash", 6.6, 3.6, 3.2), ("Pack", 4.6, 4.0, 2.8)]
HOURS = [f"{(6 + i) % 24:02d}" for i in range(24)]
SHIFT = ["Early"] * 8 + ["Late"] * 8 + ["Night"] * 8

parts, values = [], {}
X0, DX, Y0, DY = -27.5, 11.0, -19.5, 13.0           # machine grid: x along the line, y across the lines
for li, line in enumerate(LINES):
    y = Y0 + li * DY
    for mi, (kind, w, d, h) in enumerate(KINDS):
        k = f"{'ABCD'[li]}{mi + 1}"
        x = X0 + mi * DX
        g = box((x, y), w, d, h, z=0.15)
        if kind == "Robot cell":
            g = cyl((x, y), 2.7, h, z=0.15, n=28)          # a round fenced cell
        parts.append({"k": k, "n": f"{kind} {k}", "l": k, "grp": line, "kind": kind, "g": {**g, "m": "steel" if kind != "Robot cell" else "safety"}, "cap": 60})
        base = 0.86 - 0.05 * li + 0.04 * noise(li, mi)
        vals = []
        for i in range(24):
            sh = SHIFT[i]
            u = base - (0.12 if sh == "Night" else 0.0) + 0.06 * noise(li, mi, i)
            if i in (0, 8, 16):
                u -= 0.25                                    # shift handover
            if (li, mi) == (2, 3) and 9 <= i <= 14:
                u = 0.18 + 0.05 * noise(i)                   # the robot cell on line C is down most of the late morning
            if (li, mi) == (3, 1):
                u -= 0.22                                    # the mill on line D runs short all day (tooling)
            vals.append(round(60 * max(0.0, min(1.0, u)), 1))
        values[k] = vals
values["B4"][19] = None                                      # PLC log gaps: no data, never zero
values["B4"][20] = None
values["D6"][3] = None

# ---------------------------------------------------------------- the hall and the yard (static)
HX0, HX1, HY0, HY1, HH = -35.0, 35.0, -27.0, 26.0, 9.5
static = [
    {"g": ext(rect(-44, -36, 66, 40), 0.06), "m": "paving", "ctx": True},
    {"g": ext(rect(HX0, HY0, HX1, HY1), 0.15), "m": "concrete"},                       # hall floor slab
]
for li in range(4):                                                                     # walkways painted between lines
    y = Y0 + li * DY + DY / 2
    if li < 3:
        static.append({"g": box((0, y), 66, 1.4, 0.02, z=0.15), "m": {"c": "#e9c95a", "r": 0.7}, "ed": 0})
# hall walls: low concrete plinth, glazing above, open on the camera sides so the lines stay visible
static += [
    {"g": box((0, HY0), HX1 - HX0, 0.4, 1.2), "m": "concrete"},
    {"g": box((HX0, (HY0 + HY1) / 2), 0.4, HY1 - HY0, 1.2), "m": "concrete"},
    {"g": box((0, HY0), HX1 - HX0, 0.2, HH - 1.2, z=1.2), "m": "glass", "ed": 1},
    {"g": box((HX0, (HY0 + HY1) / 2), 0.2, HY1 - HY0, HH - 1.2, z=1.2), "m": "glass", "ed": 1},
]
for i in range(6):                                                                      # portal frames carrying the roof
    x = HX0 + i * (HX1 - HX0) / 5
    static += [{"g": box((x, HY0), 0.35, 0.35, HH), "m": "aluminium", "ed": 0}, {"g": box((x, HY1), 0.35, 0.35, HH), "m": "aluminium", "ed": 0},
               {"g": box((x, (HY0 + HY1) / 2), 0.3, HY1 - HY0, 0.45, z=HH), "m": "aluminium", "ed": 0}]
static.append({"g": box((0, (HY0 + HY1) / 2), HX1 - HX0, HY1 - HY0, 0.3, z=HH + 0.6), "m": "roof", "mode": "facade", "iso": False})
# conveyors linking the machines of each line, on legs
for li in range(4):
    y = Y0 + li * DY - 3.6
    static.append({"g": tube([(X0 - 3, y, 1.1), (X0 + 5 * DX + 3, y, 1.1)], 0.4), "m": "darkSteel"})
    for mi in range(6):
        static.append({"g": box((X0 + mi * DX + 5.5, y), 0.2, 0.2, 1.0), "m": "darkSteel", "ed": 0})
# tank farm (coolant and oil) and docks outside
for i, (x, y, r, h) in enumerate([(46, -30, 3.2, 9), (46, -20, 3.2, 9), (55, -25, 2.6, 7)]):
    static += [{"g": cyl((x, y), r, h, z=0.1), "m": "white"},
               {"g": lathe((x, y), [(r, 0), (r * 0.6, 1.0), (0, 1.3)], z=h + 0.1), "m": "white"}]
static.append({"g": tube([(46, -30, 8.0), (46, -20, 8.0), (55, -25, 6.5), (40, -25, 6.5), (34, -24, 6.5)], 0.3), "m": "steel"})
for i in range(5):
    static.append({"g": box((-20 + i * 10, HY1 + 5), 3.4, 10, 3.2, z=0.1), "m": {"c": "#7b8591", "r": 0.5}, "ctx": True})      # trailers at the docks
movers = [                                                                              # forklifts: decoration, never data
    {"p": [-30, 0.15, -14, 30, 0.15, -14], "c": "#e0a82e", "c2": "#2b2e33", "len": 2.4, "w": 1.2, "h": 2.1, "v": 4, "stop": 30, "dwell": 6, "cycle": 30, "t0": 0},
    {"p": [30, 0.15, 0, -30, 0.15, 0], "c": "#e0a82e", "c2": "#2b2e33", "len": 2.4, "w": 1.2, "h": 2.1, "v": 4, "stop": 22, "dwell": 8, "cycle": 34, "t0": 11},
    {"p": [-30, 0.15, 14, 30, 0.15, 14], "c": "#e0a82e", "c2": "#2b2e33", "len": 2.4, "w": 1.2, "h": 2.1, "v": 4, "stop": 40, "dwell": 5, "cycle": 32, "t0": 20},
]

SCENE = {
    "id": "factory", "page": "Factory floor", "table": "Plant", "prefix": "pl", "monogram": "P2",
    "title": "Plant 2 · Machine utilisation", "subtitle": "24 machines in 3D · invented demo data, a generic plant",
    "theme": "paper", "layout": "center",
    "metric": {"name": "Utilisation", "kind": "ratio", "fmt": "pct", "digits": 1, "good": "high"},
    "part_name": "machine", "part_plural": "machines", "group_name": "Line",
    "slots": {"name": "Hour", "plural": "hours", "labels": HOURS, "period": SHIFT, "period_name": "Shift", "every": 3,
              "all_label": "All day", "all_note": "the hours in view"},
    "flag": {"op": "<", "value": 0.6, "text": "utilisation under 60%"},
    "parts": parts, "values": values,
    "static": static, "movers": movers,
    "camera": {"fitScale": 0.56, "elev": 0.6, "targetY": 0.1},
    "hero_title": "The hall · machines",
}
