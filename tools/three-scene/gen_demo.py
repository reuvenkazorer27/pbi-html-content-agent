# -*- coding: utf-8 -*-
"""Writes the three-scene spike into an existing PBIP: two calculated tables (geometry and metrics, joined by key in
DAX, not by a relationship), the row/legend/ranking measures, and a page with the 3D visual (HTML Content *Regular*),
a slicer and a ranked HTML table that share one color scale.

  python -I gen_demo.py <folder holding X.pbip>      (run `npm run build` first: it reads dist/*.js)

Synthetic data: 12 invented buildings on a local metre grid. Nothing here is real.
Safe to re-run: it rewrites only the files it owns (tables Geo/Facts, page ts3d)."""
import json, os, sys, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
REGULAR = "htmlContent443BE3AD55E043BF878BED274D3A6855"
VC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.4.0/schema.json"
PAGE_ID = "ts3d"
NS = "pbi-html-three-scene-spike"

# one source of truth for the color scale: the runtime (scene), the shell (legend, distribution, ranking) read these
# design language: Instrument HUD (skills/motion-design-dashboards #1) - pale technical ground, blueprint grid,
# ink hairlines, numeric readouts; the 3D model is the one hero data device
RAMP = ["#f3dd8e", "#f2b25c", "#e9783a", "#cc4129", "#7e1f2c"]
NODATA = "#a2abb5"
INK, INK2, INK3 = "#13212d", "#4a5a68", "#66727d"
GROUND, PANEL, LINE, GRIDC = "#e8edf1", "#f8fafb", "#c4ced7", "#d6dee5"
GOOD, BAD = "#0d7377", "#b3261e"
CFG = {
    "dir": "rtl", "title": "Site EUI", "unit": "kBtu/ft²",
    "noData": "אין נתון", "filtered": "מחוץ לסינון", "upTo": "עד", "andUp": "ומעלה", "heightLabel": "גובה", "heightUnit": "מ׳",
    "ramp": RAMP, "noDataColor": NODATA, "debug": False, "legend": False,
    "bg": "#eef2f5", "ground": "#eef2f5", "grid": "#c9d3dc", "edge": INK, "edgeOpacity": 0.38,
    "ghostColor": "#ffffff", "ghostOpacity": 0.28, "ghostEdgeOpacity": 0.32, "toneMap": False, "sun": 1.55, "hemi": 1.35,
    "tipBg": "rgba(248,250,251,.97)", "tipText": INK,
}

# layout on the 1920x1080 design canvas, used twice: to draw the shell and to place the native visuals on top of it
M = 24
HEADER = (M, M, 1872, 76)
KPI_Y, KPI_H, KPI_N, GAP = 116, 132, 5, 16
BODY_Y = KPI_Y + KPI_H + GAP                                  # 264
SIDE_W = 548
SIDE_X = 1920 - M - SIDE_W                                    # right column (RTL start)
HERO = (M, BODY_Y, SIDE_X - GAP - M, 1080 - M - BODY_Y)       # x, y, w, h
HERO_HEAD = 60
SCENE = (HERO[0] + 1, HERO[1] + HERO_HEAD, HERO[2] - 2, HERO[3] - HERO_HEAD - 1)
FILT = (SIDE_X, BODY_Y, SIDE_W, 84)
SLOT = (SIDE_X + 20, BODY_Y + 30, 300, 40)                     # native slicer sits here
DIST = (SIDE_X, FILT[1] + FILT[3] + GAP, SIDE_W, 250)
RANK = (SIDE_X, DIST[1] + DIST[3] + GAP, SIDE_W, 1080 - M - (DIST[1] + DIST[3] + GAP))

# (BIN, name, zone, footprint in metres (x,y ...), height m, Site EUI or None = not reported)
def rect(x, y, w, d):
    return [(x, y), (x + w, y), (x + w, y + d), (x, y + d)]

LOT, ST = 34, 14
def lot(c, r):
    return c * (LOT + ST), r * (LOT + ST)

B = []
specs = [
    # c, r, shape, h, eui, zone
    (0, 0, "rect", 62, 71.4, "צפון"), (1, 0, "L", 148, 96.2, "צפון"), (2, 0, "rect", 96, None, "צפון"),
    (0, 1, "tower", 241, 118.5, "מרכז"), (1, 1, "notch", 184, 84.0, "מרכז"), (2, 1, "tower", 305, 132.7, "מרכז"),
    (0, 2, "L", 118, 65.3, "מרכז"), (1, 2, "rect", 77, 102.9, "דרום"), (2, 2, "notch", 212, None, "דרום"),
    (0, 3, "rect", 54, 58.8, "דרום"), (1, 3, "tower", 268, 144.1, "דרום"), (2, 3, "L", 133, 89.6, "דרום"),
]
for i, (c, r, shape, h, eui, zone) in enumerate(specs):
    x, y = lot(c, r)
    if shape == "rect":
        fp = rect(x + 2, y + 3, LOT - 4, LOT - 8)
    elif shape == "tower":
        fp = rect(x + 7, y + 7, LOT - 14, LOT - 14)
    elif shape == "L":
        fp = [(x + 2, y + 2), (x + LOT - 2, y + 2), (x + LOT - 2, y + 14), (x + 16, y + 14), (x + 16, y + LOT - 2), (x + 2, y + LOT - 2)]
    else:  # notch: a rectangle with a corner cut away
        fp = [(x + 3, y + 3), (x + LOT - 3, y + 3), (x + LOT - 3, y + LOT - 14), (x + LOT - 14, y + LOT - 14), (x + LOT - 14, y + LOT - 3), (x + 3, y + LOT - 3)]
    B.append((str(1000101 + i), f"בניין {i + 1}", zone, " ".join(f"{px},{py}" for px, py in fp), h, eui))


