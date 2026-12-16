# -*- coding: utf-8 -*-
"""One scene spec -> a full Power BI page with a live 3D model of anything (a factory, a data hall, a ward, a port, a
station ...). The spec says WHAT the thing is (parts built from shapes, static structure, moving decoration) and WHAT
is measured on it (one metric per part per time slot); this file writes everything else:

  model     <T>Part  (Key, Name, Group, Kind, Shape = the part's shape descriptor, Cap)
            <T>Fact  (Key, Group, Kind, Slot, SlotLabel, Period, Value = BLANK when there is no data, Base)
  measures  <T> Row   - one 3D row per part: shape, value, the whole series (timeline), flag, fixed colour breaks
            <T> Shell - the full page around the model (Secure edition, live DAX, no script): header, 6 KPIs with
                        icons, metric by group, ranking, group x slot heat grid, trend by slot, exceptions
            <T> Iso   - the same scene drawn as a flat isometric picture (Secure edition: exports, works in the Service)
  page      shell (Secure) + 3D scene (Regular) + two native slicers (group, period)

  python -I scene.py <scene.py or .json> <folder holding X.pbip>      write it
  python -I scene.py <scene> --query <dir>                            DAX test queries of the shell (gate)
  python -I scene.py <scene> --preview <out.html> [group]             the 3D body with rows computed here (scene gate)

A spec is a dict SCENE (see scenes/*.py and SKILL.md). Shapes come from the helpers below (box, cyl, ext, lathe, sph,
tube, vault, node); every size is in metres on a plan (x, y) with z up."""
import base64, importlib.util, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gen_demo import (kpi_chip, pin_css, PLATE_CSS, KPI_ICON_CSS, REGULAR, VC_SCHEMA, lit, column, measure, chrome,
                      measure_field, column_field, dax_str)
import gen_demo
import iso

SECURE = "htmlContent443BE3AD55E043BF878BED274D3A6865"


# ================================================================ shapes (what a scene is built from)
def _r(v):
    return round(float(v), 2)


def box(c, w, d, h, z=0, a=0, **k):
    return {"t": "box", "c": [_r(c[0]), _r(c[1])], "w": _r(w), "d": _r(d), "h": _r(h), "z": _r(z), "a": _r(a), **k}


def cyl(c, r, h, z=0, r2=None, n=32, **k):
    g = {"t": "cyl", "c": [_r(c[0]), _r(c[1])], "r": _r(r), "h": _r(h), "z": _r(z), "n": n, **k}
    if r2 is not None:
        g["r2"] = _r(r2)
    return g


def ext(p, h, z=0, **k):
    return {"t": "ext", "p": [[_r(x), _r(y)] for x, y in p], "h": _r(h), "z": _r(z), **k}


def lathe(c, profile, z=0, n=40, **k):
    """a turned solid around a vertical axis: profile [(radius, height above z), ...] from the bottom up"""
    return {"t": "lathe", "c": [_r(c[0]), _r(c[1])], "pr": [[_r(r), _r(y)] for r, y in profile], "z": _r(z), "n": n, **k}


def sph(c, r, z=0, half=False, n=32, **k):
    return {"t": "sph", "c": [_r(c[0]), _r(c[1])], "r": _r(r), "z": _r(z), "half": half, "n": n, **k}


def tube(p, r, closed=False, smooth=0, **k):
    """a pipe, rail or conveyor along points (x, y, z); smooth 0 = straight runs between the points"""
    return {"t": "tube", "p": [[_r(x), _r(y), _r(z)] for x, y, z in p], "r": _r(r), "cl": closed, "k": smooth, **k}


def vault(c, length, span, rise, z=0, a=0, n=36, **k):
    """a barrel roof along the x axis (turned by a degrees): rises `rise` over a span of `span`, springing at z"""
    return {"t": "vault", "c": [_r(c[0]), _r(c[1])], "l": _r(length), "w": _r(span), "rise": _r(rise), "z": _r(z), "a": _r(a), "n": n, **k}


def node(name, **k):
    """a part that is a named node of the scene's glTF model (SCENE['model'])"""
    return {"t": "node", "n": name, **k}


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def noise(*k):
    """deterministic noise in [-1, 1] (seeded demo data, identical on every run)"""
    v = math.sin(sum((i + 1) * 12.9898 * x for i, x in enumerate(k)) + 78.233) * 43758.5453
    return (v - math.floor(v)) * 2 - 1


# ================================================================ themes (vary them: not every 3D page is dark)
THEMES = {
    "frost": dict(bg="#eef2f6", panel="#ffffff", line="#d6dee7", grid="#e4e9ef", tx="#132130", tx2="#4f5f6f", tx3="#6c7a88",
                  accent="#2457c5", on="#ffffff", soft="#e3ebf8", ramp=["#dceaf7", "#a8c8ea", "#6d9fd8", "#3a6fbf", "#1d3f86"],
                  nodata="#a3acb6", up="#b3261e", down="#0d7a5f", flag="#d97706", dark=False),
    "paper": dict(bg="#f4f0e8", panel="#fffdf9", line="#e2d9c9", grid="#ebe4d6", tx="#211c15", tx2="#665c4f", tx3="#857b6d",
                  accent="#b4441b", on="#ffffff", soft="#f5e3d8", ramp=["#f6e7c1", "#efc27e", "#e08c4d", "#bd5434", "#7a2a2a"],
                  nodata="#a8a196", up="#b3261e", down="#2f7d4f", flag="#7a2a2a", dark=False),
    "mint": dict(bg="#edf4f1", panel="#ffffff", line="#d2e2db", grid="#e1ece7", tx="#10241d", tx2="#4b6259", tx3="#6a8077",
                 accent="#0f766e", on="#ffffff", soft="#d9efea", ramp=["#e3f2d8", "#b2dca0", "#6fbf8a", "#2f9483", "#155e63"],
                 nodata="#a2aca8", up="#b3261e", down="#0f766e", flag="#c2410c", dark=False),
    "ink": dict(bg="#0c1117", panel="#141b24", line="#263241", grid="#111821", tx="#e9eef4", tx2="#a6b3c2", tx3="#8391a1",
                accent="#38bdb0", on="#06201d", soft="rgba(56,189,176,.16)", ramp=["#203a4c", "#1f6f7a", "#2fa69a", "#9bd67e", "#f4e46b"],
                nodata="#5d6875", up="#ff8f80", down="#7fd8a6", flag="#f4b860", dark=True),
    "ember": dict(bg="#130d0b", panel="#1e1512", line="#3c2a22", grid="#18110e", tx="#fbf3ee", tx2="#d6bfb2", tx3="#b29b8e",
                  accent="#ff7a3d", on="#2a1006", soft="rgba(255,122,61,.16)", ramp=["#3b1d1a", "#7a2c22", "#c4462a", "#f08a3c", "#ffd27a"],
                  nodata="#6e6560", up="#ff9b93", down="#9fd9a8", flag="#ffd27a", dark=True),
}


# ================================================================ loading and checking a spec
def load(path):
    if path.endswith(".json"):
        return json.load(open(path, encoding="utf-8"))
    spec = importlib.util.spec_from_file_location("scene_" + os.path.basename(path)[:-3], path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(os.path.abspath(path)))
    spec.loader.exec_module(mod)
    return mod.SCENE


SHAPE_KINDS = {"ext", "box", "cyl", "lathe", "sph", "tube", "vault", "node"}


