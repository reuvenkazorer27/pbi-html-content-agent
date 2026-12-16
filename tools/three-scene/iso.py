# -*- coding: utf-8 -*-
"""The same scene drawn as a flat isometric picture, for the Secure edition (no script: exports to PDF/PowerPoint and
works in the Service, where the 3D visual cannot). Drawing method after the isometric illustration craft (a true 2:1
dimetric projection, every material in exactly three flat tones - top lightest, the +y face middle, the +x face darkest -
no gradients, no contour line, back-to-front order, one flat cast shadow per object), written here from scratch.

The picture is precomputed in Python as an ordered list of fragments (table <T>Draw: Ord, Key, Svg, AX, AY). Static
fragments carry their own colours; a part's fragment carries placeholders @0 @1 @2 (its three tones) that the measure
<T> Iso fills from the part's value in the current filter context, with the same fixed breaks as the 3D scene.
Parts bound to a glTF node cannot be drawn here (the model is not read in Python): they are left out and said so."""
import json, math

ZK = 1.2247          # one unit of height rises 1.2247 units on screen (30-degree elevation)


def _hex(c):
    c = c.lstrip("#")
    return [int(c[i:i + 2], 16) for i in (0, 2, 4)]


def shade(c, k):
    """the colour darkened by k (0..1); non-hex colours (rgba) pass through"""
    if not str(c).startswith("#") or len(c) != 7:
        return c
    r, g, b = _hex(c)
    return "#%02x%02x%02x" % tuple(max(0, round(v * (1 - k))) for v in (r, g, b))


def tones(c):
    return [c, shade(c, 0.13), shade(c, 0.27)]


class Proj:
    def __init__(self, rot=0, u=1.0):
        self.rot, self.u = math.radians(rot), u
        v = (1.0, 1.0, 1.0 / ZK)
        n = math.sqrt(sum(x * x for x in v))
        self.v = tuple(x / n for x in v)        # towards the viewer

    def turn(self, x, y):
        c, s = math.cos(self.rot), math.sin(self.rot)
        return x * c - y * s, x * s + y * c

    def p(self, x, y, z):
        x, y = self.turn(x, y)
        return ((x - y) * self.u, ((x + y) * self.u) / 2 - z * ZK * self.u)

    def world(self, x, y, z):
        x, y = self.turn(x, y)
        return (x, y, z)

    def depth(self, x, y, z):
        x, y = self.turn(x, y)
        return x * self.v[0] + y * self.v[1] + z * self.v[2]


# ---------------------------------------------------------------- shapes -> faces (world polygons, (x, y, z))
def _rot(c, a, pts):
    ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [(c[0] + x * ca - y * sa, c[1] + x * sa + y * ca, z) for x, y, z in pts]


def _ring(r, z, n):
    return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)]


def faces(g):
    """closed shapes give outward faces; open ones (vault) are flagged two-sided. Returns (faces, two_sided, lines)"""
    t, z, h = g["t"], g.get("z", 0), g.get("h", 0)
    F = []
    if t == "box":
        w, d = g["w"] / 2, g["d"] / 2
        b = [(-w, -d, z), (w, -d, z), (w, d, z), (-w, d, z)]
        tp = [(x, y, z + h) for x, y, _ in b]
        b, tp = _rot(g["c"], g.get("a", 0), b), _rot(g["c"], g.get("a", 0), tp)
        F.append(tp)
        F.append(list(reversed(b)))
        for i in range(4):
            j = (i + 1) % 4
            F.append([b[i], b[j], tp[j], tp[i]])
        return F, False, []
    if t == "ext":
        p = g["p"]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))
        if area < 0:
            p = list(reversed(p))
        b = [(x, y, z) for x, y in p]
        tp = [(x, y, z + h) for x, y in p]
        F.append(tp)
        F.append(list(reversed(b)))
        for i in range(len(p)):
            j = (i + 1) % len(p)
            F.append([b[i], b[j], tp[j], tp[i]])
        return F, False, []
    if t == "cyl":
        n = 20
        r1, r2 = g["r"], g.get("r2", g["r"])
        b = _rot(g["c"], 0, _ring(r1, z, n))
        tp = _rot(g["c"], 0, _ring(r2, z + h, n))
        if r2 > 0:
            F.append(tp)
        F.append(list(reversed(b)))
        for i in range(n):
            j = (i + 1) % n
            F.append([b[i], b[j], tp[j], tp[i]])
        return F, False, []
    if t == "lathe":
        n = 20
        rings = [_rot(g["c"], 0, _ring(max(r, 0.001), z + dy, n)) for r, dy in g["pr"]]
        for a, b2 in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                F.append([a[i], a[j], b2[j], b2[i]])
        if g["pr"][-1][0] > 0.01:
            F.append(rings[-1])
        if g["pr"][0][0] > 0.01:
            F.append(list(reversed(rings[0])))
        return F, False, []
    if t == "sph":
        n, m = 18, 9
        top = math.pi / 2 if g.get("half") else math.pi
        def P(i, k):
            th, ph = 2 * math.pi * i / n, top * k / m
            return (g["c"][0] + g["r"] * math.sin(ph) * math.cos(th), g["c"][1] + g["r"] * math.sin(ph) * math.sin(th), z + g["r"] * math.cos(ph))
        for k in range(m):
            for i in range(n):
                F.append([P(i, k + 1), P(i + 1, k + 1), P(i + 1, k), P(i, k)])
        return F, False, []
    if t == "vault":
        n, L, w2, rise = 14, g["l"] / 2, g["w"] / 2, g.get("rise", g["w"] / 2)
        arc = [(w2 * math.cos(math.pi * i / n), rise * math.sin(math.pi * i / n)) for i in range(n + 1)]
        for i in range(n):
            (y0, z0), (y1, z1) = arc[i], arc[i + 1]
            F.append(_rot(g["c"], g.get("a", 0), [(-L, y0, z + z0), (L, y0, z + z0), (L, y1, z + z1), (-L, y1, z + z1)]))
        return F, True, []
    if t == "tube":
        return [], False, [g["p"]]
    return [], False, []