KPI_ICON_CSS = (".kp .ic{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:8px;"
                "flex:none;margin-inline-end:10px}.kp .ic svg{width:18px;height:18px}")


def pin_css(bg, line, tx, tx2, stem):
    """the value pins the 3D runtime pins onto the top blocks (C.pins): a chip with a stem down to the block"""
    return (".ts-pins{position:absolute;inset:0;pointer-events:none}"
            ".ts-pin{position:absolute;left:0;top:0;translate:-50% calc(-100% - 10px);display:flex;align-items:center;gap:7px;padding:5px 10px 5px 8px;"
            f"background:{bg};border:1px solid {line};border-radius:999px;box-shadow:0 6px 18px rgba(0,0,0,.18);"
            f"font:600 13px 'Segoe UI',sans-serif;color:{tx};white-space:nowrap}}"
            f".ts-pin::after{{content:'';position:absolute;left:50%;top:100%;width:1px;height:calc(9px + var(--lift,0px));background:{stem}}}"
            f".ts-pin i{{width:9px;height:9px;border-radius:50%;border:1px solid rgba(0,0,0,.15)}}.ts-pin span{{color:{tx2};font-weight:400}}"
            # pinSide right (a narrow tower): the chip sits right of its floor, on a short horizontal stem
            ".ts-pin.r{translate:calc(18px + var(--lift,0px) * 0) -50%}"
            f".ts-pin.r::after{{left:-18px;top:50%;width:18px;height:1px}}")


PLATE_CSS = (".ts-plate{position:absolute;inset:0;display:none;overflow:hidden;border-radius:12px}"
             ".ts-plate img{width:100%;height:100%;object-fit:cover;display:block}"
             ".ts-plate small{position:absolute;right:8px;bottom:6px;max-width:70%;font:11px 'Segoe UI',sans-serif;color:#fff;"
             "background:rgba(0,0,0,.45);padding:2px 7px;border-radius:5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
             ".ts-pins.stack .ts-pin{translate:0 -50%}.ts-pins.stack .ts-pin::after{display:none}")


