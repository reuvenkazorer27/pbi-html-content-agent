# -*- coding: utf-8 -*-
"""An airport's arrivals side: a terminal with two piers of arrival stands, the apron, a parallel taxiway and the
landing runway behind. Metric: average arrival delay in minutes (on-block time against schedule), per stand per hour,
06:00 to 23:00. INVENTED demo data (seeded), a generic airport, not a real one; shapes are approximate. The aircraft
- parked at stands, landing, taxiing - are decoration and carry no data. Generic aircraft with no airline livery."""
import math
from scene import box, cyl, ext, tube, rect, noise

HOURS = [f"{h:02d}:00" for h in range(6, 24)]
PER = ["Morning wave" if h < 11 else ("Midday" if h < 16 else ("Evening wave" if h < 21 else "Late")) for h in range(6, 24)]
WAVE = [0.6, 1.0, 1.45, 1.6, 1.3, 0.9, 0.8, 0.85, 0.8, 0.9, 1.15, 1.45, 1.7, 1.75, 1.5, 1.1, 0.9, 0.8]   # how busy the hour is

PIERS = {"A": -110.0, "B": 110.0}
PIER_W, PIER_L, TERM_Y = 24.0, 300.0, 0.0
STAND_DY, STAND_W, STAND_D = 46.0, 64.0, 42.0
parts, values, movers, static = [], {}, [], []


def S(g, m, **k):
    static.append({"g": g, "m": m, **k})


GENERIC = [("#f3f4f6", "#4d6078"), ("#f3f4f6", "#2f7c86"), ("#eef0f2", "#7a8694"), ("#f3f4f6", "#8a5a44")]   # body, fin: no livery
for pier, px in PIERS.items():
    for side, sx in (("west", -1), ("east", 1)):
        for k in range(6):
            n = k + 1 + (0 if side == "west" else 6)
            key = f"{pier}{n}"
            cx = px + sx * (PIER_W / 2 + STAND_W / 2 + 2)
            cy = TERM_Y - 50 - k * STAND_DY
            parts.append({"k": key, "n": f"Stand {key} · Pier {pier} {side}", "l": key, "grp": f"Pier {pier} {side}", "kind": "Contact stand",
                          "g": {**box((cx, cy), STAND_W, STAND_D, 0.25, z=0.05), "m": "paving"}, "cap": 1})
            base = 5.5 + (2.5 if pier == "B" else 0) + 1.8 * noise(ord(pier), n, 1)
            vals = []
            for i, w in enumerate(WAVE):
                v = base * w + 1.6 * noise(ord(pier), n, i)
                if key == "B9" and i >= 10:
                    v += 11 + 2 * noise(i)                                 # a ground-handling crew short on the evening wave
                if key == "A4" and 2 <= i <= 4:
                    v += 9                                               # a jet bridge out of service in the morning
                vals.append(round(max(0.0, v), 1))
            values[key] = vals
            # stand markings: a lead-in line and a stop bar; a jet bridge from the pier
            S(tube([(cx - sx * 34, cy, 0.32), (cx + sx * 26, cy, 0.32)], 0.18), {"c": "#f2c230"}, iso=False)
            S(box((cx + sx * 24, cy), 0.6, 10, 0.05, z=0.3), {"c": "#f2c230"}, ed=0, iso=False)
            S(box((px + sx * (PIER_W / 2 + 9), cy + 6), 18, 3.2, 3.0, z=4.0), "aluminium", ed=0)
            S(box((px + sx * (PIER_W / 2 + 16), cy + 6), 1.0, 1.0, 4.0), "darkSteel", ed=0)
            if (n + ord(pier)) % 3 != 0:                                  # most stands hold an aircraft, nose to the pier
                body, fin = GENERIC[(n + ord(pier)) % 4]
                a, b = (cx - sx * 40, 1.7, cy), (cx + sx * 40, 1.7, cy)
                movers.append({"shape": "plane", "parked": True, "c": body, "c2": fin, "c3": "#9aa3ad", "len": 38.0, "w": 34.0, "h": 4.0,
                               "cars": 1, "p": [*a, *b], "stop": 40 + 19.0, "v": 10, "cycle": 999, "t0": 0})

