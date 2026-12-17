# -*- coding: utf-8 -*-
"""English platform-load dashboard of a central railway station, written into an existing PBIP as page `station`.
Reuses the stadium engine (gen_stadium.py) by swapping its geometry, data, palette and wording, and adds what the 3D
runtime can now do: moving trains, value pins on the busiest sectors and a day scrubber that replays the hours.

  python -I gen_station.py <folder holding X.pbip>        write tables, measures, page (run `node build.mjs` first)
  python -I gen_station.py --query <dir>                  DAX test queries of the shell (all / peak / one level / empty)

Shape: after Berlin Hauptbahnhof (public facts: two main levels that cross - an upper east-west level on a viaduct
about 10 m above the street, tracks 11-16, under a long glass barrel roof; a lower north-south level about 15 m below
the street, tracks 1-8; two office blocks that bridge the east-west hall). Approximate and simplified, from photos and
published descriptions, not drawings: platform lengths, spacing and heights are rounded.
Data: INVENTED - an average weekday, 05:00 to midnight; every seat, forecast, count, sale and incident number is
generated below (seeded). None of it is the railway's or the station's. The trains are decoration: they run a loop
and carry no data. No logos or marks."""
import math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script folder
import gen_demo
import gen_stadium as gs

P, quad, noise, area = gs.P, gs.quad, gs.noise, gs.area

# ---------------------------------------------------------------- palette: cool light ground, indigo load, rail red
INK, RAIL = "#3346a8", "#c8102e"
gs.BG, gs.PANEL, gs.LINE, gs.GRIDC = "#f1f3f7", "#ffffff", "#d9dee8", "#e6eaf1"
gs.TX, gs.TX2, gs.TX3 = "#141a2e", "#4a5470", "#6a738c"
gs.RED, gs.GOLD = INK, RAIL                      # accent, flag
gs.RAMP = ["#dbe5f6", "#a9c0e8", "#7193d6", "#4762b9", "#272d7c"]     # load factor, light (quiet) to deep indigo (crowded)
gs.NODATA = "#a4a9b4"
gs.UP, gs.DOWN = "#b42318", "#2f5fc2"
gs.COMP_COL = {"Peak": INK, "Daytime": "#9fb2d9", "Evening": "#6d6f8a"}
gs.TRACK, gs.GLOW, gs.BADGE_GLOW, gs.MODEBG, gs.ACCENT, gs.ON_ACCENT = "#e8ecf3", "rgba(51,70,168,.07)", "rgba(51,70,168,.25)", "rgba(255,255,255,.94)", INK, "#ffffff"
gs.ICON_SOFT = "rgba(51,70,168,.10)"
gs.KPI_ICON = {"Average attendance": "people", "Occupancy": "chart", "No-show rate": "alert", "Spend per head": "money",
               "Matchdays in view": "clock", "Scan coverage": "check"}
gs.PAGE_ID, gs.PAGE_NAME, gs.VPFX, gs.MONO = "station", "Station", "st", "HBF"
gs.VENUE, gs.SEASON = "Berlin Hauptbahnhof", "Average weekday"

# ---------------------------------------------------------------- geometry (x east, y north, z up; metres)
UP_Z, PL_H = 23.4, 1.0            # upper platforms stand on the viaduct; lower ones on the floor of the trough
STREET = 14.0
UP_Y = (-18.0, 0.0, 18.0)          # upper island platforms 11/12, 13/14, 15/16 (east-west)
LO_X = (-27.0, -9.0, 9.0, 27.0)    # lower island platforms 1/2, 3/4, 5/6, 7/8 (north-south)
HALF, SECT, ISL = 140.0, "ABCDE", 4.6   # platform half length, sectors, island half width
TRAIN_LEN = 300.0                  # how far beyond a platform end the tracks run in view


def plat_up(i):
    return f"{11 + 2 * i}/{12 + 2 * i}"


def plat_lo(i):
    return f"{1 + 2 * i}/{2 + 2 * i}"


