# -*- coding: utf-8 -*-
"""An emergency department, cut away: resuscitation, majors, minors, paediatrics, observation and triage around a
central nurses' station, a waiting room, an ambulance bay outside. Metric: bay occupancy = minutes occupied / 60, per
bay per hour over one day (08:00 to 07:00). INVENTED demo data (seeded), a generic department, not a real hospital;
shapes are approximate. Ambulances are decoration and carry no data. No patient data of any kind."""
from scene import box, cyl, ext, tube, rect, noise

HOURS = [f"{(8 + i) % 24:02d}:00" for i in range(24)]
PER = ["Day"] * 10 + ["Evening"] * 6 + ["Night"] * 8              # 08-17 day, 18-23 evening, 00-07 night
ARRIVE = [.70, .82, .92, .98, 1.0, .97, .94, .92, .93, .95, .98, 1.0, .97, .9, .8, .7, .6, .52, .46, .42, .4, .42, .48, .58]

ZONES = {   # group: (load level, evening lift, night level)
    "Resus": (.55, .10, .40), "Majors": (.86, .12, .70), "Minors": (.62, .05, .20),
    "Paediatrics": (.50, .28, .25), "Observation": (.70, .00, .85), "Triage": (.72, .08, .35)}

parts, values, static = [], {}, []
FZ = 0.15                                                         # the coloured floor of each bay sits on the slab


def S(g, m, **k):
    static.append({"g": g, "m": m, **k})


def bay(key, name, grp, x0, y0, x1, y1, bed="bed"):
    cx, cy, w, d = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
    parts.append({"k": key, "n": name, "l": key, "grp": grp, "kind": grp, "g": {**box((cx, cy), w - 0.3, d - 0.3, FZ, z=0.1), "m": "paving"}, "cap": 60})
    lvl, eve, night = ZONES[grp]
    own = 1 + 0.16 * noise(ord(key[0]), len(key), ord(key[-1]), 5)      # each bay its own level (position, staffing, kit)
    vals = []
    for i in range(24):
        per = PER[i]
        u = lvl * ARRIVE[i] + (eve if per == "Evening" else 0)
        if per == "Night":
            u = night * (0.9 + 0.1 * ARRIVE[i])
        u = u * own + 0.06 * noise(len(key), ord(key[-1]), i)
        vals.append(round(60 * max(0.0, min(1.0, u)), 1))
    values[key] = vals
    # what stands in the bay: a bed (or a chair, a cot), facing the door
    if bed == "bed":
        S(box((cx, cy + d * 0.12), 1.0, 2.1, 0.55, z=0.25), "white", ed=0)
        S(box((cx, cy + d * 0.12 + 0.85), 1.0, 0.4, 0.3, z=0.8), {"c": "#cfe0ea"}, ed=0)
        S(box((cx + 0.95, cy + d * 0.3), 0.5, 0.5, 1.3, z=0.25), "aluminium", ed=0)        # monitor cart
    elif bed == "chair":
        S(box((cx, cy), 0.9, 1.6, 0.7, z=0.25), {"c": "#6f8fa6"}, ed=0)
        S(box((cx + 0.9, cy - 0.6), 0.8, 0.6, 0.75, z=0.25), "wood", ed=0)                  # desk
    elif bed == "cot":
        S(box((cx, cy + 0.3), 0.8, 1.4, 0.75, z=0.25), {"c": "#f3d9a6"}, ed=0)


# ---------------------------------------------------------------- the plan (x east, y north, metres)
X0, X1, Y0, Y1 = -30.0, 30.0, -10.0, 18.0
for i in range(4):
    bay(f"R{i + 1}", f"Resus bay {i + 1}", "Resus", -30 + 5 * i, 11, -25 + 5 * i, 18)
for i in range(4):
    bay(f"P{i + 1}", f"Paediatric bay {i + 1}", "Paediatrics", -10 + 4 * i, 11, -6 + 4 * i, 18, "cot")
for i in range(6):
    bay(f"O{i + 1}", f"Observation bed {i + 1}", "Observation", 6 + 4 * i, 11, 10 + 4 * i, 18)
for i in range(6):
    bay(f"M{i + 1:02d}", f"Majors cubicle {i + 1}", "Majors", -30 + 4 * i, 4, -26 + 4 * i, 10)
for i in range(6):
    bay(f"M{i + 7:02d}", f"Majors cubicle {i + 7}", "Majors", 6 + 4 * i, 4, 10 + 4 * i, 10)
for i in range(8):
    bay(f"N{i + 1}", f"Minors room {i + 1}", "Minors", -30 + 4 * i, -10, -26 + 4 * i, -3, "chair")
for i in range(3):
    bay(f"T{i + 1}", f"Triage room {i + 1}", "Triage", 3 + 3.5 * i, -10, 6.5 + 3.5 * i, -3, "chair")

# the department's own story (invented): resus bay 2 is out of use for a deep clean in the afternoon, majors are full in
# the evening, observation fills overnight; counter gaps are no data, never zero
for i in range(5, 9):
    values["R2"][i] = round(values["R2"][i] * 0.15, 1)
values["N3"][14] = None
values["O5"][20] = None
values["O5"][21] = None