# ---------------------------------------------------------------- terminal, piers, apron, taxiway, runway
S(box((0, -140), 520, 360, 0.05), "paving", ed=0, fit=True)                                 # the apron
S(box((0, 35), 520, 70, 0.05), {"c": "#59606a"}, ctx=True, ed=0)                          # landside road
S(box((0, -820), 3400, 680, 0.04, z=-0.1), "grass", ctx=True, ed=0)                         # the airfield
S(box((0, 24), 300, 40, 18), "glassDark", ed=1)                                            # terminal hall
S(box((0, 24), 306, 46, 1.4, z=18), "roof", ed=1)
for x in (-150, 150):
    S(box((x, 24), 4, 40, 18), "concrete", ed=0)
for pier, px in PIERS.items():
    S(box((px, TERM_Y - PIER_L / 2), PIER_W, PIER_L, 9), "glass", ed=1)
    S(box((px, TERM_Y - PIER_L / 2), PIER_W + 2, PIER_L + 2, 1.0, z=9), "roof", ed=1)
    for k in range(13):
        S(box((px, TERM_Y - k * 25), PIER_W + 0.4, 0.5, 9), "darkSteel", ed=0)
S(box((0, -360), 900, 23, 0.06), {"c": "#3d434b"}, ctx=True, ed=0)                         # taxiway
S(box((0, -360), 900, 0.5, 0.02, z=0.07), {"c": "#f2c230"}, ctx=True, ed=0, iso=False)
RWY_Y = -470.0
S(box((0, RWY_Y), 3400, 45, 0.08), {"c": "#2f343b"}, ctx=True, ed=0)                        # runway
for k in range(-40, 41):
    S(box((k * 40, RWY_Y), 22, 0.9, 0.02, z=0.09), "white", ctx=True, ed=0, iso=False)       # centreline
for k in range(6):                                                                        # touchdown zone bars
    for sy in (-1, 1):
        S(box((620 - k * 60, RWY_Y + sy * 9), 30, 3.0, 0.02, z=0.09), "white", ctx=True, ed=0, iso=False)
for x0 in (-240, 240):                                                                    # connecting taxiways
    S(box((x0, -415), 23, 110, 0.06), {"c": "#3d434b"}, ctx=True, ed=0)
S(box((260, 30), 14, 14, 48), "concrete", ctx=True)                                       # control tower
S(cyl((260, 30), 11, 7, z=48, n=24), "glassDark", ctx=True)

# ---------------------------------------------------------------- landings and taxiing (decoration)
def landing(t0, body, fin):
    pts = [(2600, 120, RWY_Y), (700, 1.7, RWY_Y), (-120, 1.7, RWY_Y), (-215, 1.7, RWY_Y + 25), (-240, 1.7, -400), (-240, 1.7, -365),
           (-200, 1.7, -360), (260, 1.7, -360)]
    L = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    stop = sum(math.dist(a, b) for a, b in zip(pts[:3], pts[1:3]))          # stopped at the end of the roll-out
    return {"shape": "plane", "c": body, "c2": fin, "c3": "#9aa3ad", "len": 38.0, "w": 34.0, "h": 4.0, "cars": 1,
            "p": [c for p in pts for c in (p[0], p[1], p[2])], "stop": round(stop, 1), "v": 85, "dwell": 3, "cycle": 75, "t0": t0}


movers += [landing(0, "#f3f4f6", "#4d6078"), landing(25, "#eef0f2", "#2f7c86"), landing(50, "#f3f4f6", "#8a5a44")]

SCENE = {
    "id": "airport", "page": "Arrivals", "table": "Arr", "prefix": "ar", "monogram": "ARR",
    "title": "Airport · Arrival delay by stand",
    "subtitle": "24 contact stands in 3D · invented demo data, a generic airport · aircraft are decoration",
    "theme": "ink", "layout": "center",
    "ramp": ["#28485a", "#3f7f86", "#d9b04e", "#eb7a3c", "#f0453a"],
    "metric": {"name": "Arrival delay", "kind": "mean", "fmt": "num", "digits": 1, "unit": "min", "good": "low"},
    "part_name": "stand", "part_plural": "stands", "group_name": "Pier",
    "slots": {"name": "Hour", "plural": "hours", "labels": HOURS, "period": PER, "period_name": "Wave", "every": 3,
              "all_label": "All day", "all_note": "the hours in view"},
    "flag": {"op": ">", "value": 10, "text": "average delay over 10 minutes"},
    "parts": parts, "values": values,
    "static": static, "movers": movers,
    "camera": {"fitScale": 0.46, "elev": 0.62, "targetY": 0.9, "az": 0.45, "fogNear": 2.6, "fogFar": 6.5},
    "hero_title": "Arrivals · contact stands",
}