def check(S):
    """refuse a spec that would draw something wrong; never guess a missing value"""
    err = []
    for k in ("id", "table", "title", "metric", "slots", "parts", "values"):
        if k not in S:
            err.append(f"missing '{k}'")
    if err:
        sys.exit("scene spec: " + "; ".join(err))
    keys = [p["k"] for p in S["parts"]]
    if len(keys) != len(set(keys)):
        err.append("part keys are not unique")
    ns = len(S["slots"]["labels"])
    for p in S["parts"]:
        if p.get("g", {}).get("t") not in SHAPE_KINDS:
            err.append(f"part {p['k']}: no shape")
        if p["k"] not in S["values"]:
            err.append(f"part {p['k']}: no values (give a list of None for a part with no data at all)")
        elif len(S["values"][p["k"]]) != ns:
            err.append(f"part {p['k']}: {len(S['values'][p['k']])} values for {ns} slots")
        for ch in "'<>&\"":
            if ch in p["k"] or ch in p.get("n", ""):
                err.append(f"part {p['k']}: no {ch} in keys or names")
    groups = sorted({p["grp"] for p in S["parts"]})
    if len(groups) > 14:
        err.append(f"{len(groups)} groups: the heat grid holds 14 at most (group coarser)")
    if ns > 40:
        err.append(f"{ns} slots: the trend and heat grid hold 40 at most")
    if S["metric"].get("kind", "ratio") not in ("ratio", "mean"):
        err.append("metric kind is 'ratio' (value / base) or 'mean' (a level, e.g. kW or degrees)")
    if err:
        sys.exit("scene spec:\n  " + "\n  ".join(err))