def plate(key, crop=None, width=1200, quality=80, **cfg):
    """a Wikimedia Commons photo from plates/ (see plates/CREDITS.json) as a data URI for C.plate: cropped to
    (left, top, right, bottom) in the downloaded image's pixels, resized to `width`, with its credit line.
    cfg: pos (CSS object-position), map {x, z0, y0, z1, y1} in the downloaded image's pixels (scaled here)"""
    import base64, io, json as _j
    from PIL import Image
    here = os.path.dirname(os.path.abspath(__file__))
    im = Image.open(os.path.join(here, "plates", key + ".jpg")).convert("RGB")
    cx, cy = (crop[0], crop[1]) if crop else (0, 0)
    if crop:
        im = im.crop(crop)
    k = width / im.width
    im = im.resize((width, round(im.height * k)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    cr = _j.load(open(os.path.join(here, "plates", "CREDITS.json"), encoding="utf-8"))[key]
    sa = " · adapted (cropped), shared under the same licence" if "SA" in cr["license"] else " · cropped"
    out = {"src": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode(), "w": im.width, "h": im.height,
           "credit": f"Photo: {cr['artist']} · {cr['license']} · Wikimedia Commons{sa}", "pos": cfg.get("pos", "50% 50%")}
    if cfg.get("map"):
        m = cfg["map"]
        out["map"] = {"x": round((m["x"] - cx) * k, 1), "z0": m["z0"], "y0": round((m["y0"] - cy) * k, 1), "z1": m["z1"], "y1": round((m["y1"] - cy) * k, 1)}
    return out


def kpi_chip(icon, color, soft, inner):
    """the kit's KPI icon chip (components.KPI_ICONS - every KPI card has an icon): glyph in `color` on a `soft` tint"""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pbip-html-pipeline"))
    from components import KPI_ICONS
    return f"<span class='ic' style='background-color:{soft}'>" + KPI_ICONS[icon].format(c=color, k=inner) + "</span>"


def tag(name):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{NS}/{name}"))


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def dax_str(s):
    return '"' + s.replace('"', '""') + '"'


def column(table, name, dtype, fmt=None):
    s = f"\tcolumn {name}\n\t\tdataType: {dtype}\n"
    if fmt:
        s += f"\t\tformatString: {fmt}\n"
    return s + f"\t\tlineageTag: {tag(table + '/' + name)}\n\t\tsummarizeBy: none\n\t\tisNameInferred\n\t\tsourceColumn: [{name}]\n\n\t\tannotation SummarizationSetBy = Automatic\n\n"


def measure(table, name, expr, fmt=None, folder=None):
    lines = expr.strip("\n").split("\n")
    s = f"\tmeasure '{name}' =\n" + "".join(f"\t\t\t{l}\n" for l in lines)
    if fmt:
        s += f"\t\tformatString: {fmt}\n"
    if folder:
        s += f"\t\tdisplayFolder: {folder}\n"
    return s + f"\t\tlineageTag: {tag(table + '/m/' + name)}\n\n"


def geo_tmdl():
    rows = ",\n".join("\t\t\t\t\t{" + ", ".join([dax_str(b[0]), dax_str(b[1]), dax_str(b[3]), str(b[4])]) + "}" for b in B)
    ramp_cases = "\n".join(f"    _i = {i}, \"{c}\"," for i, c in enumerate(RAMP[:-1]))
    m = ""
    m += measure("Geo", "EUI", """
VAR _bin = SELECTEDVALUE ( Geo[BIN] )
RETURN CALCULATE ( MAX ( Facts[SiteEUI] ), TREATAS ( { _bin }, Facts[BIN] ) )""", "#,0.0", "Scene")
    m += measure("Geo", "In Filter", """
VAR _bin = SELECTEDVALUE ( Geo[BIN] )
RETURN CALCULATE ( COUNTROWS ( Facts ), TREATAS ( { _bin }, Facts[BIN] ) ) > 0""", None, "Scene")
    # fixed breaks: quintiles of every reported value, ignoring the page's filters, so a color never shifts under a slicer
    m += measure("Geo", "EUI Breaks", """
VAR _all = CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) )
RETURN
    FORMAT ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.2 ), "0.0", "en-US" ) & ","
        & FORMAT ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.4 ), "0.0", "en-US" ) & ","
        & FORMAT ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.6 ), "0.0", "en-US" ) & ","
        & FORMAT ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.8 ), "0.0", "en-US" )""", None, "Scene")
    m += measure("Geo", "EUI Color", f"""
VAR _v = [EUI]
VAR _all = CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) )
VAR _b1 = ROUND ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.2 ), 1 )
VAR _b2 = ROUND ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.4 ), 1 )
VAR _b3 = ROUND ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.6 ), 1 )
VAR _b4 = ROUND ( PERCENTILEX.INC ( _all, Facts[SiteEUI], 0.8 ), 1 )
VAR _i = ( _v >= _b1 ) + ( _v >= _b2 ) + ( _v >= _b3 ) + ( _v >= _b4 )
RETURN
    IF ( ISBLANK ( _v ), "{NODATA}",
        SWITCH ( TRUE (),
{ramp_cases}
            "{RAMP[-1]}" ) )""", None, "Scene")
    m += measure("Geo", "3D Row", """
VAR _bin = SELECTEDVALUE ( Geo[BIN] )
VAR _in = [In Filter]
VAR _v = [EUI]
VAR _s = IF ( NOT _in, "f", IF ( ISBLANK ( _v ), "n", "v" ) )
VAR _name = SUBSTITUTE ( SUBSTITUTE ( SELECTEDVALUE ( Geo[Name] ), "&", "&amp;" ), "'", "&#39;" )
RETURN
    "<i class='ts-d' data-k='" & _bin
        & "' data-n='" & _name
        & "' data-p='" & SELECTEDVALUE ( Geo[Footprint] )
        & "' data-h='" & FORMAT ( SELECTEDVALUE ( Geo[HeightM] ), "0.##", "en-US" )
        & "' data-v='" & IF ( _s = "v", FORMAT ( _v, "0.0###", "en-US" ) )
        & "' data-f='" & IF ( _s = "v", FORMAT ( _v, "#,0.0", "en-US" ) & " kBtu/ft²" )
        & "' data-s='" & _s
        & "' data-b='" & [EUI Breaks] & "'></i>\"""", None, "HTML")
    # ranked table: same filter context as the scene (it reads the same measures), exact values, no-data rows last
    m += measure("Geo", "Ranked Table", """
VAR _rows =
    FILTER (
        ADDCOLUMNS ( VALUES ( Geo[BIN] ), "@n", CALCULATE ( SELECTEDVALUE ( Geo[Name] ) ), "@v", [EUI], "@c", [EUI Color], "@in", [In Filter] ),
        [@in]
    )
VAR _n = COUNTROWS ( _rows )
VAR _body =
    CONCATENATEX (
        _rows,
        "<tr><td><i style='background:" & [@c] & "'></i></td><td>" & [@n] & "</td><td class='bin'><bdi>" & Geo[BIN] & "</bdi></td><td class='v'><bdi>"
            & IF ( ISBLANK ( [@v] ), "<span class='nd'>אין נתון</span>", FORMAT ( [@v], "#,0.0", "en-US" ) ) & "</bdi></td></tr>",
        "",
        IF ( ISBLANK ( [@v] ), -1, [@v] ), DESC,
        Geo[BIN], ASC
    )
RETURN
    "<div class='rk' dir='rtl'><style>.rk{box-sizing:border-box;height:100vh;padding:20px 22px;background:#0f1730;color:#e8eefc;font-family:'Segoe UI',sans-serif;overflow:auto}"
        & ".rk h2{font-size:20px;margin:0 0 4px;font-weight:600}.rk p{margin:0 0 14px;color:#9aa8c7;font-size:13px}"
        & ".rk table{width:100%;border-collapse:collapse;font-size:15px}.rk th{color:#9aa8c7;font-weight:500;text-align:right;padding:6px 6px;border-bottom:1px solid #26345a;font-size:12px}"
        & ".rk td{padding:9px 6px;border-bottom:1px solid #1c2747}.rk td i{display:inline-block;width:12px;height:12px;border-radius:3px}"
        & ".rk .v{text-align:left;font-variant-numeric:tabular-nums;font-weight:600}.rk .bin{color:#9aa8c7;font-size:12px}.rk .nd{color:#9aa8c7;font-weight:400}</style>"
        & "<h2>דירוג לפי Site EUI</h2><p><bdi>kBtu/ft²</bdi> · " & _n & " בניינים בסינון הנוכחי · אפור = אין נתון, לא אפס</p>"
        & "<table><tr><th></th><th>בניין</th><th>BIN</th><th style='text-align:left'>Site EUI</th></tr>" & _body & "</table></div>\"""", None, "HTML")
    m += measure("Geo", "Shell", shell_dax(), None, "HTML")
    cols = column("Geo", "BIN", "string") + column("Geo", "Name", "string") + column("Geo", "Footprint", "string") + column("Geo", "HeightM", "double", "0.0")
    return (f"table Geo\n\tlineageTag: {tag('Geo')}\n\n" + m + cols +
            f"\tpartition Geo = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tDATATABLE (\n"
            f"\t\t\t\t\t\"BIN\", STRING, \"Name\", STRING, \"Footprint\", STRING, \"HeightM\", DOUBLE,\n\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t}}\n\t\t\t\t)\n\n"
            f"\tannotation PBI_Id = {tag('Geo/id').replace('-', '')}\n\n")


def facts_tmdl():
    # a building with no report keeps its row (BIN, zone) with a blank value: missing is not zero
    # DATATABLE takes constants only: -1 marks "not reported" and becomes BLANK below (never a zero)
    rows = ",\n".join("\t\t\t\t\t\t{" + ", ".join([dax_str(b[0]), dax_str(b[2]), "-1" if b[5] is None else str(b[5])]) + "}" for b in B)
    cols = column("Facts", "BIN", "string") + column("Facts", "Zone", "string") + column("Facts", "SiteEUI", "double", "#,0.0")
    return (f"table Facts\n\tlineageTag: {tag('Facts')}\n\n" + cols +
            f"\tpartition Facts = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tSELECTCOLUMNS (\n\t\t\t\t\tDATATABLE (\n"
            f"\t\t\t\t\t\t\"BIN\", STRING, \"Zone\", STRING, \"EUI\", DOUBLE,\n\t\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t\t}}\n\t\t\t\t\t),\n"
            f"\t\t\t\t\t\"BIN\", [BIN], \"Zone\", [Zone], \"SiteEUI\", IF ( [EUI] < 0, BLANK (), [EUI] )\n\t\t\t\t)\n\n"
            f"\tannotation PBI_Id = {tag('Facts/id').replace('-', '')}\n\n")


def shell_dax():
    """the full-page shell (live DAX, Secure-safe: no script): header, KPI row, panel frames, the distribution panel
    that is also the legend, and the ranked table. The 3D visual and the slicer sit on its slots."""
    W, H = 1920, 1080
    zoom = (f"line-height:normal;font-size:16px;width:{W}px;height:{H}px;"
            f"zoom:min(calc(100vw / {W}px),calc(100vh / {H}px))")
    kw = (1872 - (KPI_N - 1) * GAP) / KPI_N
    pos = lambda r: f"left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px"
    css = (
        f".hd{{position:relative;{zoom};direction:rtl;text-align:right;overflow:hidden;box-sizing:border-box;"
        f"font-family:'Segoe UI',sans-serif;color:{INK};background-color:{GROUND};"
        f"background-image:linear-gradient({GRIDC} 1px,transparent 1px),linear-gradient(90deg,{GRIDC} 1px,transparent 1px);"
        f"background-size:24px 24px;background-position:-1px -1px}}"
        ".hd *{box-sizing:border-box}"
        f".pn{{position:absolute;background-color:{PANEL};border:1px solid {LINE};border-radius:6px}}"
        f".pn::before,.pn::after{{content:'';position:absolute;width:10px;height:10px;border-color:{INK};border-style:solid}}"
        ".pn::before{top:-1px;right:-1px;border-width:2px 2px 0 0}.pn::after{bottom:-1px;left:-1px;border-width:0 0 2px 2px}"
        f".code{{font-family:Consolas,monospace;font-size:13px;color:{INK3};direction:ltr;unicode-bidi:isolate}}"
        ".pt{position:absolute;top:16px;right:20px;left:20px;display:flex;justify-content:space-between;align-items:baseline}"
        ".pt b{font-size:20px;font-weight:600}.pt span{font-size:14px;color:" + INK2 + "}"
        f".hdr{{position:absolute;{pos(HEADER)};display:flex;justify-content:space-between;align-items:center;padding:0 4px}}"
        ".hdr h1{margin:0;font-size:28px;font-weight:700;letter-spacing:0}.hdr p{margin:4px 0 0;font-size:14px;color:" + INK2 + "}"
        f".chip{{display:inline-flex;gap:8px;align-items:center;font-size:15px;padding:8px 14px;border:1px solid {LINE};"
        f"border-radius:6px;background-color:{PANEL};margin-right:8px}}.chip b{{font-weight:600}}"
        ".kp{position:absolute;padding:16px 20px}.kp .l{font-size:15px;color:" + INK2 + ";display:flex;justify-content:space-between;align-items:center}.kp .lt{display:flex;align-items:center}" + KPI_ICON_CSS +
        ".kp .v{font-size:48px;font-weight:700;line-height:1.05;margin-top:6px;font-variant-numeric:tabular-nums;direction:ltr;unicode-bidi:isolate;display:inline-block}"
        ".kp .u{font-size:15px;color:" + INK2 + ";margin-right:8px}"
        ".kp .c{font-size:14px;color:" + INK2 + ";margin-top:6px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}"
        f".up{{color:{BAD};font-weight:600}}.dn{{color:{GOOD};font-weight:600}}"
        ".scn{position:absolute;background-color:" + CFG["bg"] + "}"
        ".lg{position:absolute;top:64px;right:20px;left:20px}"
        ".dr{display:flex;align-items:center;gap:10px;height:30px;font-size:15px}"
        ".dr i{width:14px;height:14px;border-radius:3px;flex:none;border:1px solid rgba(19,33,45,.25)}"
        ".dr .rg{width:150px;flex:none;direction:ltr;unicode-bidi:isolate;text-align:right;font-variant-numeric:tabular-nums}"
        f".dr .br{{flex:1;height:10px;background-color:#e6ebef;border-radius:2px;overflow:hidden}}"
        f".dr .br u{{display:block;height:100%;background-color:{INK}}}"
        ".dr .n{width:34px;text-align:left;font-weight:600;font-variant-numeric:tabular-nums}"
        ".nt{position:absolute;bottom:14px;right:20px;left:20px;font-size:13px;color:" + INK3 + "}"
        ".rt{position:absolute;top:60px;right:20px;left:20px}"
        f".th,.tr{{display:flex;align-items:center;gap:10px;height:27px;font-size:15px;border-bottom:1px solid #e3e8ec}}"
        f".th{{font-size:13px;color:{INK3};height:24px}}"
        ".tr .k{width:26px;font-family:Consolas,monospace;font-size:13px;color:" + INK3 + "}"
        ".tr i{width:12px;height:12px;border-radius:3px;flex:none;border:1px solid rgba(19,33,45,.25)}"
        ".nm{width:96px}.bn{width:80px;font-family:Consolas,monospace;font-size:13px;color:" + INK3 + "}"
        ".tb{flex:1;height:8px;background-color:#e6ebef;border-radius:2px;overflow:hidden}.tb u{display:block;height:100%}"
        ".vv{width:64px;text-align:left;font-weight:600;font-variant-numeric:tabular-nums;direction:ltr;unicode-bidi:isolate}"
        ".nd{color:" + INK3 + ";font-weight:400}"
        "@keyframes gx{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
        ".br u,.tb u{transform-origin:right;animation:gx .9s cubic-bezier(.16,1,.3,1) .2s both}"
    )
    kx = lambda i: round(1920 - M - kw - i * (kw + GAP))      # KPI 1 is the rightmost (RTL reading order)
    ramp_sw = lambda v: "SWITCH ( TRUE (), " + ", ".join(f"{v} < _b{i + 1}, \"{c}\"" for i, c in enumerate(RAMP[:-1])) + f", \"{RAMP[-1]}\" )"
    q = lambda s: s.replace('"', '""')
    dist_rows = []
    labels = [f'"עד " & FORMAT ( _b1, "0.0", "en-US" )'] + \
             [f'FORMAT ( _b{i}, "0.0", "en-US" ) & "–" & FORMAT ( _b{i + 1}, "0.0", "en-US" )' for i in range(1, 4)] + \
             ['FORMAT ( _b4, "0.0", "en-US" ) & " ומעלה"']
    conds = ["Facts[SiteEUI] < _b1"] + [f"Facts[SiteEUI] >= _b{i} && Facts[SiteEUI] < _b{i + 1}" for i in range(1, 4)] + ["Facts[SiteEUI] >= _b4"]
    for i in range(5):
        dist_rows.append(f"""VAR _d{i} = COALESCE ( COUNTROWS ( FILTER ( _rep, {conds[i]} ) ), 0 )""")
    dist_html = " & ".join(
        f""""<div class='dr'><i style='background-color:{RAMP[i]}'></i><span class='rg'>" & {labels[i]} & "</span><span class='br'><u style='width:" & FORMAT ( DIVIDE ( _d{i}, _dmax, 0 ) * 100, "0.0", "en-US" ) & "%;background-color:{RAMP[i]}'></u></span><span class='n'>" & _d{i} & "</span></div>\""""
        for i in range(5))
    dist_html += f""" & "<div class='dr'><i style='background-color:{NODATA}'></i><span class='rg' style='direction:rtl'>אין נתון (לא אפס)</span><span class='br'><u style='width:" & FORMAT ( DIVIDE ( _nND, _dmax, 0 ) * 100, "0.0", "en-US" ) & "%;background-color:{NODATA}'></u></span><span class='n'>" & _nND & "</span></div>\""""

    return f"""
VAR _b1 = ROUND ( PERCENTILEX.INC ( CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) ), Facts[SiteEUI], 0.2 ), 1 )
VAR _b2 = ROUND ( PERCENTILEX.INC ( CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) ), Facts[SiteEUI], 0.4 ), 1 )
VAR _b3 = ROUND ( PERCENTILEX.INC ( CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) ), Facts[SiteEUI], 0.6 ), 1 )
VAR _b4 = ROUND ( PERCENTILEX.INC ( CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) ), Facts[SiteEUI], 0.8 ), 1 )
VAR _allRep = CALCULATETABLE ( FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) ), REMOVEFILTERS ( Facts ) )
VAR _nAll = CALCULATE ( COUNTROWS ( Facts ), REMOVEFILTERS ( Facts ) )
VAR _rep = FILTER ( Facts, NOT ISBLANK ( Facts[SiteEUI] ) )
VAR _nIn = COALESCE ( COUNTROWS ( Facts ), 0 )
VAR _nRep = COALESCE ( COUNTROWS ( _rep ), 0 )
VAR _nND = _nIn - _nRep
VAR _med = MEDIANX ( _rep, Facts[SiteEUI] )
VAR _medAll = MEDIANX ( _allRep, Facts[SiteEUI] )
VAR _dMed = DIVIDE ( _med - _medAll, _medAll )
VAR _top = TOPN ( 1, _rep, Facts[SiteEUI], DESC, Facts[BIN], ASC )
VAR _maxV = MAXX ( _top, Facts[SiteEUI] )
VAR _maxBin = MAXX ( _top, Facts[BIN] )
VAR _maxName = LOOKUPVALUE ( Geo[Name], Geo[BIN], _maxBin )
VAR _vmaxAll = MAXX ( _allRep, Facts[SiteEUI] )
VAR _avgH = AVERAGEX ( Facts, LOOKUPVALUE ( Geo[HeightM], Geo[BIN], Facts[BIN] ) )
VAR _avgHAll = CALCULATE ( AVERAGEX ( Facts, LOOKUPVALUE ( Geo[HeightM], Geo[BIN], Facts[BIN] ) ), REMOVEFILTERS ( Facts ) )
VAR _zone = IF ( ISFILTERED ( Facts[Zone] ), CONCATENATEX ( VALUES ( Facts[Zone] ), Facts[Zone], ", ", Facts[Zone], ASC ), "כל האזורים" )
{chr(10).join(dist_rows)}
VAR _dmax = MAX ( MAX ( MAX ( _d0, _d1 ), MAX ( _d2, _d3 ) ), MAX ( _d4, _nND ) ) + 0
VAR _rows =
    CONCATENATEX (
        ADDCOLUMNS ( Facts, "@n", LOOKUPVALUE ( Geo[Name], Geo[BIN], Facts[BIN] ), "@c", IF ( ISBLANK ( Facts[SiteEUI] ), "{NODATA}", {ramp_sw("Facts[SiteEUI]")} ) ),
        "<div class='tr'><span class='k'>" & IF ( ISBLANK ( Facts[SiteEUI] ), "—", FORMAT ( RANKX ( _rep, Facts[SiteEUI], Facts[SiteEUI], DESC, DENSE ), "00" ) ) & "</span>"
            & "<i style='background-color:" & [@c] & "'></i><span class='nm'>" & [@n] & "</span><span class='bn'>" & Facts[BIN] & "</span>"
            & "<span class='tb'><u style='width:" & IF ( ISBLANK ( Facts[SiteEUI] ), "0", FORMAT ( DIVIDE ( Facts[SiteEUI], _vmaxAll ) * 100, "0.0", "en-US" ) ) & "%;background-color:" & [@c] & "'></u></span>"
            & "<span class='vv'>" & IF ( ISBLANK ( Facts[SiteEUI] ), "<span class='nd'>אין נתון</span>", FORMAT ( Facts[SiteEUI], "#,0.0", "en-US" ) ) & "</span></div>",
        "",
        IF ( ISBLANK ( Facts[SiteEUI] ), -1, Facts[SiteEUI] ), DESC, Facts[BIN], ASC
    )
RETURN
    "<div class='hd' dir='rtl' lang='he' style='{zoom}'><style>{q(css)}</style>"
    & "<div class='hdr'><div><h1>צריכת אנרגיה במבני משרדים · מודל תלת-ממד</h1><p>צבע = Site EUI <bdi>(kBtu/ft²)</bdi> · גובה = גובה הגג הפיזי · נתונים סינתטיים לניסוי, לא מדידה אמיתית</p></div>"
    & "<div><span class='chip'>אזור: <b>" & _zone & "</b></span><span class='chip'><b>" & _nIn & "</b> מתוך " & _nAll & " בניינים</span></div></div>"
    & "<div class='pn kp' style='left:{kx(0)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'><span class='lt'>{kpi_chip('list', INK, '#e6ebf0', '#ffffff')}בניינים בסינון</span><span class='code'>K-01</span></div><span class='v'>" & _nIn & "</span><span class='u'>מתוך " & _nAll & "</span><div class='c'>" & _nRep & " עם דיווח · " & _nND & " ללא דיווח</div></div>"
    & "<div class='pn kp' style='left:{kx(1)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'><span class='lt'>{kpi_chip('clock', INK, '#e6ebf0', '#ffffff')}Site EUI חציוני</span><span class='code'>K-02</span></div><span class='v'>" & IF ( ISBLANK ( _med ), "—", FORMAT ( _med, "#,0.0", "en-US" ) ) & "</span><span class='u'><bdi>kBtu/ft²</bdi></span><div class='c'>" & IF ( ISBLANK ( _med ), "אין ערכים מדווחים בסינון", "<span class='" & IF ( ABS ( _dMed ) < 0.0005, "", IF ( _dMed > 0, "up", "dn" ) ) & "'><bdi>" & FORMAT ( _dMed, "+0.0%;-0.0%;0.0%", "en-US" ) & "</bdi></span> מול חציון כל המדגם (<bdi>" & FORMAT ( _medAll, "0.0", "en-US" ) & "</bdi>)" ) & "</div></div>"
    & "<div class='pn kp' style='left:{kx(2)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'><span class='lt'>{kpi_chip('tag', INK, '#e6ebf0', '#ffffff')}הצריכה הגבוהה ביותר</span><span class='code'>K-03</span></div><span class='v' style='color:{RAMP[-1]}'>" & IF ( ISBLANK ( _maxV ), "—", FORMAT ( _maxV, "#,0.0", "en-US" ) ) & "</span><span class='u'><bdi>kBtu/ft²</bdi></span><div class='c'>" & IF ( ISBLANK ( _maxV ), "אין ערכים מדווחים בסינון", _maxName & " · BIN <bdi>" & _maxBin & "</bdi>" ) & "</div></div>"
    & "<div class='pn kp' style='left:{kx(3)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'><span class='lt'>{kpi_chip('alert', INK, '#e6ebf0', '#ffffff')}ללא דיווח</span><span class='code'>K-04</span></div><span class='v' style='color:{INK2}'>" & _nND & "</span><span class='u'>בניינים</span><div class='c'>מוצגים באפור · אינם נספרים כאפס</div></div>"
    & "<div class='pn kp' style='left:{kx(4)}px;top:{KPI_Y}px;width:{round(kw)}px;height:{KPI_H}px'><div class='l'><span class='lt'>{kpi_chip('chart', INK, '#e6ebf0', '#ffffff')}גובה גג ממוצע</span><span class='code'>K-05</span></div><span class='v'>" & IF ( _nIn = 0, "—", FORMAT ( _avgH, "0", "en-US" ) ) & "</span><span class='u'>מ׳</span><div class='c'>כל המדגם: <bdi>" & FORMAT ( _avgHAll, "0", "en-US" ) & "</bdi> מ׳ · אינו מסביר צריכה</div></div>"
    & "<div class='pn' style='{pos(HERO)}'><div class='pt'><b>מודל המבנים · צבע לפי Site EUI</b><span>גרירה לסיבוב · גלגלת לזום · מעבר עכבר לערך מדויק</span></div>"
    & "<div class='scn' style='left:1px;top:{HERO_HEAD}px;width:{SCENE[2]}px;height:{SCENE[3]}px'></div></div>"
    & "<div class='pn' style='{pos(FILT)}'><div class='pt' style='left:{SLOT[2] + 40}px'><b>סינון</b><span>אזור</span></div></div>"
    & "<div class='pn' style='{pos(DIST)}'><div class='pt'><b>מקרא והתפלגות</b><span>מדרגות קבועות: חמישונים של כל המדגם</span></div><div class='lg'>" & {dist_html} & "</div></div>"
    & "<div class='pn' style='{pos(RANK)}'><div class='pt'><b>דירוג לפי Site EUI</b><span><bdi>kBtu/ft²</bdi> · ערכים מדויקים</span></div><div class='rt'>"
    & "<div class='th'><span style='width:26px'>#</span><span style='width:12px'></span><span class='nm'>בניין</span><span class='bn'>BIN</span><span style='flex:1'></span><span style='width:64px;text-align:left'>Site EUI</span></div>"
    & IF ( _nIn = 0, "<div class='tr'><span class='nd'>אין בניינים בסינון הנוכחי</span></div>", _rows ) & "</div></div>"
    & "</div>\""""


def body_template():
    three = open(os.path.join(HERE, "dist", "three-lite.js"), encoding="utf-8").read()
    rt = open(os.path.join(HERE, "dist", "runtime.js"), encoding="utf-8").read()
    css = ("html,body{margin:0;height:100%;background:#eef2f5;overflow:hidden}"
           "#ts-stage{position:relative;width:100vw;height:100vh;overflow:hidden;font-family:'Segoe UI',system-ui,sans-serif}"
           ".ts-d,.htmlViewerEntry{display:none!important}"
           ".ts-legend{position:absolute;top:18px;right:18px;max-width:46%;padding:12px 14px;border-radius:12px;background:rgba(11,16,32,.78);"
           "border:1px solid rgba(255,255,255,.08);color:#e8eefc;font-size:13px;backdrop-filter:blur(6px)}"
           ".ts-legend b{display:block;font-size:14px;font-weight:600;margin-bottom:8px}.ts-legend b small{color:#9aa8c7;font-weight:400}"
           ".ts-legend div{display:flex;flex-wrap:wrap;gap:6px 12px}.ts-legend>small{display:block;margin-top:8px;color:#6f7da0;font-size:11px}"
           ".ts-li{display:inline-flex;align-items:center;gap:6px;white-space:nowrap}.ts-li i{width:12px;height:12px;border-radius:3px;display:inline-block}"
           ".ts-li.ts-off{opacity:.45}.ts-ghost{border:1px solid #cfd8ea;background:rgba(207,216,234,.12)!important}"
           ".ts-tip{position:absolute;pointer-events:none;opacity:0;transition:opacity .12s;padding:10px 12px;border-radius:10px;"
           "background:rgba(11,16,32,.92);border:1px solid #c4ced7;box-shadow:0 6px 20px rgba(19,33,45,.16);color:#e8eefc;font-size:15px;display:flex;flex-direction:column;gap:3px;min-width:160px}"
           ".ts-tip b{font-size:16px}")
    return ("<style>" + css + "</style><div id='ts-stage' dir='rtl'></div>"
            "<script type='application/json' id='ts-cfg'>" + json.dumps(CFG, ensure_ascii=False) + "</script>"
            "<script>if(!window.TS3){" + three + "\n}</script><script>" + rt + "</script>{{content}}")


def chrome():
    off = lambda: [{"properties": {"show": lit("false")}}]
    return {"background": off(), "border": off(), "title": off(), "dropShadow": off(), "visualHeader": off(),
            "padding": [{"properties": {k: lit("0D") for k in ("top", "bottom", "left", "right")}}]}


def measure_field(entity, prop):
    return {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
            "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


def column_field(entity, prop):
    return {"field": {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}},
            "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


def main(root):
    pbip = [f for f in os.listdir(root) if f.endswith(".pbip")]
    if len(pbip) != 1:
        sys.exit(f"expected one .pbip in {root}")
    name = pbip[0][:-5]
    sm = os.path.join(root, name + ".SemanticModel", "definition")
    rp = os.path.join(root, name + ".Report", "definition")
    os.makedirs(os.path.join(sm, "tables"), exist_ok=True)
    open(os.path.join(sm, "tables", "Geo.tmdl"), "w", encoding="utf-8").write(geo_tmdl())
    open(os.path.join(sm, "tables", "Facts.tmdl"), "w", encoding="utf-8").write(facts_tmdl())
    mp = os.path.join(sm, "model.tmdl")
    model = open(mp, encoding="utf-8").read()
    for t in ("Geo", "Facts"):
        if f"ref table {t}\n" not in model:
            model = model.replace("ref cultureInfo", f"ref table {t}\n\nref cultureInfo", 1)
    open(mp, "w", encoding="utf-8").write(model)

    # report: register the Regular edition, add the page first and make it active
    rj = os.path.join(rp, "report.json")
    report = json.load(open(rj, encoding="utf-8"))
    pcv = report.setdefault("publicCustomVisuals", [])
    if REGULAR not in pcv:
        pcv.append(REGULAR)
    json.dump(report, open(rj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    pj = os.path.join(rp, "pages", "pages.json")
    pages = json.load(open(pj, encoding="utf-8"))
    if PAGE_ID not in pages["pageOrder"]:
        pages["pageOrder"].insert(0, PAGE_ID)
    pages["activePageName"] = PAGE_ID
    json.dump(pages, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    pdir = os.path.join(rp, "pages", PAGE_ID)
    os.makedirs(pdir, exist_ok=True)
    bg = {"solid": {"color": lit(f"'{GROUND}'")}}
    json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
               "name": PAGE_ID, "displayName": "תלת-ממד", "displayOption": "FitToPage", "height": 1080, "width": 1920,
               "objects": {"background": [{"properties": {"color": bg, "transparency": lit("0D")}}],
                           "outspace": [{"properties": {"color": bg, "transparency": lit("0D")}}]}},
              open(os.path.join(pdir, "page.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    def visual(vid, pos, body):
        d = os.path.join(pdir, "visuals", vid)
        os.makedirs(d, exist_ok=True)
        json.dump({"$schema": VC_SCHEMA, "name": vid, "position": pos, "visual": body},
                  open(os.path.join(d, "visual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    tpl = body_template()
    import shutil
    stale = os.path.join(pdir, "visuals", "ts3dRank")          # the first spike's separate table, now inside the shell
    if os.path.isdir(stale):
        shutil.rmtree(stale)
    SECURE = "htmlContent443BE3AD55E043BF878BED274D3A6865"
    if SECURE not in pcv:
        pcv.append(SECURE)
        json.dump(report, open(rj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    box = lambda r, z, t: {"x": r[0], "y": r[1], "z": z, "width": r[2], "height": r[3], "tabOrder": t}
    # the shell is the full-page background layer (the one overlap layout_check allows); Secure, it has no script
    visual("ts3dShell", box((0, 0, 1920, 1080), 0, 0), {
        "visualType": SECURE,
        "query": {"queryState": {"content": {"projections": [measure_field("Geo", "Shell")]}}},
        "visualContainerObjects": chrome(),
        "drillFilterOtherVisuals": True,
    })
    visual("ts3dScene", box(SCENE, 1000, 2), {
        "visualType": REGULAR,
        "query": {"queryState": {"content": {"projections": [measure_field("Geo", "3D Row")]},
                                 "sampling": {"projections": [column_field("Geo", "BIN")]}}},
        "objects": {
            "templates": [{"properties": {"bodyTemplate": lit("'" + tpl.replace("'", "''") + "'"),
                                          "rowTemplate": lit("'{{row}}'")}}],
            "contentFormatting": [{"properties": {"renderMode": lit("'reconcile'"), "noDataMessage": lit("'אין בניינים להצגה'")}}],
        },
        "visualContainerObjects": chrome(),
        "drillFilterOtherVisuals": True,
    })
    visual("ts3dZone", box(SLOT, 2000, 1), {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [{**column_field("Facts", "Zone"), "active": True}]}}},
        "objects": {
            "data": [{"properties": {"mode": lit("'Dropdown'")}}],
            "header": [{"properties": {"show": lit("false")}}],
            "items": [{"properties": {"fontColor": {"solid": {"color": lit(f"'{INK}'")}},
                                      "background": {"solid": {"color": lit("'#ffffff'")}}}}],
        },
        "visualContainerObjects": chrome(),
        "drillFilterOtherVisuals": True,
    })
    print(f"wrote {name}: tables Geo, Facts; page {PAGE_ID} (shell, scene, slicer); body template {len(tpl) / 1024:.0f} KB")


def pct_inc(vals, p):
    """DAX PERCENTILEX.INC: linear interpolation between closest ranks"""
    v = sorted(vals)
    k = (len(v) - 1) * p
    f = int(k)
    return v[f] + (v[min(f + 1, len(v) - 1)] - v[f]) * (k - f)


def breaks():
    vals = [b[5] for b in B if b[5] is not None]
    return [round(pct_inc(vals, p), 1) for p in (0.2, 0.4, 0.6, 0.8)]


def color_of(v):
    if v is None:
        return NODATA
    return RAMP[sum(v >= x for x in breaks())]


def rows_html(zone=None):
    """what the 3D Row measure returns for each BIN, computed in Python (headless preview and tests)"""
    out = []
    for b in B:
        s = "f" if zone and b[2] != zone else ("n" if b[5] is None else "v")
        v = f"{b[5]:.1f}" if s == "v" else ""
        f = f"{b[5]:,.1f} kBtu/ft²" if s == "v" else ""
        out.append(f"<div class='htmlViewerEntry'><i class='ts-d' data-k='{b[0]}' data-n='{b[1]}' data-p='{b[3]}' data-h='{b[4]}' "
                   f"data-v='{v}' data-f='{f}' data-s='{s}' data-b='{','.join(f'{x:.1f}' for x in breaks())}'></i></div>")
    return "".join(out)


def preview(out, zone=None):
    html = "<!doctype html><html><head><meta charset='utf-8'></head><body>" + body_template().replace("{{content}}", rows_html(zone)) + "</body></html>"
    open(out, "w", encoding="utf-8").write(html)
    print("preview:", out)


def query(out_dir):
    """DAX query files for runq.ps1: the shell under no filter, one zone, and an empty selection (stress variants)"""
    expr = "\n".join("\t" + l for l in shell_dax().strip("\n").split("\n"))
    variants = {"all": None, "zone": "Facts[Zone] = \"מרכז\"", "empty": "Facts[BIN] = \"none\""}
    for name, f in variants.items():
        ev = 'ROW ( "html", [Shell Test] )' if not f else f'CALCULATETABLE ( ROW ( "html", [Shell Test] ), {f} )'
        open(os.path.join(out_dir, f"q_shell_{name}.dax"), "w", encoding="utf-8").write(
            f"DEFINE MEASURE Geo[Shell Test] =\n{expr}\nEVALUATE {ev}\n")
    print("queries:", out_dir)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--query":
        query(sys.argv[2]); sys.exit()
    if len(sys.argv) > 2 and sys.argv[1] == "--preview":
        preview(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        main(sys.argv[1] if len(sys.argv) > 1 else ".")