# walls: an outer wall, partitions between bays (lower than the outer wall, so the cut-away reads), glazed fronts
WALL, PART = "plaster", {"c": "#eef0f2", "r": 0.8}
S(box((0, (Y0 + Y1) / 2), X1 - X0 + 8, Y1 - Y0 + 8, 0.1), {"c": "#d9d6cf", "r": 0.9}, fit=True, ed=0)     # floor slab
S(box((0, Y1 + 0.2), X1 - X0 + 0.4, 0.4, 3.2), WALL, iso={"h": 1.0})
S(box((X0 - 0.2, (Y0 + Y1) / 2), 0.4, Y1 - Y0, 3.2), WALL, iso={"h": 1.0})
S(box((X1 + 0.2, (Y0 + Y1) / 2 + 3), 0.4, Y1 - Y0 - 6, 3.2), WALL, iso={"h": 1.0})
S(box((-13, Y0 - 0.2), 34, 0.4, 3.2), WALL, iso={"h": 1.0})
for y0, y1, xs in ((11, 18, [-25, -20, -15, -10, -6, -2, 2, 6, 10, 14, 18, 22, 26]), (4, 10, [-26, -22, -18, -14, -10, 10, 14, 18, 22, 26]),
                   (-10, -3, [-26, -22, -18, -14, -10, -6, -2, 3, 6.5, 10, 13.5])):
    for x in xs:
        S(box((x, (y0 + y1) / 2), 0.15, y1 - y0, 2.3), PART, ed=0, iso={"h": 0.5})
for y in (11, 10, 4, -3):                                             # bay fronts: a low rail and a curtain line
    for x0, x1 in ((-30, -6), (6, 30)) if y in (10, 4) else ((-30, 30),) if y == 11 else ((-30, 13.5),):
        S(box(((x0 + x1) / 2, y), x1 - x0, 0.12, 0.9), {"c": "#9fc6d8", "o": 0.6}, ed=0, iso=False)
# the nurses' station in the middle, the corridor floor, the waiting room with rows of chairs
S(ext([(-5, 4.5), (5, 4.5), (5, 9.5), (-5, 9.5)], 1.1, z=0.1), "wood")
S(box((0, 7), 8.6, 3.6, 0.05, z=1.2), {"c": "#f4f1ea"}, ed=0)
S(box((0, 0.5), 60, 6.5, 0.04, z=0.1), {"c": "#c9d6dc", "r": 0.9}, ed=0)
for r in range(4):
    for c in range(7):
        S(box((16 + c * 1.8, -9 + r * 1.6), 1.2, 0.6, 0.45, z=0.1), {"c": "#4c7a9a"}, ed=0)
S(box((22, -10.2), 16, 0.3, 3.2), "glass", ed=1, iso={"h": 1.0})                       # glazed entrance front of the waiting room
S(box((22, -14), 18, 7, 0.35, z=3.6), "white", ed=1, iso=False)                  # entrance canopy
for x in (14, 30):
    S(box((x, -16.8), 0.3, 0.3, 3.6), "aluminium", ed=0)
# roof over everything: the Real view only
S(box((0, (Y0 + Y1) / 2), X1 - X0 + 0.8, Y1 - Y0 + 0.8, 0.5, z=3.2), "roof", mode="facade", iso=False)
# the ambulance bay and the road outside
S(box((-16, -17), 30, 14, 0.06), "asphalt", ed=0)
S(box((-16, -27), 40, 6, 0.05), "asphalt", ctx=True, ed=0)
for i in range(4):
    S(box((-27 + 7 * i, -14), 0.15, 8, 0.02, z=0.07), {"c": "#f2c230"}, ed=0)
S(box((-16, -11.4), 28, 4.5, 0.3, z=4.2), "white", ed=1, iso=False)               # ambulance canopy
for x in (-29.5, -2.5):
    S(box((x, -13.3), 0.3, 0.3, 4.2), "aluminium", ed=0)
S(box((-16, -10.2), 6, 0.3, 3.0), "glass", ed=1)                      # ambulance doors

AMB = {"c": "#f4f4f1", "c2": "#c62828", "c3": "#f2c230", "len": 6.6, "w": 2.3, "h": 2.8}
movers = [
    {**AMB, "cars": 1, "p": [-24, 0.05, -45, -24, 0.05, -12.5], "stop": 30.0, "v": 9, "dwell": 40, "cycle": 70, "t0": 0},
    {**AMB, "cars": 1, "p": [-10, 0.05, -45, -10, 0.05, -12.5], "stop": 30.0, "v": 9, "dwell": 50, "cycle": 85, "t0": 33},
]

SCENE = {
    "id": "hospital", "page": "Emergency", "table": "Ed", "prefix": "ed", "monogram": "ED",
    "title": "Emergency department · Bay occupancy",
    "subtitle": "37 bays in 3D · invented demo data, a generic department · no patient data",
    "theme": "frost", "layout": "center",
    "colors": {"bg": "#f6f3f4", "panel": "#ffffff", "line": "#e7dfe2", "grid": "#efe8eb", "accent": "#b3264f", "soft": "#f6e0e7",
               "flag": "#d97706"},
    "ramp": ["#fbe6ec", "#f2aec2", "#e06d92", "#b3264f", "#5e0f2c"],
    "metric": {"name": "Occupancy", "kind": "ratio", "fmt": "pct", "digits": 0, "good": "low"},
    "part_name": "bay", "part_plural": "bays", "group_name": "Area",
    "slots": {"name": "Hour", "plural": "hours", "labels": HOURS, "period": PER, "period_name": "Shift", "every": 4,
              "all_label": "All day", "all_note": "the hours in view"},
    "flag": {"op": ">", "value": 0.9, "text": "occupied over 90% of the time"},
    "parts": parts, "values": values,
    "static": static, "movers": movers,
    "camera": {"fitScale": 0.4, "elev": 0.9, "targetY": 1.2, "az": 0.32},
    "hero_title": "The department · bays",
}