# ================================================================ the compiler
class Scene:
    def __init__(self, S):
        check(S)
        self.S = S
        th = S.get("theme", "frost")
        self.th = {**THEMES[th], **S.get("colors", {})} if isinstance(th, str) else th
        if S.get("ramp"):
            self.th["ramp"] = S["ramp"]
        self.T = S["table"]                                 # table prefix, e.g. "Plant"
        self.P, self.F = self.T + "Part", self.T + "Fact"
        self.pid = S["id"]
        self.m = {"kind": "ratio", "fmt": "pct", "digits": 1, "unit": "", "good": "high", **S["metric"]}
        self.labels = S["slots"]["labels"]
        self.NS = len(self.labels)
        self.period = S["slots"].get("period") or ["All"] * self.NS
        self.groups = []
        for p in S["parts"]:
            if p["grp"] not in self.groups:
                self.groups.append(p["grp"])
        self.lang = S.get("lang", "en")
        self.dir = S.get("dir", "rtl" if self.lang == "he" else "ltr")
        self.ns_tag = "pbi-html-scene/" + self.pid
        gen_demo.tag = lambda name: gen_demo.uuid.uuid5(gen_demo.uuid.NAMESPACE_URL, f"{self.ns_tag}/{name}").__str__()
        self.tag = gen_demo.tag

    # ---------------------------------------------------------------- python side of the numbers (preview, checks)
    def cell(self, p, i):
        v = self.S["values"][p["k"]][i]
        if v is None:
            return None
        return v / self.base(p, i) if self.m["kind"] == "ratio" else v

    def base(self, p, i):
        b = self.S.get("base", {}).get(p["k"])
        if b is None:
            return p.get("cap", 1)
        return b[i] if isinstance(b, list) else b

    def part_value(self, p, slots=None):
        idx = [i for i in range(self.NS) if (slots is None or i in slots) and self.S["values"][p["k"]][i] is not None]
        if not idx:
            return None
        if self.m["kind"] == "ratio":
            return sum(self.S["values"][p["k"]][i] for i in idx) / sum(self.base(p, i) for i in idx)
        return sum(self.S["values"][p["k"]][i] for i in idx) / len(idx)

    def breaks(self):
        vals = sorted(c for p in self.S["parts"] for i in range(self.NS) if (c := self.cell(p, i)) is not None)
        def pct(q):
            k = (len(vals) - 1) * q
            f = int(k)
            return vals[f] + (vals[min(f + 1, len(vals) - 1)] - vals[f]) * (k - f)
        return [round(pct(q), 3) for q in (0.2, 0.4, 0.6, 0.8)]

    # ---------------------------------------------------------------- DAX pieces
    def met(self, t):
        """the metric over a table expression t of fact rows (rows with no data never count, never as zero)"""
        F = self.F
        live = f"FILTER ( {t}, NOT ISBLANK ( {F}[Value] ) )"
        if self.m["kind"] == "ratio":
            return f"DIVIDE ( SUMX ( {live}, {F}[Value] ), SUMX ( {live}, {F}[Base] ) )"
        return f"AVERAGEX ( {live}, {F}[Value] )"

    def fmt(self, x, short=False):
        d = self.m["digits"]
        if self.m["fmt"] == "pct":
            return f'FORMAT ( {x}, "0.{"0" * d}%", "en-US" )' if d else f'FORMAT ( {x}, "0%", "en-US" )'
        f = f'FORMAT ( {x}, "#,0{"." + "0" * d if d else ""}", "en-US" )'
        return f if short or not self.m["unit"] else f + f' & " {self.m["unit"]}"'

    def ramp(self, v):
        R, ND = self.th["ramp"], self.th["nodata"]
        return ("SWITCH ( TRUE (), ISBLANK ( " + v + f" ), \"{ND}\", " +
                ", ".join(f"{v} < _b{i + 1}, \"{c}\"" for i, c in enumerate(R[:-1])) + f", \"{R[-1]}\" )")

    def breaks_dax(self):
        F = self.F
        cell = f"DIVIDE ( {F}[Value], {F}[Base] )" if self.m["kind"] == "ratio" else f"{F}[Value]"
        cells = f"ADDCOLUMNS ( FILTER ( CALCULATETABLE ( {F}, REMOVEFILTERS ( {F} ) ), NOT ISBLANK ( {F}[Value] ) ), \"@i\", {cell} )"
        return "\n".join(f"VAR _b{i} = ROUND ( PERCENTILEX.INC ( {cells}, [@i], {q} ), 4 )" for i, q in enumerate((0.2, 0.4, 0.6, 0.8), 1))

    def flag_expr(self, v):
        fl = self.S.get("flag")
        if not fl:
            return "FALSE ()"
        return f"( NOT ISBLANK ( {v} ) && {v} {fl['op']} {fl['value']} )"

    def row_dax(self):
        P, F, S = self.P, self.F, self.S
        slotcols = f"REMOVEFILTERS ( {F}[Slot] ), REMOVEFILTERS ( {F}[SlotLabel] ), REMOVEFILTERS ( {F}[Period] )"
        mk = self.met(F)
        fmtv = self.fmt("_v")
        return self.breaks_dax() + f"""
VAR _k = SELECTEDVALUE ( {P}[Key] )
VAR _in = CALCULATE ( COUNTROWS ( {F} ), KEEPFILTERS ( TREATAS ( {{ _k }}, {F}[Key] ) ) ) > 0
VAR _v = CALCULATE ( {mk}, KEEPFILTERS ( TREATAS ( {{ _k }}, {F}[Key] ) ) )
VAR _s = IF ( NOT _in, "f", IF ( ISBLANK ( _v ), "n", "v" ) )
VAR _name = SUBSTITUTE ( SELECTEDVALUE ( {P}[Name] ), "'", "&#39;" )
RETURN
    "<i class='ts-d' data-k='" & _k & "' data-n='" & _name
        & "' data-g='" & SELECTEDVALUE ( {P}[Shape] )
        & "' data-l='" & SELECTEDVALUE ( {P}[Label] )
        & "' data-v='" & IF ( _s = "v", FORMAT ( _v, "0.0#####", "en-US" ) )
        & "' data-f='" & IF ( _s = "v", {fmtv} )
        & "' data-t='" & SELECTEDVALUE ( {P}[Group] ) & " · " & SELECTEDVALUE ( {P}[Kind] )
        & "' data-q='" & CONCATENATEX ( GENERATESERIES ( 1, {self.NS}, 1 ),
            VAR _m = [Value]
            VAR _o = CALCULATE ( {mk}, KEEPFILTERS ( TREATAS ( {{ _k }}, {F}[Key] ) ), {F}[Slot] = _m, {slotcols} )
            RETURN IF ( ISBLANK ( _o ), "", FORMAT ( _o, "0.0####", "en-US" ) ), ",", [Value], ASC )
        & "' data-x='" & IF ( _s = "v" && {self.flag_expr("_v")}, "1", "0" )
        & "' data-s='" & _s
        & "' data-b='" & FORMAT ( _b1, "0.####", "en-US" ) & "," & FORMAT ( _b2, "0.####", "en-US" ) & "," & FORMAT ( _b3, "0.####", "en-US" ) & "," & FORMAT ( _b4, "0.####", "en-US" ) & "'></i>\""""

    # ---------------------------------------------------------------- tables
    def part_tmdl(self):
        P, S = self.P, self.S
        rows = ",\n".join("\t\t\t\t\t\t{" + ", ".join([
            dax_str(p["k"]), dax_str(p.get("n", p["k"])), dax_str(p.get("l", p["k"])), dax_str(p["grp"]), dax_str(p.get("kind", "")),
            dax_str(json.dumps(self.shape(p), separators=(",", ":"))), str(p.get("cap", 1))]) + "}" for p in S["parts"])
        m = (measure(P, f"{self.T} Row", self.row_dax(), None, "HTML") + measure(P, f"{self.T} Shell", self.shell_dax(), None, "HTML")
             + measure(P, f"{self.T} Iso", self.iso_dax(), None, "HTML"))
        cols = "".join(column(P, c, t, f) for c, t, f in (("Key", "string", None), ("Name", "string", None), ("Label", "string", None),
                                                           ("Group", "string", None), ("Kind", "string", None), ("Shape", "string", None),
                                                           ("Cap", "double", "#,0.##")))
        return (f"table {P}\n\tlineageTag: {self.tag(P)}\n\n" + m + cols +
                f"\tpartition {P} = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tDATATABLE (\n"
                "\t\t\t\t\t\"Key\", STRING, \"Name\", STRING, \"Label\", STRING, \"Group\", STRING, \"Kind\", STRING, \"Shape\", STRING, \"Cap\", DOUBLE,\n"
                f"\t\t\t\t\t{{\n{rows}\n\t\t\t\t\t}}\n\t\t\t\t)\n\n")

    def shape(self, p):
        g = dict(p["g"])
        if g.get("e") == "fill" and "max" not in g:
            g["max"] = 1 if self.m["kind"] == "ratio" else p.get("cap", 1)
        return g

    def fact_tmdl(self):
        F, S = self.F, self.S
        rows = []
        for p in S["parts"]:
            for i in range(self.NS):
                v = S["values"][p["k"]][i]
                rows.append("\t\t\t\t\t\t\t{" + ", ".join([dax_str(p["k"]), dax_str(p["grp"]), dax_str(p.get("kind", "")), str(i + 1),
                                                         dax_str(self.labels[i]), dax_str(self.period[i]), "0" if v is None else "1",
                                                         "0" if v is None else repr(round(v, 6)), repr(round(self.base(p, i), 6))]) + "}")
        cols = (column(F, "Key", "string") + column(F, "Group", "string") + column(F, "Kind", "string") + column(F, "Slot", "int64", "0") +
                column(F, "SlotLabel", "string").replace("\t\tsummarizeBy: none\n", "\t\tsummarizeBy: none\n\t\tsortByColumn: Slot\n") +
                column(F, "Period", "string") + column(F, "Value", "double", "#,0.####") + column(F, "Base", "double", "#,0.####"))
        return (f"table {F}\n\tlineageTag: {self.tag(F)}\n\n" + cols +
                f"\tpartition {F} = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tSELECTCOLUMNS (\n\t\t\t\t\tDATATABLE (\n"
                "\t\t\t\t\t\t\"Key\", STRING, \"Group\", STRING, \"Kind\", STRING, \"Slot\", INTEGER, \"SlotLabel\", STRING, \"Period\", STRING, \"Has\", INTEGER, \"V\", DOUBLE, \"Base\", DOUBLE,\n"
                "\t\t\t\t\t\t{\n" + ",\n".join(rows) + "\n\t\t\t\t\t\t}\n\t\t\t\t\t),\n"
                "\t\t\t\t\t\"Key\", [Key], \"Group\", [Group], \"Kind\", [Kind], \"Slot\", [Slot], \"SlotLabel\", [SlotLabel], \"Period\", [Period],\n"
                "\t\t\t\t\t\"Value\", IF ( [Has] = 0, BLANK (), [V] ), \"Base\", [Base]\n\t\t\t\t)\n\n")

    # ---------------------------------------------------------------- layout (1920 x 1080 design canvas)
    def layout(self):
        S, M, G = self.S, 24, 16
        L = {"M": M, "G": G}
        L["HEADER"] = (M, M, 1872, 72)
        L["SLOT_B"] = (1920 - M - 220, M + 16, 220, 40)
        L["SLOT_A"] = (L["SLOT_B"][0] - G - 220, M + 16, 220, 40)
        L["KPI_Y"], L["KPI_H"] = 112, 124
        by = L["KPI_Y"] + L["KPI_H"] + G
        bh = 1080 - M - by
        ng = len(self.groups)
        mix_h = 60 + 38 * min(ng, 8) + 8
        if S.get("layout", "center") == "center":           # a wide subject: the model in the middle, panels hug both sides
            colw = 440
            cx, cw = M + colw + G, 1920 - 2 * M - 2 * colw - 2 * G
            rx = cx + cw + G
            hh = S.get("hero_h", 456)
            L["HERO"] = (cx, by, cw, hh)
            L["HEAT"] = (cx, by + hh + G, cw, bh - hh - G)
            L["MIX"] = (M, by, colw, mix_h)
            L["RANK"] = (M, by + mix_h + G, colw, bh - mix_h - G)
            L["TREND"] = (rx, by, colw, 420)
            L["EXC"] = (rx, by + 420 + G, colw, bh - 420 - G)
        else:                                               # a tall subject: the model on the left, two columns of panels
            hw = S.get("hero_w", 520)
            L["HERO"] = (M, by, hw, bh)
            ax = M + hw + G
            cwid = (1920 - M - ax - G) // 2
            bx = ax + cwid + G
            L["TREND"] = (ax, by, cwid, 340)
            L["HEAT"] = (ax, by + 340 + G, cwid, bh - 340 - G)
            L["MIX"] = (bx, by, cwid, mix_h)
            exc_h = 250
            L["RANK"] = (bx, by + mix_h + G, cwid, bh - mix_h - exc_h - 2 * G)
            L["EXC"] = (bx, by + bh - exc_h, cwid, exc_h)
        hx, hy, hw2, hh2 = L["HERO"]
        L["SCENE"] = (hx - 8, hy - 8, hw2 + 16, hh2 - 18) if S.get("frameless", True) else (hx + 1, hy + 52, hw2 - 2, hh2 - 53)
        L["RANK_N"] = (L["RANK"][3] - 64) // 28
        return L

    # ---------------------------------------------------------------- the shell (Secure, live DAX)
    def css(self, L):
        th, NS, ng = self.th, self.NS, len(self.groups)
        glow = th.get("glow", "rgba(0,0,0,0)")
        hx = L["HEADER"]
        return (
            f".sc{{position:relative;line-height:normal;font-size:16px;width:1920px;height:1080px;zoom:min(calc(100vw / 1920px),calc(100vh / 1080px));"
            f"overflow:hidden;box-sizing:border-box;font-family:'Segoe UI',sans-serif;color:{th['tx']};background-color:{th['bg']};"
            f"background-image:radial-gradient(ellipse 52% 46% at 50% 40%,{glow},transparent 70%),linear-gradient({th['grid']} 1px,transparent 1px),linear-gradient(90deg,{th['grid']} 1px,transparent 1px);"
            "background-size:auto,32px 32px,32px 32px}"
            ".sc *{box-sizing:border-box}"
            f".pn{{position:absolute;background-color:{th['panel']};border:1px solid {th['line']};border-radius:10px}}"
            f".pn.hot{{border-top:3px solid {th['accent']}}}"
            ".pt{position:absolute;top:14px;left:20px;right:20px;display:flex;justify-content:space-between;align-items:baseline;gap:12px}"
            f".pt b{{font-size:20px;font-weight:600;white-space:nowrap}}.pt span{{font-size:14px;color:{th['tx2']};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            f".hdr{{position:absolute;left:{hx[0]}px;top:{hx[1]}px;width:{L['SLOT_A'][0] - hx[0] - L['G']}px;height:{hx[3]}px;display:flex;align-items:center;gap:18px}}"
            f".hdr h1{{margin:0;font-size:28px;font-weight:700;white-space:nowrap}}.hdr p{{margin:3px 0 0;font-size:14px;color:{th['tx2']};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            f".mk{{width:46px;height:46px;flex:none;border-radius:12px;background-color:{th['accent']};color:{th['on']};display:flex;align-items:center;justify-content:center;font-weight:700;font-size:16px}}"
            f".sl{{position:absolute;font-size:13px;color:{th['tx2']}}}"
            ".kp{position:absolute;padding:14px 18px}"
            f"{KPI_ICON_CSS}.kp .l{{font-size:15px;color:{th['tx2']};display:flex;align-items:center}}"
            ".kp .v{font-size:46px;font-weight:700;line-height:1.08;margin-top:4px;font-variant-numeric:tabular-nums;white-space:nowrap}"
            f".kp .u{{font-size:15px;color:{th['tx2']};margin:0 6px;font-weight:400}}"
            f".kp .c{{font-size:14px;color:{th['tx2']};margin-top:4px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            f".up{{color:{th['up']};font-weight:600}}.dn{{color:{th['down']};font-weight:600}}"
            ".hero{position:absolute}"
            f".lgd{{position:absolute;left:0;right:0;bottom:2px;display:flex;justify-content:center;gap:16px;font-size:13px;color:{th['tx2']};white-space:nowrap}}"
            ".lgd i{display:inline-block;width:12px;height:12px;border-radius:3px;margin:0 6px;vertical-align:-1px}"
            ".bx{position:absolute;left:20px;right:20px;top:52px;bottom:14px}"
            f".mr{{display:flex;align-items:center;gap:10px;height:38px;font-size:15px;border-bottom:1px solid {th['line']}}}.mr .n{{width:130px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            f".mr .b{{flex:1;height:10px;background-color:{th['grid']};border-radius:3px;overflow:hidden}}.mr .b u{{display:block;height:100%}}"
            f".mr .v{{width:88px;text-align:end;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}}.mr .a{{width:70px;text-align:end;color:{th['tx2']};font-size:14px}}"
            f".rr{{display:flex;align-items:center;gap:10px;height:28px;font-size:15px;border-bottom:1px solid {th['line']}}}"
            f".rr .k{{width:70px;font-family:Consolas,monospace;font-size:14px;color:{th['tx2']};white-space:nowrap;overflow:hidden}}.rr .n{{width:150px;color:{th['tx2']};white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            ".rr i{width:12px;height:12px;border-radius:3px;flex:none}"
            f".rr .b{{flex:1;height:8px;background-color:{th['grid']};border-radius:2px;overflow:hidden}}.rr .b u{{display:block;height:100%}}"
            ".rr .v{width:84px;text-align:end;font-weight:600;font-variant-numeric:tabular-nums;white-space:nowrap}"
            f".ex{{display:flex;gap:10px;align-items:flex-start;padding:6px 0;border-bottom:1px solid {th['line']};font-size:15px}}"
            f".ex i{{width:8px;height:8px;border-radius:50%;margin-top:7px;flex:none}}.ex small{{display:block;color:{th['tx2']};font-size:14px;margin-top:1px}}"
            f".hg{{position:absolute;left:20px;right:20px;top:54px;bottom:36px;display:grid;grid-template-columns:128px repeat({NS},1fr);grid-template-rows:repeat({ng},1fr);gap:2px}}"
            f".hg i{{display:block;border-radius:2px}}.hg b{{font-weight:400;font-size:13px;color:{th['tx2']};align-self:center;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}"
            f".hm{{position:absolute;left:150px;right:20px;bottom:10px;display:grid;grid-template-columns:repeat({NS},1fr);gap:2px;font-size:13px;color:{th['tx2']};text-align:center;white-space:nowrap}}"
            "@keyframes gx{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
            ".mr .b u,.rr .b u{transform-origin:left;animation:gx .9s cubic-bezier(.16,1,.3,1) .2s both}"
            "@keyframes gy{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
            ".br rect.bar{transform-box:fill-box;transform-origin:bottom;animation:gy .8s cubic-bezier(.16,1,.3,1) .1s both}"
        )

    def shell_dax(self):
        S, th, T, P, F, L = self.S, self.th, self.T, self.P, self.F, self.layout()
        M, G, NS = L["M"], L["G"], self.NS
        tx = {**{"kpi_metric": self.m["name"], "kpi_parts": f"{S.get('part_plural', 'Parts').capitalize()} in view",
                 "kpi_worst": "Weakest " + S.get("part_name", "part") if self.m["good"] == "high" else "Highest " + S.get("part_name", "part"),
                 "kpi_flag": "Flagged", "kpi_slots": f"{S['slots'].get('plural', 'Slots').capitalize()} in view", "kpi_cov": "Data coverage",
                 "hero": S.get("hero_title", "The model"), "mix": f"{self.m['name']} by {S.get('group_name', 'group').lower()}",
                 "rank": ("Weakest " if self.m["good"] == "high" else "Highest ") + S.get("part_plural", "parts"),
                 "heat": f"{self.m['name']} · {S.get('group_name', 'group').lower()} × {S['slots'].get('name', 'slot').lower()}",
                 "trend": f"{self.m['name']} by {S['slots'].get('name', 'slot').lower()}", "exc": "Exceptions",
                 "nodata": "no data", "vs": "vs all", "of": "of", "none": "Nothing in view", "gapsmall": "shown grey, not counted as zero"},
              **S.get("text", {})}
        q = lambda s: s.replace('"', '""')
        kw = (1872 - 5 * G) / 6
        kx = lambda i: round(M + i * (kw + G))
        pos = lambda r: f"left:{r[0]}px;top:{r[1]}px;width:{r[2]}px;height:{r[3]}px"
        R = th["ramp"]
        pct = self.m["fmt"] == "pct"
        icons = S.get("kpi_icons", ["chart", "list", "tag", "alert", "clock", "check"])
        kpi = lambda i, label, value, unit, comp: (
            f"""& "<div class='pn kp' style='left:{kx(i)}px;top:{L['KPI_Y']}px;width:{round(kw)}px;height:{L['KPI_H']}px'><div class='l'>{kpi_chip(icons[i], th['accent'], th['soft'], th['panel'])}{label}</div>"""
            f"""<div class='v'>" & {value} & "<span class='u'>{unit}</span></div><div class='c'>" & {comp} & "</div></div>\"\n""")
        good_up = self.m["good"] == "high"
        if pct:
            delta = (f"""IF ( ISBLANK ( _v ) || ISBLANK ( _vA ), "–", "<span class='" & IF ( ABS ( _v - _vA ) < 0.0005, "", IF ( ( _v > _vA ) = {str(good_up).upper()}, "dn", "up" ) ) & "'>" """
                     f"""& FORMAT ( ( _v - _vA ) * 100, "+0.0;-0.0;0.0", "en-US" ) & " pts</span> {tx['vs']}" )""")
        else:
            delta = (f"""IF ( ISBLANK ( _v ) || ISBLANK ( _vA ) || _vA = 0, "–", "<span class='" & IF ( ABS ( _v / _vA - 1 ) < 0.0005, "", IF ( ( _v > _vA ) = {str(good_up).upper()}, "dn", "up" ) ) & "'>" """
                     f"""& FORMAT ( _v / _vA - 1, "+0.0%;-0.0%;0.0%", "en-US" ) & "</span> {tx['vs']}" )""")
        order = "ASC" if good_up else "DESC"
        fl = S.get("flag")
        ug = S.get("group_name", "Group")
        heat_rows = []
        for g in self.groups:
            heat_rows.append(
                f""""<b>{g}</b>" & CONCATENATEX ( GENERATESERIES ( 1, {NS}, 1 ),
                VAR _sl = [Value]
                VAR _c = FILTER ( _all, {F}[Group] = "{g}" && {F}[Slot] = _sl )
                VAR _o = {self.met("_c")}
                RETURN "<i title='" & IF ( ISBLANK ( _o ), "{tx['nodata']}", {self.fmt("_o")} ) & "' style='background-color:" & {self.ramp("_o")} & IF ( [Value] IN _selS && "{g}" IN _selG, "", ";opacity:.2" ) & "'></i>",
                "", [Value], ASC )""")
        tick_every = S["slots"].get("every", max(1, round(NS / 8)))
        tr = L["TREND"]
        bw, bh = tr[2] - 40, tr[3] - 120
        hero = L["HERO"]
        legend = "".join(
            f"""& "<span><i style='background-color:{R[i]}'></i>" & {lab} & "</span>\"\n    """ for i, lab in enumerate(
                [f'"&lt; " & {self.fmt("_b1", True)}'] + [f'{self.fmt(f"_b{i}", True)} & "–" & {self.fmt(f"_b{i + 1}", True)}' for i in range(1, 4)] +
                [f'"≥ " & {self.fmt("_b4", True)}']))
        flag_lg = f"<span><i style='background-color:transparent;border:1px solid {th['flag']}'></i>{fl['text']}</span>" if fl else ""
        return self.breaks_dax() + f"""
VAR _all = CALCULATETABLE ( {F}, REMOVEFILTERS ( {F} ) )
VAR _span = CALCULATETABLE ( {F}, REMOVEFILTERS ( {F}[Slot] ), REMOVEFILTERS ( {F}[SlotLabel] ), REMOVEFILTERS ( {F}[Period] ) )
VAR _selS = VALUES ( {F}[Slot] )
VAR _selG = VALUES ( {F}[Group] )
VAR _ns = COUNTROWS ( _selS ) + 0
VAR _v = {self.met(F)}
VAR _vA = CALCULATE ( {self.met(F)}, REMOVEFILTERS ( {F} ) )
VAR _nP = DISTINCTCOUNT ( {F}[Key] ) + 0
VAR _nPA = CALCULATE ( DISTINCTCOUNT ( {F}[Key] ), REMOVEFILTERS ( {F} ) )
VAR _rowsN = COUNTROWS ( {F} ) + 0
VAR _gapsT = FILTER ( {F}, ISBLANK ( {F}[Value] ) )
VAR _cov = DIVIDE ( _rowsN - COUNTROWS ( _gapsT ), _rowsN )
VAR _gTxt = IF ( ISFILTERED ( {F}[Group] ), CONCATENATEX ( VALUES ( {F}[Group] ), {F}[Group], ", ", {F}[Group], ASC ), "{S.get('all_groups', 'All ' + ug.lower() + 's')}" )
VAR _pTxt = IF ( ISFILTERED ( {F}[Period] ), CONCATENATEX ( VALUES ( {F}[Period] ), {F}[Period], ", ", {F}[Period], ASC ), "{S.get('all_periods', 'All periods')}" )
VAR _parts =
    ADDCOLUMNS (
        VALUES ( {F}[Key] ),
        "@v", CALCULATE ( {self.met(F)} ),
        "@n", LOOKUPVALUE ( {P}[Name], {P}[Key], {F}[Key] ),
        "@g", CALCULATE ( MAX ( {F}[Group] ) ),
        "@gap", CALCULATE ( CONCATENATEX ( FILTER ( {F}, ISBLANK ( {F}[Value] ) ), {F}[SlotLabel], ", ", {F}[Slot], ASC ) )
    )
VAR _live = FILTER ( _parts, NOT ISBLANK ( [@v] ) )
VAR _worst = TOPN ( 1, _live, [@v], {order}, {F}[Key], ASC )
VAR _wV = MAXX ( _worst, [@v] )
VAR _wN = MAXX ( _worst, [@n] )
VAR _flagT = FILTER ( _live, {self.flag_expr("[@v]")} )
VAR _gapP = FILTER ( _parts, NOT ISBLANK ( [@gap] ) )
VAR _nFlag = COUNTROWS ( _flagT ) + 0
VAR _nGap = COUNTROWS ( _gapP ) + 0
VAR _groups = ADDCOLUMNS ( VALUES ( {F}[Group] ), "@v", CALCULATE ( {self.met(F)} ), "@n", CALCULATE ( DISTINCTCOUNT ( {F}[Key] ) ) )
VAR _gMax = MAXX ( _groups, [@v] )
VAR _pMax = MAXX ( _live, [@v] )
VAR _groupRows =
    CONCATENATEX (
        TOPN ( 8, _groups, IF ( ISBLANK ( [@v] ), -1E9, [@v] ), DESC, {F}[Group], ASC ),
        "<div class='mr'><span class='n'>" & {F}[Group] & "</span><span class='b'><u style='width:" & FORMAT ( IF ( ISBLANK ( [@v] ), 0, DIVIDE ( [@v], _gMax ) ) * 100, "0.0", "en-US" ) & "%;background-color:" & {self.ramp("[@v]")} & "'></u></span>"
            & "<span class='v'>" & IF ( ISBLANK ( [@v] ), "{tx['nodata']}", {self.fmt("[@v]")} ) & "</span><span class='a'>" & [@n] & "</span></div>",
        "", IF ( ISBLANK ( [@v] ), -1E9, [@v] ), DESC, {F}[Group], ASC
    )
VAR _rank =
    CONCATENATEX (
        TOPN ( {L['RANK_N']}, _live, [@v], {order}, {F}[Key], ASC ),
        "<div class='rr'><span class='k'>" & {F}[Key] & "</span><i style='background-color:" & {self.ramp("[@v]")} & "'></i><span class='n'>" & [@n] & "</span>"
            & "<span class='b'><u style='width:" & FORMAT ( DIVIDE ( [@v], _pMax ) * 100, "0.0", "en-US" ) & "%;background-color:" & {self.ramp("[@v]")} & "'></u></span>"
            & "<span class='v'>" & {self.fmt("[@v]")} & "</span></div>",
        "", [@v], {order}, {F}[Key], ASC
    )
VAR _mt =
    ADDCOLUMNS (
        GENERATESERIES ( 1, {NS}, 1 ),
        "@v", VAR _sl = [Value] RETURN {self.met("FILTER ( _span, " + F + "[Slot] = _sl )")},
        "@on", [Value] IN _selS
    )
VAR _tMax = MAXX ( _mt, [@v] )
VAR _bars =
    CONCATENATEX (
        _mt,
        VAR _x = ( [Value] - 1 ) * {bw} / {NS} + 2
        VAR _h = IF ( ISBLANK ( [@v] ), 0, DIVIDE ( [@v], _tMax ) * {bh} )
        RETURN "<rect class='bar' x='" & FORMAT ( _x, "0.0", "en-US" ) & "' y='" & FORMAT ( {bh} - _h, "0.0", "en-US" ) & "' width='" & FORMAT ( {bw} / {NS} - 4, "0.0", "en-US" )
            & "' height='" & FORMAT ( _h, "0.0", "en-US" ) & "' rx='2' fill='" & {self.ramp("[@v]")} & "'" & IF ( [@on], "", " opacity='.25'" ) & "/>",
        "", [Value], ASC
    )
VAR _excRows =
    CONCATENATEX (
        TOPN ( 3, _flagT, [@v], {order}, {F}[Key], ASC ),
        "<div class='ex'><i style='background-color:{th['flag']}'></i><div><b>" & [@n] & "</b> · " & {self.fmt("[@v]")}
            & "<small>{fl['text'] if fl else ''} · " & [@g] & "</small></div></div>",
        "", [@v], {order}, {F}[Key], ASC
    )
    & CONCATENATEX (
        TOPN ( 3, _gapP, {F}[Key], ASC ),
        "<div class='ex'><i style='background-color:{th['nodata']}'></i><div><b>" & [@n] & "</b> has no data for " & [@gap]
            & "<small>{tx['gapsmall']}</small></div></div>",
        "", {F}[Key], ASC
    )
RETURN
    "<div class='sc' lang='{self.lang}' dir='{self.dir}'><style>{q(self.css(L))}</style>"
    & "<div class='hdr'><span class='mk'>{S.get('monogram', T[:2].upper())}</span><div><h1>{S['title']}</h1><p>" & _gTxt & " · " & _pTxt & " · {S.get('subtitle', '')}</p></div></div>"
    & "<span class='sl' style='left:{L['SLOT_A'][0]}px;top:{M - 2}px'>{ug}</span><span class='sl' style='left:{L['SLOT_B'][0]}px;top:{M - 2}px'>{S['slots'].get('period_name', 'Period')}</span>"
    {kpi(0, tx['kpi_metric'], f'IF ( ISBLANK ( _v ), "–", {self.fmt("_v", True)} )', "" if pct else self.m["unit"], delta)}
    {kpi(1, tx['kpi_parts'], "_nP", f"{tx['of']} \" & _nPA & \"", '"' + str(len(self.groups)) + ' ' + ug.lower() + 's in the model"')}
    {kpi(2, tx['kpi_worst'], f'IF ( ISBLANK ( _wV ), "–", {self.fmt("_wV", True)} )', "" if pct else self.m["unit"], 'IF ( ISBLANK ( _wV ), "–", _wN )')}
    {kpi(3, tx['kpi_flag'], "_nFlag", "", '"' + (fl['text'] if fl else 'no flag rule') + '"')}
    {kpi(4, tx['kpi_slots'], "_ns", f"{tx['of']} {NS}", "_pTxt")}
    {kpi(5, tx['kpi_cov'], 'IF ( _rowsN = 0, "–", FORMAT ( _cov, "0.0%", "en-US" ) )', "", '_nGap & " with gaps · grey in 3D"')}
    & "<div class='hero' style='{pos(hero)}'>"
    & "<div class='lgd'><span>{self.m['name']}</span>"
    {legend}& "<span><i style='background-color:{th['nodata']}'></i>{tx['nodata']}</span>{flag_lg}</div></div>"
    & "<div class='pn hot' style='{pos(tr)}'><div class='pt'><b>{tx['trend']}</b><span>" & IF ( ISBLANK ( _tMax ), "", "peak " & {self.fmt("_tMax")} ) & "</span></div>"
    & "<svg class='br' style='position:absolute;left:20px;top:64px;overflow:visible' width='{bw}' height='{bh + 30}' viewBox='0 0 {bw} {bh + 30}'>"
    & _bars & "{''.join(f"<text x='{(i * bw / NS) + (bw / NS) / 2:.1f}' y='{bh + 20}' fill='{th['tx2']}' font-size='13' text-anchor='middle'>{self.labels[i]}</text>" for i in range(0, NS, tick_every))}</svg></div>"
    & "<div class='pn hot' style='{pos(L['HEAT'])}'><div class='pt'><b>{tx['heat']}</b><span>scale as in 3D</span></div><div class='hg'>"
        & {chr(10).join("        & " + h if i else h for i, h in enumerate(heat_rows))}
    & "</div><div class='hm'>{''.join(f"<span>{self.labels[i] if i % tick_every == 0 else ''}</span>" for i in range(NS))}</div></div>"
    & "<div class='pn hot' style='{pos(L['MIX'])}'><div class='pt'><b>{tx['mix']}</b><span>{S.get('part_plural', 'parts')}</span></div><div class='bx'>" & IF ( _nP = 0, "<div class='mr'>{tx['none']}</div>", _groupRows ) & "</div></div>"
    & "<div class='pn' style='{pos(L['RANK'])}'><div class='pt'><b>{tx['rank']}</b><span>{self.m['name'].lower()} in view</span></div><div class='bx'>" & IF ( _nP = 0, "<div class='rr'>{tx['none']}</div>", _rank ) & "</div></div>"
    & "<div class='pn' style='{pos(L['EXC'])}'><div class='pt'><b>{tx['exc']}</b><span>" & _nFlag & " flagged · " & _nGap & " with gaps</span></div><div class='bx'>"
    & IF ( _nFlag + _nGap = 0, "<div class='ex'><div>{tx['none']}<small>{fl['text'] if fl else ''}</small></div></div>", _excRows ) & "</div></div>"
    & "</div>\""""

    # ---------------------------------------------------------------- isometric picture (Secure)
    def iso_dax(self):
        return iso.measure_dax(self)

    # ---------------------------------------------------------------- 3D body (Regular)
    def cfg(self):
        S, th = self.S, self.th
        modes = S.get("modes") or ([{"id": "energy", "label": self.m["name"]}, {"id": "facade", "label": S.get("real_label", "Real")}] +
                                   ([{"id": "photo", "label": "Photo"}] if S.get("plate") else []))
        C = {
            "dir": self.dir, "title": self.m["name"], "unit": self.m.get("unit", ""), "noData": S.get("text", {}).get("nodata", "No data"),
            "filtered": "Outside filter", "ramp": th["ramp"], "noDataColor": th["nodata"], "legend": False,
            "bg": th["bg"], "ground": "#000000", "grid": "none", "transparent": True, "shadowOpacity": 0.3 if not th["dark"] else 0.45,
            "fogColor": th["bg"], "fogNear": 2.4, "fogFar": 4.2,
            "edge": th["tx"], "edgeOpacity": 0.22 if not th["dark"] else 0.3, "ghostColor": th["tx3"], "ghostOpacity": 0.1, "ghostEdgeOpacity": 0.25,
            "staticEdge": th["tx"], "staticEdgeOpacity": 0.16 if not th["dark"] else 0.22,
            "shellColor": "#ffffff" if not th["dark"] else "#9fb3c8", "shellOpacity": 0.16,
            "toneMap": False, "sun": 1.45, "hemi": 1.15, "floorGap": 0, "mullion": 0, "flagEdge": th["flag"],
            "modes": modes, "mode": S.get("mode", modes[0]["id"]),
            "tipBg": th["panel"], "tipText": th["tx"],
            "pins": S.get("pins", {"n": 3, "order": "asc" if self.m["good"] == "high" else "desc"}),
            "pinFmt": "pct" if self.m["fmt"] == "pct" else "num", "pinDigits": self.m["digits"], "pinUnit": "" if self.m["fmt"] == "pct" else self.m.get("unit", ""),
            "scene": S.get("static", []), "lines": S.get("lines", []), "movers": S.get("movers", []), "materials": S.get("materials", {}),
            **S.get("camera", {}),
        }
        if S.get("timeline", True):
            C["timeline"] = {"labels": self.labels, "allLabel": S["slots"].get("all_label", "All"), "allNote": S["slots"].get("all_note", "the whole period"),
                             "meanLabel": "mean", "max": 1.0 if self.m["fmt"] == "pct" else max(
                                 [v for p in S["parts"] if (v := self.part_value(p)) is not None] or [1]) * 1.1,
                             "every": S["slots"].get("every", max(1, round(self.NS / 6))), "step": S["slots"].get("step", 1000)}
        if S.get("plate"):
            C["plate"] = S["plate"]
        if S.get("model"):
            mp = S["model"]
            raw = open(mp["path"], "rb").read()
            C["model"] = {"src": "data:model/gltf-binary;base64," + base64.b64encode(raw).decode(), **{k: v for k, v in mp.items() if k != "path"}}
        return C

    def body_template(self):
        th, L = self.th, self.layout()
        three = open(os.path.join(HERE, "dist", "three-lite.js"), encoding="utf-8").read()
        rt = open(os.path.join(HERE, "dist", "runtime.js"), encoding="utf-8").read()
        side = "left" if self.dir == "ltr" else "right"
        other = "right" if side == "left" else "left"
        modebg = "rgba(255,255,255,.9)" if not th["dark"] else "rgba(12,17,23,.82)"
        c = ("html,body{margin:0;height:100%;background:transparent;overflow:hidden}"
             "#ts-stage{position:relative;width:100vw;height:100vh;overflow:hidden;font-family:'Segoe UI',system-ui,sans-serif}"
             ".ts-d,.htmlViewerEntry{display:none!important}.ts-legend{display:none}"
             ".ts-tip{position:absolute;pointer-events:none;opacity:0;transition:opacity .12s;padding:10px 12px;border-radius:10px;"
             f"border:1px solid {th['line']};box-shadow:0 10px 30px rgba(0,0,0,.18);font-size:15px;display:flex;flex-direction:column;gap:3px;min-width:220px}}"
             ".ts-tip b{font-size:16px}"
             f".ts-modes{{position:absolute;top:18px;{side}:18px;display:flex;padding:3px;gap:3px;border-radius:8px;background:{modebg};border:1px solid {th['line']}}}"
             f".ts-mode{{font:600 14px 'Segoe UI',sans-serif;color:{th['tx2']};background:transparent;border:0;border-radius:6px;padding:7px 14px;cursor:pointer}}"
             f".ts-mode[aria-pressed=true]{{background:{th['accent']};color:{th['on']}}}"
             f".ts-tl{{position:absolute;top:12px;{other}:14px;width:min(560px,62%);height:62px;display:flex;align-items:center;gap:12px;padding:6px 10px;"
             f"background:{modebg};border:1px solid {th['line']};border-radius:12px;font-family:'Segoe UI',sans-serif;color:{th['tx']}}}"
             f".ts-play{{width:36px;height:36px;border-radius:10px;border:0;background:{th['accent']};color:{th['on']};display:flex;align-items:center;justify-content:center;cursor:pointer;flex:none}}"
             f".ts-now{{width:96px;flex:none}}.ts-now b{{display:block;font-size:20px;font-weight:700;font-variant-numeric:tabular-nums}}.ts-now small{{font-size:12px;color:{th['tx2']};white-space:nowrap}}"
             ".ts-strip{flex:1;height:46px;display:flex;align-items:flex-end;gap:2px;cursor:pointer;touch-action:none}"
             ".ts-strip i{flex:1;height:30px;position:relative;display:flex;align-items:flex-end;border-radius:2px}"
             ".ts-strip i u{display:block;width:100%;border-radius:2px}"
             f".ts-strip i.on{{outline:2px solid {th['tx']};outline-offset:1px}}"
             f".ts-strip em{{position:absolute;top:32px;left:0;font:400 11px 'Segoe UI',sans-serif;font-style:normal;color:{th['tx2']};white-space:nowrap}}"
             f".ts-all{{flex:none;font:600 13px 'Segoe UI',sans-serif;border:1px solid {th['line']};background:transparent;color:{th['tx2']};border-radius:8px;padding:6px 10px;cursor:pointer}}"
             f".ts-all[aria-pressed=true]{{background:{th['accent']};border-color:{th['accent']};color:{th['on']}}}")
        pinbg = "rgba(255,255,255,.95)" if not th["dark"] else th["panel"]
        if L["HERO"][1] and self.S.get("timeline", True):
            pass
        return ("<style>" + c + pin_css(pinbg, th["line"], th["tx"], th["tx2"], th["tx3"]) + PLATE_CSS + "</style>"
                f"<div id='ts-stage' dir='{self.dir}'></div>"
                "<script type='application/json' id='ts-cfg'>" + json.dumps(self.cfg(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + "</script>"
                "<script>if(!window.TS3){" + three + "\n}</script><script>" + rt + "</script>{{content}}")

    # ---------------------------------------------------------------- preview rows (what the Row measure returns), computed here
    def rows_html(self, group=None):
        b = self.breaks()
        out = []
        for p in self.S["parts"]:
            s = "f" if group and p["grp"] != group else None
            v = self.part_value(p)
            s = s or ("n" if v is None else "v")
            q = ",".join("" if (c := self.cell(p, i)) is None else f"{c:.5f}" for i in range(self.NS))
            fl = self.S.get("flag")
            x = "1" if s == "v" and fl and eval(f"{v} {fl['op']} {fl['value']}") else "0"
            f = "" if s != "v" else (f"{v * 100:.{self.m['digits']}f}%" if self.m["fmt"] == "pct" else f"{v:,.{self.m['digits']}f} {self.m['unit']}")
            g = json.dumps(self.shape(p), separators=(",", ":"))
            out.append(f"<div class='htmlViewerEntry'><i class='ts-d' data-k='{p['k']}' data-n='{p.get('n', p['k'])}' data-g='{g}' data-l='{p.get('l', p['k'])}' "
                       f"data-v='{'' if s != 'v' else round(v, 6)}' data-f='{f}' data-t='{p['grp']} · {p.get('kind', '')}' data-q='{q}' data-x='{x}' data-s='{s}' "
                       f"data-b='{','.join(str(x) for x in b)}'></i></div>")
        return "".join(out)

    def preview(self, out, group=None, size=None):
        L = self.layout()
        w, h = size or (L["SCENE"][2], L["SCENE"][3])
        th = self.th
        html = (f"<!doctype html><html><head><meta charset='utf-8'><style>body{{margin:0;background:{th['bg']}}}#frame{{width:{w}px;height:{h}px;position:relative}}</style></head><body><div id='frame'>"
                + self.body_template().replace("{{content}}", self.rows_html(group)).replace("height:100vh", f"height:{h}px").replace("width:100vw", f"width:{w}px") + "</div></body></html>")
        open(out, "w", encoding="utf-8").write(html)
        return out

    # ---------------------------------------------------------------- write into a PBIP
    def write(self, root):
        S, L, th = self.S, self.layout(), self.th
        name = [f for f in os.listdir(root) if f.endswith(".pbip")][0][:-5]
        sm = os.path.join(root, name + ".SemanticModel", "definition")
        rp = os.path.join(root, name + ".Report", "definition")
        open(os.path.join(sm, "tables", self.P + ".tmdl"), "w", encoding="utf-8").write(self.part_tmdl())
        open(os.path.join(sm, "tables", self.F + ".tmdl"), "w", encoding="utf-8").write(self.fact_tmdl())
        open(os.path.join(sm, "tables", self.T + "Draw.tmdl"), "w", encoding="utf-8").write(iso.draw_tmdl(self))
        mp = os.path.join(sm, "model.tmdl")
        model = open(mp, encoding="utf-8").read()
        for t in (self.P, self.F, self.T + "Draw"):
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
        if self.pid not in pages["pageOrder"]:
            pages["pageOrder"].insert(0, self.pid)
        pages["activePageName"] = self.pid
        json.dump(pages, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        bg = {"solid": {"color": lit(f"'{th['bg']}'")}}
        pre = S.get("prefix", self.pid[:3])

        def page(pid, display):
            pd = os.path.join(rp, "pages", pid)
            os.makedirs(pd, exist_ok=True)
            json.dump({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
                       "name": pid, "displayName": display, "displayOption": "FitToPage", "height": 1080, "width": 1920,
                       "objects": {"background": [{"properties": {"color": bg, "transparency": lit("0D")}}],
                                   "outspace": [{"properties": {"color": bg, "transparency": lit("0D")}}]}},
                      open(os.path.join(pd, "page.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
            return pd

        iso_id = self.pid + "iso"
        if S.get("iso_page", True) and iso_id not in pages["pageOrder"]:
            pages["pageOrder"].insert(pages["pageOrder"].index(self.pid) + 1, iso_id)
            json.dump(pages, open(pj, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        pdir = page(self.pid, S.get("page", self.pid))

        def visual(vid, r, z, t, body):
            d = os.path.join(pdir, "visuals", vid)
            os.makedirs(d, exist_ok=True)
            json.dump({"$schema": VC_SCHEMA, "name": vid, "position": {"x": r[0], "y": r[1], "z": z, "width": r[2], "height": r[3], "tabOrder": t},
                       "visual": body}, open(os.path.join(d, "visual.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

        visual(pre + "Shell", (0, 0, 1920, 1080), 0, 0, {
            "visualType": SECURE, "query": {"queryState": {"content": {"projections": [measure_field(self.P, f"{self.T} Shell")]}}},
            "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
        tpl = self.body_template()
        visual(pre + "Scene", L["SCENE"], 1000, 3, {
            "visualType": REGULAR,
            "query": {"queryState": {"content": {"projections": [measure_field(self.P, f"{self.T} Row")]},
                                     "sampling": {"projections": [column_field(self.P, "Key")]}}},
            "objects": {"templates": [{"properties": {"bodyTemplate": lit("'" + tpl.replace("'", "''") + "'"), "rowTemplate": lit("'{{row}}'")}}],
                        "contentFormatting": [{"properties": {"renderMode": lit("'reconcile'")}}]},
            "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
        for vid, slot, col, t in ((pre + "Grp", L["SLOT_A"], "Group", 1), (pre + "Per", L["SLOT_B"], "Period", 2)):
            visual(vid, slot, 2000 + t, t, {
                "visualType": "slicer",
                "query": {"queryState": {"Values": {"projections": [{**column_field(self.F, col), "active": True}]}}},
                "objects": {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
                            "items": [{"properties": {"fontColor": {"solid": {"color": lit(f"'{th['tx']}'")}},
                                                      "background": {"solid": {"color": lit(f"'{th['panel']}'")}}}}]},
                "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
        if S.get("iso_page", True):
            # the printable twin: the same shell and slicers, the drawn picture (Secure) where the 3D sits
            pdir = page(iso_id, S.get("page", self.pid) + " · drawn")
            ip = "i" + pre
            visual(ip + "Shell", (0, 0, 1920, 1080), 0, 0, {
                "visualType": SECURE, "query": {"queryState": {"content": {"projections": [measure_field(self.P, f"{self.T} Shell")]}}},
                "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
            hx, hy, hw, hh = L["HERO"]
            visual(ip + "Iso", (hx, hy, hw, hh - 26), 1000, 3, {
                "visualType": SECURE, "query": {"queryState": {"content": {"projections": [measure_field(self.P, f"{self.T} Iso")]}}},
                "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
            for vid, slot, col, t in ((ip + "Grp", L["SLOT_A"], "Group", 1), (ip + "Per", L["SLOT_B"], "Period", 2)):
                visual(vid, slot, 2000 + t, t, {
                    "visualType": "slicer",
                    "query": {"queryState": {"Values": {"projections": [{**column_field(self.F, col), "active": True}]}}},
                    "objects": {"data": [{"properties": {"mode": lit("'Dropdown'")}}], "header": [{"properties": {"show": lit("false")}}],
                                "items": [{"properties": {"fontColor": {"solid": {"color": lit(f"'{th['tx']}'")}},
                                                          "background": {"solid": {"color": lit(f"'{th['panel']}'")}}}}]},
                    "visualContainerObjects": chrome(), "drillFilterOtherVisuals": True})
            if self._iso[3]:
                print("  drawn view leaves out the glTF parts:", ", ".join(self._iso[3]))
        print(f"wrote {name}: {self.P} ({len(S['parts'])} parts, {len(self.groups)} groups), {self.F} ({len(S['parts']) * self.NS} rows); "
              f"page {self.pid}; 3D body {len(tpl) / 1024:.0f} KB")

    def queries(self, out_dir):
        F = self.F
        g0, p0 = self.groups[0], self.period[0]
        variants = {"all": None, "group": f'{F}[Group] = "{g0}"', "period": f'{F}[Period] = "{p0}"', "empty": f'{F}[Key] = "none"'}
        for meas, tag in ((self.shell_dax(), ""), (self.iso_dax(), "iso_")):
            expr = "\n".join("\t" + l for l in meas.strip("\n").split("\n"))
            for n, f in variants.items():
                ev = 'ROW ( "html", [Shell Test] )' if not f else f'CALCULATETABLE ( ROW ( "html", [Shell Test] ), {f} )'
                open(os.path.join(out_dir, f"q_{tag}{self.pid}_{n}.dax"), "w", encoding="utf-8").write(
                    f"DEFINE MEASURE {self.P}[Shell Test] =\n{expr}\nEVALUATE {ev}\n")
        print("queries:", out_dir, ", ".join(variants))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    sc = Scene(load(a[0]))
    if len(a) > 2 and a[1] == "--query":
        sc.queries(a[2])
    elif len(a) > 2 and a[1] == "--iso-preview":
        L = sc.layout()
        out, n = iso.preview(sc, a[2], a[3] if len(a) > 3 else None, (L["HERO"][2], L["HERO"][3] - 26))
        print("iso preview:", out, f"{n / 1024:.0f} KB")
    elif len(a) > 2 and a[1] == "--preview":
        print("preview:", sc.preview(a[2], a[3] if len(a) > 3 else None))
    else:
        sc.write(a[1] if len(a) > 1 else ".")