BLOCKS = []      # (key, label, platform, level, footprint, z, h, rake, seats offered per hour)
SEATS = {"Upper": (2100, 2100, 3000), "Lower": (1500, 1800, 1800, 1500)}   # per platform per hour, all sectors
for i, y0 in enumerate(UP_Y):
    for j, sc in enumerate(SECT):
        x0, x1 = -HALF + j * 2 * HALF / 5 + 0.6, -HALF + (j + 1) * 2 * HALF / 5 - 0.6
        fp = [(x0, y0 - ISL), (x1, y0 - ISL), (x1, y0 + ISL), (x0, y0 + ISL)]
        key = f"{11 + 2 * i}-{12 + 2 * i}{sc}"
        BLOCKS.append([key, f"Platform {plat_up(i)} · sector {sc}", f"Platform {plat_up(i)}", "Upper",
                       " ".join(f"{x:.1f},{y:.1f}" for x, y in fp), UP_Z, PL_H, "", SEATS["Upper"][i] // 5])
for i, x0 in enumerate(LO_X):
    for j, sc in enumerate(SECT):
        y0, y1 = HALF - (j + 1) * 2 * HALF / 5 + 0.6, HALF - j * 2 * HALF / 5 - 0.6     # sector A at the north end
        fp = [(x0 - ISL, y0), (x0 + ISL, y0), (x0 + ISL, y1), (x0 - ISL, y1)]
        key = f"{1 + 2 * i}-{2 + 2 * i}{sc}"
        BLOCKS.append([key, f"Platform {plat_lo(i)} · sector {sc}", f"Platform {plat_lo(i)}", "Lower",
                       " ".join(f"{x:.1f},{y:.1f}" for x, y in fp), 0.0, PL_H, "", SEATS["Lower"][i] // 5])
gs.TOTAL_SEATS = sum(b[8] for b in BLOCKS)

# ---------------------------------------------------------------- data: an average weekday, 20 hourly slots
HOURS = list(range(5, 25))                      # 05:00 ... 24:00 (shown 00:00)
LAB = lambda h: f"{h % 24:02d}:00"
PERIOD = lambda h: "Peak" if h in (7, 8, 9, 16, 17, 18) else ("Evening" if h >= 21 else "Daytime")
MATCHES = [(m, LAB(h), PERIOD(h)) for m, h in enumerate(HOURS, 1)]
DEMAND = {5: .22, 6: .48, 7: .92, 8: 1.0, 9: .74, 10: .52, 11: .5, 12: .56, 13: .55, 14: .56, 15: .66, 16: .9, 17: .98,
          18: .86, 19: .62, 20: .48, 21: .38, 22: .3, 23: .22, 24: .14}
PLAT_K = {"Platform 11/12": .80, "Platform 13/14": .86, "Platform 15/16": 1.05,                 # 15/16: the city line
          "Platform 1/2": .70, "Platform 3/4": .82, "Platform 5/6": .78, "Platform 7/8": .64}
SECT_K = {"A": .78, "B": .98, "C": 1.16, "D": 1.04, "E": .80}                                   # stairs and lifts at the middle
UNDER = {"7-8E"}                       # the exception: counts run well under the forecast (works narrow the platform end)
GAPS = {("3-4B", 6), ("13-14E", 15)}  # passenger-counter faults: no count (grey, never zero)
RETAIL = {"Upper": 2.3, "Lower": 1.9}
ROWS = []
for key, _, plat, lvl, _, _, _, _, seats in BLOCKS:
    sc = key[-1]
    for m, ml, per in MATCHES:
        h = HOURS[m - 1]
        load = DEMAND[h] * PLAT_K[plat] * SECT_K[sc] * (1 + 0.05 * noise(m, len(key), ord(sc), ord(key[0])))
        fc = int(round(seats * load))
        under = 0.24 if key in UNDER and 8 <= h <= 20 else 0.02
        cnt = int(round(fc * (1 - under + 0.03 * noise(m, ord(sc), ord(key[1]), 3))))
        spend = RETAIL[lvl] * (1.25 if per == "Evening" else 1) * (1 + 0.08 * noise(m, ord(sc), 7))
        inc = max(0, int(round(-0.6 + 1.2 * noise(m, ord(sc), ord(key[0]), 11) + (0.8 if per == "Peak" else 0))))
        ROWS.append((key, plat, lvl, seats, m, ml, per, fc, None if (key, m) in GAPS else cnt, round(cnt * spend, 2), inc))
gs.BLOCKS, gs.ROWS, gs.MATCHES = BLOCKS, ROWS, MATCHES
gs.NM = len(MATCHES)
gs.TICK = lambda m: LAB(HOURS[m - 1]) if m % 4 == 1 else ""
gs.BAR_LABEL = 'FORMAT ( MOD ( [Value] + 4, 24 ), "00" ) & ":00"'
gs.GROUPS = [(f"Platform {plat_up(i)}", "Upper") for i in range(3)] + [(f"Platform {plat_lo(i)}", "Lower") for i in range(4)]
gs.SHORT = {p: p.replace("Platform ", "Pl ") for p, _ in gs.GROUPS}
gs.MIX = (gs.M, gs.BODY_Y, gs.COLW, 52 + 38 * len(gs.GROUPS) + 12)          # seven platforms, all visible
gs.RANK = (gs.M, gs.MIX[1] + gs.MIX[3] + gs.G, gs.COLW, 1080 - gs.M - (gs.MIX[1] + gs.MIX[3] + gs.G))
gs.RANK_N = (gs.RANK[3] - 64) // 28

# the 3D rows also carry the whole day (data-q: load per hour, filters on hour and period ignored so the scrubber can
# replay the day) and a short pin label (data-l)
SERIES = """
        & "' data-l='" & SELECTEDVALUE ( StadiumBlock[Block] )
        & "' data-q='" & CONCATENATEX ( GENERATESERIES ( 1, {nm}, 1 ),
            VAR _m = [Value]
            VAR _o = CALCULATE ( {occ}, TREATAS ( {{ _k }}, BlockMatch[Block] ), BlockMatch[Match] = _m,
                REMOVEFILTERS ( BlockMatch[Competition] ), REMOVEFILTERS ( BlockMatch[Matchday] ) )
            RETURN IF ( ISBLANK ( _o ), "", FORMAT ( _o, "0.###", "en-US" ) ), ",", [Value], ASC )""".format(nm=gs.NM, occ=gs.OCC)
gs.ROW_DAX = gs.ROW_DAX.replace("""
        & "' data-x='" """, SERIES + """
        & "' data-x='" """, 1)
assert "data-q" in gs.ROW_DAX


# ---------------------------------------------------------------- static structure
def box(x0, y0, z0, x1, y1, z1, faces="tnsewb"):
    t = []
    if "t" in faces: quad(t, P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1))
    if "b" in faces: quad(t, P(x0, y0, z0), P(x0, y1, z0), P(x1, y1, z0), P(x1, y0, z0))
    if "s" in faces: quad(t, P(x0, y0, z0), P(x1, y0, z0), P(x1, y0, z1), P(x0, y0, z1))
    if "n" in faces: quad(t, P(x1, y1, z0), P(x0, y1, z0), P(x0, y1, z1), P(x1, y1, z1))
    if "w" in faces: quad(t, P(x0, y1, z0), P(x0, y0, z0), P(x0, y0, z1), P(x0, y1, z1))
    if "e" in faces: quad(t, P(x1, y0, z0), P(x1, y1, z0), P(x1, y1, z1), P(x1, y0, z1))
    return t


TROUGH = (-42.0, -150.0, 42.0, 150.0)            # the cut that holds the lower level
DECK_Y = 31.0                                    # half width of the viaduct
EXT = HALF + TRAIN_LEN


def street():
    """street level around the trough: four slabs, so the lower tracks run into tunnels at the trough's ends"""
    x0, y0, x1, y1 = TROUGH
    t = []
    for a in ((-EXT, -EXT, x0, EXT), (x1, -EXT, EXT, EXT), (x0, -EXT, x1, y0), (x0, y1, x1, EXT)):
        t += box(a[0], a[1], STREET - 0.6, a[2], a[3], STREET, "t")
    return t


def trough_walls():
    x0, y0, x1, y1 = TROUGH
    return box(x0, y0, 0, x0 + 0.01, y1, STREET, "e") + box(x0, y0, 0, x1, y0 + 0.01, STREET, "n")   # the two far walls


def viaduct():
    t = []
    for xa, xb in ((-EXT, TROUGH[0]), (TROUGH[2], EXT)):                                   # the deck outside the trough
        t += box(xa, -DECK_Y, UP_Z - 1.6, xb, DECK_Y, UP_Z - 0.2, "tsnb")
    for y0 in UP_Y:                                                                       # track beds across the trough
        for yy in (y0 - 7, y0 + 7):
            t += box(TROUGH[0], yy - 2.2, UP_Z - 1.4, TROUGH[2], yy + 2.2, UP_Z - 0.2, "tsnb")
    for xa in [x for x in range(-420, 430, 30) if abs(x) > 48]:                             # piers down to the street
        for ya in (-DECK_Y + 4, DECK_Y - 4):
            t += box(xa - 1.6, ya - 1.6, STREET, xa + 1.6, ya + 1.6, UP_Z - 1.6, "snwe")
    return t


def rails():
    s = []
    for y0 in UP_Y:
        for yy in (y0 - 7, y0 + 7):
            for g in (-0.72, 0.72):
                s += P(-EXT, yy + g, UP_Z - 0.15) + P(EXT, yy + g, UP_Z - 0.15)
    for x0 in LO_X:
        for xx in (x0 - 7, x0 + 7):
            for g in (-0.72, 0.72):
                s += P(xx + g, TROUGH[1], 0.06) + P(xx + g, TROUGH[3], 0.06)
    return s


ROOF_R, ROOF_X = 34.0, 160.0


def roof_lines():
    """the east-west glass barrel: arched ribs and purlins; the far half is drawn, the near half left open"""
    s, n = [], 18
    arc = lambda a: (ROOF_R * math.cos(a), UP_Z + 1.0 + 0.55 * ROOF_R * math.sin(a))
    for k in range(-16, 17):
        x = k * ROOF_X / 16
        for i in range(n):
            a0, a1 = math.pi * i / n, math.pi * (i + 1) / n
            (y0, z0), (y1, z1) = arc(a0), arc(a1)
            s += P(x, -y0, z0) + P(x, -y1, z1)
    for i in range(0, n + 1, 2):
        y, z = arc(math.pi * i / n)
        s += P(-ROOF_X, -y, z) + P(ROOF_X, -y, z)
    return s


def lower_roof_lines():
    """the north-south hall's flat glass roof at street level over the middle of the trough"""
    s = []
    for k in range(-10, 11):
        y = k * 6.0
        s += P(TROUGH[0], y, STREET + 6) + P(TROUGH[2], y, STREET + 6)
    for x in (TROUGH[0], -14, 14, TROUGH[2]):
        s += P(x, -60, STREET + 6) + P(x, 60, STREET + 6)
    return s


def bridges():
    """the two office blocks that bridge the east-west hall (legs on either side, a bridge over the roof)"""
    t = []
    for xa, xb in ((50.0, 70.0), (-70.0, -50.0)):
        t += box(xa, -86, STREET, xb, -40, 60)
        t += box(xa, 40, STREET, xb, 86, 60)
        t += box(xa, -40, 46, xb, 40, 60, "tbwe")
    return t


def static_layers():
    lines = [{"s": rails(), "c": "#8a93a6", "o": 0.55},
             {"s": roof_lines(), "c": "#7f8aa3", "o": 0.4},
             {"s": lower_roof_lines(), "c": "#8f99ad", "o": 0.3}]
    solids = [{"t": street(), "c": "#eceff4", "r": 0.95},
              {"t": box(TROUGH[0], TROUGH[1], 0.0, TROUGH[2], TROUGH[3], 0.02, "t"), "c": "#d5dae3", "r": 0.95},
              {"t": trough_walls(), "c": "#c3c9d4", "o": 0.75, "r": 0.9},
              {"t": viaduct(), "c": "#cfd4dd", "r": 0.85},
              {"t": bridges(), "c": "#b9c7d6", "o": 0.42, "r": 0.2, "m": 0.3, "f": 1}]
    return lines, solids


gs.static_layers = static_layers


# ---------------------------------------------------------------- trains (decoration: a loop, no data)
ICE = {"c": "#f4f4f1", "c2": "#27303d", "c3": RAIL, "len": 25.0, "w": 2.9, "h": 3.9}
RE = {"c": "#d3122c", "c2": "#2b2f3a", "c3": "#f4f4f1", "len": 26.0, "w": 2.8, "h": 4.3}
SB = {"c": "#9b1d26", "c2": "#2b2f3a", "c3": "#e2a33a", "len": 18.3, "w": 3.0, "h": 3.6}


def train(kind, cars, path, cycle, t0, dwell=22, v=24):
    L = sum(math.dist(path[i], path[i + 1]) for i in range(len(path) - 1))
    tl = cars * (kind["len"] + 0.8)
    return {**kind, "cars": cars, "p": [round(c, 2) for pt in path for c in P(*pt)], "stop": round(L / 2 + tl / 2, 1),
            "cycle": cycle, "t0": t0, "dwell": dwell, "v": v}


def movers():
    out = []
    up = [(UP_Y[0] - 7, +1, ICE, 7), (UP_Y[0] + 7, -1, RE, 5), (UP_Y[1] - 7, +1, ICE, 8), (UP_Y[1] + 7, -1, ICE, 7),
          (UP_Y[2] - 7, +1, SB, 4), (UP_Y[2] + 7, -1, SB, 4)]
    for k, (y, d, kind, cars) in enumerate(up):
        a, b = (-EXT, y, UP_Z - 0.15), (EXT, y, UP_Z - 0.15)
        out.append(train(kind, cars, [a, b] if d > 0 else [b, a], 70 + 9 * k, 13 * k + 4, v=26 if kind is SB else 24))
    lo = [(LO_X[0] - 7, +1, ICE, 7), (LO_X[1] + 7, -1, RE, 5), (LO_X[2] - 7, +1, ICE, 8), (LO_X[3] + 7, -1, RE, 4)]
    for k, (x, d, kind, cars) in enumerate(lo):
        a, b = (x, -EXT, 0.06), (x, EXT, 0.06)
        out.append(train(kind, cars, [a, b] if d > 0 else [b, a], 82 + 11 * k, 21 * k + 30))
    return out


gs.badge = lambda: (f"<div class='mk' style='width:54px;height:54px;border-radius:14px;background-color:{INK};"
                    "color:#ffffff;font:800 15px Segoe UI,sans-serif;display:flex;align-items:center;justify-content:center;letter-spacing:.5px'>HBF</div>")
gs.CFG = {**gs.CFG,
          "title": "Load factor", "unit": "of seats", "noData": "No passenger count",
          "ramp": gs.RAMP, "noDataColor": gs.NODATA, "bg": gs.BG, "fogColor": gs.BG, "fogNear": 2.2, "fogFar": 3.4,
          "shadowOpacity": 0.1, "edge": "#ffffff", "edgeOpacity": 0.6, "ghostColor": "#8f9ab2", "ghostOpacity": 0.14,
          "ghostEdgeOpacity": 0.3, "flagEdge": RAIL, "glass": "#c9d1de", "glassRough": 0.9, "glassMetal": 0,
          "modes": [{"id": "energy", "label": "Load"}, {"id": "facade", "label": "Station"}, {"id": "photo", "label": "Photo"}], "mode": "energy",
          "plate": gen_demo.plate("berlin", width=1100, quality=72, pos="50% 45%"),
          "fitScale": 0.47, "elev": 0.62, "targetY": 0.1, "sun": 1.3, "hemi": 1.2,
          "tipBg": "rgba(255,255,255,.97)", "tipText": gs.TX,
          "movers": movers(),
          "pins": {"n": 3, "order": "desc"}, "pinFmt": "pct",
          "timeline": {"labels": [LAB(h) for h in HOURS], "allLabel": "All day", "allNote": "the hours in view",
                       "meanLabel": "mean load", "max": 1.15, "every": 4, "step": 1100}}
TL_CSS = (".ts-pins{position:absolute;inset:0;pointer-events:none}"
          ".ts-pin{position:absolute;left:0;top:0;translate:-50% calc(-100% - 10px);display:flex;align-items:center;gap:7px;padding:5px 10px 5px 8px;"
          f"background:rgba(255,255,255,.95);border:1px solid {gs.LINE};border-radius:999px;box-shadow:0 6px 18px rgba(20,26,46,.14);"
          f"font:600 13px 'Segoe UI',sans-serif;color:{gs.TX};white-space:nowrap}}"
          f".ts-pin::after{{content:'';position:absolute;left:50%;top:100%;width:1px;height:calc(9px + var(--lift,0px));background:{gs.TX3}}}"
          f".ts-pin i{{width:9px;height:9px;border-radius:50%;border:1px solid rgba(0,0,0,.15)}}.ts-pin span{{color:{gs.TX2};font-weight:400}}"
          ".ts-tl{position:absolute;top:8px;right:18px;width:560px;height:62px;display:flex;align-items:center;gap:12px;padding:6px 10px;"
          f"background:rgba(255,255,255,.94);border:1px solid {gs.LINE};border-radius:12px;font-family:'Segoe UI',sans-serif;color:{gs.TX}}}"
          f".ts-play{{width:36px;height:36px;border-radius:10px;border:0;background:{INK};color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer;flex:none}}"
          f".ts-now{{width:96px;flex:none}}.ts-now b{{display:block;font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}}.ts-now small{{font-size:12px;color:{gs.TX2};white-space:nowrap}}"
          ".ts-strip{flex:1;height:46px;display:flex;align-items:flex-end;gap:2px;cursor:pointer;touch-action:none}"
          ".ts-strip i{flex:1;height:30px;position:relative;display:flex;align-items:flex-end;border-radius:2px}"
          ".ts-strip i u{display:block;width:100%;border-radius:2px}"
          f".ts-strip i.on{{outline:2px solid {gs.TX};outline-offset:1px}}"
          f".ts-strip em{{position:absolute;top:32px;left:0;font:400 11px 'Segoe UI',sans-serif;font-style:normal;color:{gs.TX2};white-space:nowrap}}"
          f".ts-all{{flex:none;font:600 13px 'Segoe UI',sans-serif;border:1px solid {gs.LINE};background:#fff;color:{gs.TX2};border-radius:8px;padding:6px 10px;cursor:pointer}}"
          f".ts-all[aria-pressed=true]{{background:{INK};border-color:{INK};color:#fff}}")
_body = gs.body_template
gs.body_template = lambda: _body().replace("</style>", TL_CSS + "</style>", 1)

# ---------------------------------------------------------------- wording and names (model and shell only)
gs.REPL = [("StadiumBlock", "PlatformSector"), ("BlockMatch", "SectorHour"), ("Stadium Shell", "Station Shell"), ("Block Row", "Sector Row"),
           ("Matchday operations", "Platform load"), ("Matchdays in view", "Hours in view"), ("Average attendance", "Boardings"),
           ("No-show rate", "Under forecast"), ("Spend per head", "Retail per passenger"), ("Scan coverage", "Counter coverage"),
           (">Occupancy<", ">Load factor<"), ("Season Average weekday", "Average weekday"),
           (f"{len(gs.BLOCKS) if False else 76} seating blocks in 3D", f"{len(BLOCKS)} platform sectors in 3D"),
           ("shape after the real stadium", "shape after the real station · trains are a loop, not data"),
           ("The stadium · seating blocks", "The station · platform sectors"), ("Occupancy view", "Load view"),
           ("Attendance by matchday", "Boardings by hour"), ("dashed line = capacity", "dashed line = seats offered"),
           ("Occupancy · stand, tier, matchday", "Load factor · platform, level, hour"),
           ("Occupancy by stand", "Load by platform"), ("attendance per match", "boardings per hour"), (" / match", " / h"),
           ("Emptiest blocks", "Quietest sectors"), ("occupancy in view", "load in view"), ("No blocks in view", "No sectors in view"),
           ("No matches in view", "No hours in view"), ("blocks with scanner gaps", "sectors with counter gaps"), ("scan gaps", "counter gaps"),
           ("no scan data", "no count"), ("no-show &gt; 10%", "under forecast &gt; 10%"),
           ("tickets sold but not scanned in · flag rule: no-show above 10%", "counted boardings under the forecast · flag rule: more than 10% under"),
           ("has no turnstile scan for", "has no passenger count for"), ("occupancy uses matches with scans", "load uses the hours with counts"),
           ("rule: no-show above 10% on a block", "rule: counts more than 10% under the forecast"), (" no-show ", " under forecast by "),
           ("Block ", "Sector "), ("All competitions", "All periods"), ("All tiers", "All levels"), ('" tier"', '" level"'),
           (">Tier<", ">Level<"), (">Competition<", ">Period<"),
           ("Season £", "Day €"), ("£", "€"), ("food, drink, retail", "station shops"), ("vs season", "vs whole day"),
           ("sold, not scanned", "forecast vs counted"), ("per match", "per hour"), ("seats in view", "seats offered / h"),
           (" a head", " per passenger"), (" occupied", " load"), (" seats · sold ", " seats / h · forecast "), (" · no-show ", " · under forecast "),
           # the model's own names
           ("Matchday", "Hour"), ("Competition", "Period"), ("Stand", "Platform"), ("Tier", "Level"), ("SalesGBP", "RetailEUR"),
           ("Scanned", "Counted"), ("Sold", "Forecast"), ("[Match]", "[Slot]"), ('"Match"', '"Slot"'), ("column Match\n", "column Slot\n"),
           ("sortByColumn: Match", "sortByColumn: Slot"), ("[Block]", "[Sector]"), ('"Block"', '"Sector"'), ("column Block\n", "column Sector\n"),
           ("/Match", "/Slot"), ("/Block", "/Sector"), ("Block", "Sector")]
gs.QV = {"all": None, "comp": 'BlockMatch[Competition] = "Peak"', "tier": 'BlockMatch[Tier] = "Lower"', "empty": 'BlockMatch[Block] = "none"'}
_tag = gen_demo.tag
gen_demo.tag = gs.tag = lambda name: _tag(gs.sub(name))   # own lineage tags, never the stadium's

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        gs.query(sys.argv[2])
    else:
        gs.main(sys.argv[1] if len(sys.argv) > 1 else ".")