def _normal(f):
    nx = ny = nz = 0.0
    for i in range(len(f)):
        a, b = f[i], f[(i + 1) % len(f)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    n = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
    return (nx / n, ny / n, nz / n)


def _hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


SUN = (0.55, -0.35)      # cast shadows fall this way on the ground, per metre of height


def render(pr, g, fills, opacity=1.0):
    """one object -> (svg fragment, depth, layer, bbox points). fills: 3 colours or placeholders"""
    F, two, lines = faces(g)
    out, pts2 = [], []
    for f in F:
        w = [pr.world(*q) for q in f]
        n = _normal(w)
        dot = sum(a * b for a, b in zip(n, pr.v))
        if dot <= 1e-6:
            if not two:
                continue
            n = tuple(-x for x in n)
        tone = 0 if n[2] > 0.55 else (1 if n[1] >= n[0] else 2)
        d = sum(pr.depth(*q) for q in f) / len(f)
        sp = [pr.p(*q) for q in f]
        pts2 += sp
        out.append((d, tone, sp))
    out.sort(key=lambda o: o[0])
    op = f" fill-opacity='{opacity:g}'" if opacity < 1 else ""
    svg = "".join(f"<path d='M{' L'.join(f'{x:.1f} {y:.1f}' for x, y in sp)}Z' fill='{fills[t]}' stroke='{fills[t]}' stroke-width='.5'{op}/>" for _, t, sp in out)
    for ln in lines:
        sp = [pr.p(x, y, z) for x, y, z in ln]
        pts2 += sp
        svg += (f"<polyline points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in sp)}' fill='none' stroke='{fills[2]}' "
                f"stroke-width='{max(0.8, g['r'] * 2 * pr.u):.1f}' stroke-linecap='round' stroke-linejoin='round'/>")
    allw = [q for f in F for q in f] + [tuple(q) for ln in lines for q in ln]
    if not allw:
        return "", 0, 0, []
    cx = sum(q[0] for q in allw) / len(allw)
    cy = sum(q[1] for q in allw) / len(allw)
    zs = [q[2] for q in allw]
    flat = max(zs) - min(zs) < 0.6 and min(zs) < 0.6
    d = pr.depth(cx, cy, (max(zs) + min(zs)) / 2)
    if flat:      # things lying on the ground: the higher one on top (a stand on the apron), then back to front
        d = round(max(zs), 2) * 1e5 + d
    return svg, d, 0 if flat else 1, pts2


def shadow(pr, g, color):
    F, _, _ = faces(g)
    if not F:
        return "", []
    w = [q for f in F for q in f]
    zs = [q[2] for q in w]
    if max(zs) - min(zs) < 0.6:
        return "", []
    ground = [(x + SUN[0] * z, y + SUN[1] * z) for x, y, z in w] + [(x, y) for x, y, z in w]
    hull = _hull([(round(x, 2), round(y, 2)) for x, y in ground])
    sp = [pr.p(x, y, 0) for x, y in hull]
    return f"<path d='M{' L'.join(f'{x:.1f} {y:.1f}' for x, y in sp)}Z' fill='{color}'/>", sp



PIECE = 30.0     # the drawing sorts whole objects by their centre: a long solid is cut into pieces this long first,
                 # or a huge block (a street, a deck) paints over what stands in front of it


def pieces(g, size=PIECE):
    t = g["t"]
    if t == "box" and g.get("h", 0) < 0.6 and g.get("z", 0) < 0.6:
        return [g]                                          # flat on the ground: drawn first anyway, no need to cut
    if t == "box":
        n_w, n_d = max(1, math.ceil(g["w"] / size)), max(1, math.ceil(g["d"] / size))
        if n_w * n_d == 1:
            return [g]
        a = math.radians(g.get("a", 0))
        ca, sa = math.cos(a), math.sin(a)
        out = []
        for i in range(n_w):
            for j in range(n_d):
                lx = -g["w"] / 2 + (i + 0.5) * g["w"] / n_w
                ly = -g["d"] / 2 + (j + 0.5) * g["d"] / n_d
                out.append({**g, "c": (g["c"][0] + lx * ca - ly * sa, g["c"][1] + lx * sa + ly * ca), "w": g["w"] / n_w, "d": g["d"] / n_d})
        return out
    if t == "vault" and g["l"] > size:
        n = math.ceil(g["l"] / size)
        a = math.radians(g.get("a", 0))
        return [{**g, "c": (g["c"][0] + (-g["l"] / 2 + (i + 0.5) * g["l"] / n) * math.cos(a), g["c"][1] + (-g["l"] / 2 + (i + 0.5) * g["l"] / n) * math.sin(a)), "l": g["l"] / n}
                for i in range(n)]
    return [g]

# ---------------------------------------------------------------- the picture of a scene
def build(sc):
    """-> rows [(ord, key or '', svg)], anchors {key: (x, y)}, viewBox, notes"""
    S, th = sc.S, sc.th
    cfg = S.get("iso", {})
    pr = Proj(cfg.get("rot", 0), 1.0)
    shadow_col = "rgba(20,30,40,.16)" if not th["dark"] else "rgba(0,0,0,.35)"
    objs, shadows, notes, anchors = [], [], [], {}
    mats = S.get("materials", {})
    base = {"concrete": "#cfcac1", "white": "#f1f1ee", "plaster": "#e6e1d8", "glass": "#a9c4d6", "glassDark": "#3d4f5e", "frosted": "#e8eef3",
            "steel": "#9aa3ad", "darkSteel": "#4a525b", "aluminium": "#c9ced4", "asphalt": "#5d6269", "paving": "#b9b4aa", "grass": "#86ad6e",
            "water": "#6d9fbd", "brick": "#a95c45", "wood": "#b48a5c", "roof": "#dfe3e7", "rubber": "#2b2e33", "paint": "#e0a82e",
            "safety": "#f2c230", "red": "#c8312a", "blue": "#2f62a8", "context": "#e4e7eb"}
    opac = {"glass": 0.42, "frosted": 0.55, "context": 0.9}
    for it in S.get("static", []):
        if it.get("iso") is False or it.get("mode") == "facade" and it.get("iso") is not True:
            continue
        m = it.get("m", "concrete")
        if isinstance(m, dict):
            col, o = m.get("c", "#cccccc"), m.get("o", 1)
        elif m in mats:
            col, o = mats[m].get("c", "#cccccc"), mats[m].get("o", 1)
        else:
            col, o = base.get(m, m if str(m).startswith("#") else "#cccccc"), opac.get(m, 1)
        g0 = {**it["g"], **it["iso"]} if isinstance(it.get("iso"), dict) else it["g"]    # e.g. {"h": 0.6}: a wall cut down in the drawing
        for gp in pieces(g0, PIECE * (2 if it.get("ctx") else 1)):     # context is coarse: fewer paths
            svg, d, layer, pts = render(pr, gp, tones(col), o)
            if svg:
                objs.append((layer, d, "", svg, [] if it.get("ctx") else pts))
        if not it.get("ctx") and o >= 0.9:
            sh, spt = shadow(pr, it["g"], shadow_col)
            if sh:
                shadows.append(sh)
    for p in S["parts"]:
        g = sc.shape(p)
        if g["t"] == "node":
            notes.append(p["k"])
            continue
        svg, d, layer, pts = render(pr, g, ["@0", "@1", "@2"])
        if not svg:
            continue
        objs.append((layer, d, p["k"], svg, pts))
        sh, _ = shadow(pr, g, shadow_col)
        if sh:
            shadows.append(sh)
        top = max(pts, key=lambda q: -q[1])
        xs = [q[0] for q in pts]
        anchors[p["k"]] = ((min(xs) + max(xs)) / 2, min(q[1] for q in pts))
    objs.sort(key=lambda o: (o[0], o[1]))
    allp = [q for o in objs for q in o[4]]
    x0, x1 = min(q[0] for q in allp), max(q[0] for q in allp)
    y0, y1 = min(q[1] for q in allp), max(q[1] for q in allp)
    pad = 0.04 * max(x1 - x0, y1 - y0)
    vb = (x0 - pad, y0 - pad * 3, x1 - x0 + 2 * pad, y1 - y0 + pad * 4)     # room above for the value labels
    rows = [(0, "", "<g>" + "".join(shadows) + "</g>")]
    for i, (layer, d, k, svg, _) in enumerate(objs, 1):
        rows.append((i, k, svg))
    return rows, anchors, vb, notes


def draw_tmdl(sc):
    from gen_demo import column, dax_str
    rows, anchors, vb, notes = build(sc)
    sc._iso = (rows, anchors, vb, notes)
    D = sc.T + "Draw"
    body = ",\n".join("\t\t\t\t\t\t{" + ", ".join([str(o), dax_str(k), dax_str(svg), str(round(anchors.get(k, (0, 0))[0], 1)), str(round(anchors.get(k, (0, 0))[1], 1))]) + "}"
                      for o, k, svg in rows)
    cols = (column(D, "Ord", "int64", "0") + column(D, "Key", "string") + column(D, "Svg", "string") +
            column(D, "AX", "double", "0.0") + column(D, "AY", "double", "0.0"))
    return (f"table {D}\n\tlineageTag: {sc.tag(D)}\n\n" + cols +
            f"\tpartition {D} = calculated\n\t\tmode: import\n\t\tsource =\n\t\t\t\tDATATABLE (\n"
            "\t\t\t\t\t\"Ord\", INTEGER, \"Key\", STRING, \"Svg\", STRING, \"AX\", DOUBLE, \"AY\", DOUBLE,\n"
            f"\t\t\t\t\t{{\n{body}\n\t\t\t\t\t}}\n\t\t\t\t)\n\n")


def measure_dax(sc):
    """the isometric picture, live: each part's three tones from its value (fixed breaks, as in 3D), filtered parts as a
    faint ghost, grey for no data, and value labels on the parts the 3D pins (same rule)"""
    if not hasattr(sc, "_iso"):
        sc._iso = build(sc)
    rows, anchors, vb, notes = sc._iso
    D, F, P, th = sc.T + "Draw", sc.F, sc.P, sc.th
    R = th["ramp"]
    trip = lambda c: "|".join(tones(c))
    sw = ("SWITCH ( TRUE (), [@s] = \"f\", \"" + "|".join([th["tx3"]] * 3) + "\", [@s] = \"n\", \"" + trip(th["nodata"]) + "\", " +
          ", ".join(f"[@v] < _b{i + 1}, \"{trip(c)}\"" for i, c in enumerate(R[:-1])) + f", \"{trip(R[-1])}\" )")
    pins = sc.S.get("pins", {"n": 3, "order": "asc" if sc.m["good"] == "high" else "desc"})
    order = "ASC" if pins.get("order") == "asc" else "DESC"
    fs = round(vb[2] / 64, 2)                # about 15 px on a 960 px wide visual, whatever the scene units
    lab = sc.fmt("[@v]")
    labbg = "#ffffff" if not th["dark"] else th["panel"]
    return sc.breaks_dax() + f"""
VAR _pc =
    ADDCOLUMNS (
        ADDCOLUMNS (
            ALL ( {P}[Key], {P}[Label] ),
            "@v", CALCULATE ( {sc.met(F)}, KEEPFILTERS ( TREATAS ( {{ {P}[Key] }}, {F}[Key] ) ) ),
            "@in", CALCULATE ( COUNTROWS ( {F} ), KEEPFILTERS ( TREATAS ( {{ {P}[Key] }}, {F}[Key] ) ) ) > 0
        ),
        "@s", IF ( NOT [@in], "f", IF ( ISBLANK ( [@v] ), "n", "v" ) )
    )
VAR _pt = ADDCOLUMNS ( _pc, "@t", {sw} )
VAR _pic =
    CONCATENATEX (
        {D},
        IF ( {D}[Key] = "", {D}[Svg],
            VAR _k = {D}[Key]
            VAR _t = MAXX ( FILTER ( _pt, {P}[Key] = _k ), [@t] )
            VAR _s = MAXX ( FILTER ( _pt, {P}[Key] = _k ), [@s] )
            RETURN "<g" & IF ( _s = "f", " opacity='.35'", "" ) & ">" & SUBSTITUTE ( SUBSTITUTE ( SUBSTITUTE ( {D}[Svg], "@0", PATHITEM ( _t, 1 ) ), "@1", PATHITEM ( _t, 2 ) ), "@2", PATHITEM ( _t, 3 ) ) & "</g>" ),
        "", {D}[Ord], ASC
    )
VAR _pinT = TOPN ( {pins.get('n', 3)}, FILTER ( _pc, [@s] = "v" ), [@v], {order}, {P}[Key], ASC )
VAR _pins =
    CONCATENATEX (
        _pinT,
        VAR _k = {P}[Key]
        VAR _x = MAXX ( FILTER ( {D}, {D}[Key] = _k ), {D}[AX] )
        VAR _y = MAXX ( FILTER ( {D}, {D}[Key] = _k ), {D}[AY] )
        VAR _txt = {P}[Label] & "  " & {lab}
        VAR _w = LEN ( _txt ) * {fs * 0.56:.2f} + {fs * 1.4:.1f}
        RETURN "<g><line x1='" & FORMAT ( _x, "0.0", "en-US" ) & "' y1='" & FORMAT ( _y, "0.0", "en-US" ) & "' x2='" & FORMAT ( _x, "0.0", "en-US" ) & "' y2='" & FORMAT ( _y - {fs * 1.6:.1f}, "0.0", "en-US" ) & "' stroke='{th['tx3']}' stroke-width='{fs / 12:.2f}'/>"
            & "<rect x='" & FORMAT ( _x - _w / 2, "0.0", "en-US" ) & "' y='" & FORMAT ( _y - {fs * 3.2:.1f}, "0.0", "en-US" ) & "' width='" & FORMAT ( _w, "0.0", "en-US" ) & "' height='{fs * 1.7:.1f}' rx='{fs * 0.85:.1f}' fill='{labbg}' stroke='{th['line']}' stroke-width='{fs / 14:.2f}'/>"
            & "<text x='" & FORMAT ( _x, "0.0", "en-US" ) & "' y='" & FORMAT ( _y - {fs * 1.95:.1f}, "0.0", "en-US" ) & "' font-size='{fs}' font-weight='600' fill='{th['tx']}' text-anchor='middle' font-family='Segoe UI'>" & _txt & "</text></g>",
        "", [@v], {order}, {P}[Key], ASC
    )
RETURN
    "<div style='position:absolute;inset:0;background-color:{th['bg']}'><svg viewBox='{vb[0]:.1f} {vb[1]:.1f} {vb[2]:.1f} {vb[3]:.1f}' width='100%' height='100%' preserveAspectRatio='xMidYMid meet' style='display:block;width:100vw;height:100vh'>"
        & _pic & _pins & "</svg></div>\""""


def preview(sc, out, group=None, size=(976, 430)):
    """the drawn picture with the colours the Iso measure would give (computed here, same breaks): a local check"""
    rows, anchors, vb, notes = build(sc)
    b, R, th = sc.breaks(), sc.th["ramp"], sc.th
    def tri(p):
        if group and p["grp"] != group:
            return [th["tx3"]] * 3, True
        v = sc.part_value(p)
        if v is None:
            return tones(th["nodata"]), False
        return tones(R[sum(v >= x for x in b)]), False
    parts = {p["k"]: p for p in sc.S["parts"]}
    body = ""
    for o, k, svg in rows:
        if not k:
            body += svg
            continue
        t, ghost = tri(parts[k])
        body += ("<g opacity='.35'>" if ghost else "<g>") + svg.replace("@0", t[0]).replace("@1", t[1]).replace("@2", t[2]) + "</g>"
    html = (f"<!doctype html><html><head><meta charset='utf-8'></head><body style='margin:0;background:{th['bg']}'>"
            f"<div style='width:{size[0]}px;height:{size[1]}px'><svg viewBox='{vb[0]:.1f} {vb[1]:.1f} {vb[2]:.1f} {vb[3]:.1f}' width='100%' height='100%' "
            f"preserveAspectRatio='xMidYMid meet'>{body}</svg></div></body></html>")
    open(out, "w", encoding="utf-8").write(html)
    return out, len(html)
