// three-scene runtime: turns data rows written by a DAX measure into a lit, orbitable 3D scene.
// Runs inside the HTML Content visual (Regular edition only: Secure strips <script>).
//
// Row contract (one element per Context row, emitted by the measure):
//   <i class="ts-d" data-k="key" data-n="name" data-p="x,y x,y ..." data-h="height"
//      data-v="value or empty" data-s="v|n|f" data-f="formatted value" data-b="b1,b2,..."></i>
//   data-s: v = has a value, n = no data (gray, never zero), f = filtered out (ghost)
//   data-b: fixed color breaks (computed with REMOVEFILTERS in DAX, so colors do not shift under a filter)
//   data-g (optional): a shape descriptor (JSON) instead of data-p/z/h, for any part that is not a straight prism:
//      {"t":"box","c":[x,y],"w","d","z","h","a"} {"t":"cyl","c","r","r2","z","h"} {"t":"lathe","c","z","pr":[[r,dz],...]}
//      {"t":"sph","c","z","r","half"} {"t":"tube","p":[[x,y,z],...],"r"} {"t":"vault","c","l","w","rise","z","a"}
//      {"t":"ext","p":[[x,y],...],"z","h"} {"t":"node","n":"name in C.model"}; "e":"fill" fills the part to value/max
// Config: <script type="application/json" id="ts-cfg">{...}</script> in the Body template.
//   C.scene: static parts [{g: descriptor, m: material name or {c,o,r,m,e}, ed: edges, ctx: context (not framed), mode}]
//   C.model: {src: data URI of a .glb, s: scale, p: [x,y,z], a: degrees}: a ready-made model; rows bind by node name
//
// One renderer per visual frame (window.__ts3): the Body template script runs again on every Rebuild,
// and a browser allows only ~16 WebGL contexts, so the renderer is reused and its canvas re-attached.
(function () {
  var W = window, T = W.TS3;
  if (!T) return;
  var cfgEl = document.getElementById('ts-cfg');
  var CFG = {};
  try { CFG = JSON.parse(cfgEl ? cfgEl.textContent : '{}'); } catch (e) { CFG = {}; }
  var C = Object.assign({
    dir: 'rtl', title: '', unit: '', noData: 'No data', filtered: 'Filtered out', upTo: 'under', andUp: 'and above', heightLabel: 'Height', heightUnit: 'm',
    bg: '#0b1020', ground: '#121a2e', grid: '#1e2a47', text: '#e8eefc', muted: '#9aa8c7',
    ramp: ['#ffe08a', '#ffb35c', '#ff7a59', '#e64a7a', '#9b2f8f'], noDataColor: '#7c8597', ghostColor: '#cfd8ea',
    edge: '#ffffff', edgeOpacity: 0.22, ghostOpacity: 0.13, ghostEdgeOpacity: 0.55, sun: 2.1, hemi: 1.15, exposure: 1.05, toneMap: true,
    legend: true, tipBg: 'rgba(11,16,32,.92)', tipText: '#e8eefc',
    font: "'Segoe UI', system-ui, sans-serif", debug: false,
  }, CFG);
  var SHAPES = { ext: 1, box: 1, cyl: 1, lathe: 1, sph: 1, tube: 1, vault: 1, node: 1 };
  var OPEN = { vault: 1 };
  var MATS = {
    concrete: { c: '#cfcac1', r: 0.9 }, white: { c: '#f1f1ee', r: 0.7 }, plaster: { c: '#e6e1d8', r: 0.95 },
    glass: { c: '#a9c4d6', o: 0.42, r: 0.06, m: 0.3 }, glassDark: { c: '#3d4f5e', r: 0.12, m: 0.45 }, frosted: { c: '#e8eef3', o: 0.55, r: 0.35 },
    steel: { c: '#9aa3ad', r: 0.32, m: 0.75 }, darkSteel: { c: '#4a525b', r: 0.4, m: 0.6 }, aluminium: { c: '#c9ced4', r: 0.3, m: 0.8 },
    asphalt: { c: '#5d6269', r: 0.95 }, paving: { c: '#b9b4aa', r: 0.95 }, grass: { c: '#86ad6e', r: 1 }, water: { c: '#6d9fbd', r: 0.08, m: 0.1 },
    brick: { c: '#a95c45', r: 0.9 }, wood: { c: '#b48a5c', r: 0.8 }, roof: { c: '#dfe3e7', r: 0.7 }, rubber: { c: '#2b2e33', r: 0.9 },
    paint: { c: '#e0a82e', r: 0.55 }, safety: { c: '#f2c230', r: 0.6 }, red: { c: '#c8312a', r: 0.6 }, blue: { c: '#2f62a8', r: 0.55 },
    context: { c: '#e4e7eb', r: 0.95, o: 0.9 },
  };
  var reduce = W.matchMedia && W.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var S = W.__ts3;
  if (!S || S.lost) S = W.__ts3 = create();
  attach(S, document.getElementById('ts-stage'));
  S.C = C;
  schedule(S);

  function create() {
    var s = { meshes: {}, created: (W.__ts3 && W.__ts3.created || 0) + 1, syncs: 0, fitted: false, anim: [], dirty: true };
    var r = new T.WebGLRenderer({ antialias: true, alpha: !!C.transparent, powerPreference: 'high-performance' });
    if (C.transparent) r.setClearColor(0x000000, 0); // the dashboard panel behind shows through
    r.setPixelRatio(Math.min(W.devicePixelRatio || 1, 2));
    r.outputColorSpace = T.SRGBColorSpace;
    // toneMap:false keeps the roof color equal to the legend swatch (ACES shifts hues)
    if (C.toneMap) { r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = C.exposure; }
    r.shadowMap.enabled = true;
    r.shadowMap.type = T.PCFSoftShadowMap;
    r.domElement.style.cssText = 'display:block;width:100%;height:100%;outline:none;touch-action:none';
    r.domElement.addEventListener('webglcontextlost', function (e) { e.preventDefault(); s.lost = true; });
    s.renderer = r;

    var sc = new T.Scene();
    s.scene = sc;
    s.camera = new T.PerspectiveCamera(32, 1, 1, 20000);
    // image-based light: a soft studio room reflected in glass and metal, and a fuller, less flat shading everywhere.
    // It adds light, so the direct lights drop to keep the data colours near their legend swatches.
    var env = C.env !== false;
    if (env) {
      var pm = new T.PMREMGenerator(r);
      sc.environment = pm.fromScene(new T.RoomEnvironment(), 0.04).texture;
      sc.environmentIntensity = C.envIntensity == null ? 0.35 : C.envIntensity;
      pm.dispose();
    }
    s.hemi = new T.HemisphereLight(0xffffff, 0x8a97a6, C.hemi * (env ? 0.72 : 1));
    sc.add(s.hemi);
    var sun = new T.DirectionalLight(0xfff6ea, C.sun * (env ? 0.9 : 1));
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.bias = -0.0004;
    sun.shadow.normalBias = 0.6;
    s.sun = sun;
    sc.add(sun, sun.target);
    var fill = new T.DirectionalLight(0x7aa2ff, 0.45);
    s.fill = fill;
    sc.add(fill);

    s.groundMat = C.transparent ? new T.ShadowMaterial({ opacity: C.shadowOpacity || 0.35 }) : new T.MeshStandardMaterial({ roughness: 0.95, metalness: 0 });
    s.ground = new T.Mesh(new T.PlaneGeometry(1, 1), s.groundMat);
    s.ground.rotation.x = -Math.PI / 2;
    s.ground.receiveShadow = true;
    sc.add(s.ground);
    s.shadowCatcher = s.ground;
    // contact shadow: a soft dark pool right under the model, the cue that grounds it (sized in fit)
    if (C.contact !== 0) {
      var cv = document.createElement('canvas'); cv.width = cv.height = 128;
      var cx = cv.getContext('2d'), gr = cx.createRadialGradient(64, 64, 0, 64, 64, 64);
      gr.addColorStop(0, 'rgba(0,0,0,1)'); gr.addColorStop(0.55, 'rgba(0,0,0,.45)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
      cx.fillStyle = gr; cx.fillRect(0, 0, 128, 128);
      s.contact = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: new T.CanvasTexture(cv), color: C.contactColor || '#000000',
        transparent: true, opacity: C.contact == null ? 0.28 : C.contact, depthWrite: false }));
      s.contact.rotation.x = -Math.PI / 2;
      s.contact.renderOrder = -1;
      sc.add(s.contact);
    }
    s.gridGroup = new T.Group();
    sc.add(s.gridGroup);
    if (C.facadeTex) s.facTex = facadeTexture(C.facadeTex);
    s.city = new T.Group();
    sc.add(s.city);
    // static structure drawn over the floors (e.g. a diagrid): flat [x,h,y, x,h,y, ...] segment list in model metres
    if (C.overlay && C.overlay.length) {
      var og = new T.BufferGeometry();
      og.setAttribute('position', new T.Float32BufferAttribute(C.overlay, 3));
      sc.add(new T.LineSegments(og, new T.LineBasicMaterial({ color: C.overlayColor || C.edge, transparent: true, opacity: C.overlayOpacity || 0.35, depthWrite: false })));
    }
    (C.lines || []).forEach(function (ln) {
      var lg = new T.BufferGeometry();
      lg.setAttribute('position', new T.Float32BufferAttribute(ln.s, 3));
      sc.add(new T.LineSegments(lg, new T.LineBasicMaterial({ color: ln.c, transparent: true, opacity: ln.o || 0.3, depthWrite: false })));
    });
    // static solids (e.g. a dome, the dark spiral glazing): [{t: flat triangle list, c: colour, o: opacity, r, m}]
    (C.solids || []).forEach(function (so) {
      var sg = new T.BufferGeometry();
      sg.setAttribute('position', new T.Float32BufferAttribute(so.t, 3));
      sg.computeVertexNormals();
      var sm = new T.Mesh(sg, new T.MeshStandardMaterial({ color: so.c, roughness: so.r == null ? 0.4 : so.r, metalness: so.m || 0,
        transparent: (so.o || 1) < 1, opacity: so.o || 1, depthWrite: (so.o || 1) >= 1, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }));
      sm.castShadow = true;
      sm.userData.facadeOnly = !!so.f;
      (s.solids = s.solids || []).push(sm);
      sc.add(sm);
    });

    staticScene(s, sc);
    if (C.model) loadModel(s, sc);
    movers(s, sc);

    s.controls = new T.OrbitControls(s.camera, r.domElement);
    s.controls.enableDamping = true;
    s.controls.dampingFactor = 0.08;
    s.controls.maxPolarAngle = Math.PI * 0.47;
    s.controls.screenSpacePanning = false;
    s.controls.addEventListener('change', function () { s.dirty = true; });
    s.ray = new T.Raycaster();
    s.ptr = new T.Vector2();
    r.domElement.addEventListener('pointermove', function (e) { hover(s, e); });
    r.domElement.addEventListener('pointerleave', function () { setHover(s, null); });

    // ignore our own writes (legend, tooltip, stage data-*): only row changes trigger a sync, or it loops forever
    s.mo = new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) if (!s.stage || !s.stage.contains(list[i].target)) { schedule(s); return; }
    });
    s.mo.observe(document.body, { childList: true, subtree: true, attributes: true, characterData: true });
    s.ro = new ResizeObserver(function () { resize(s); });
    loop(s);
    return s;
  }

  function attach(s, stage) {
    if (!stage) return;
    if (s.stage !== stage) {
      s.stage = stage;
      stage.style.position = 'relative';
      stage.setAttribute('dir', C.dir);
      stage.appendChild(s.renderer.domElement);
      s.tip = el('div', 'ts-tip');
      s.tip.style.background = C.tipBg; s.tip.style.color = C.tipText;
      s.legend = el('div', 'ts-legend');
      stage.appendChild(s.tip);
      stage.appendChild(s.legend);
      if (C.plate) {
        // a photograph of the real building: the canvas hides, the same live pins sit on the photo
        s.plate = el('div', 'ts-plate');
        s.plate.innerHTML = '<img alt="" src="' + C.plate.src + '"><small>' + esc(C.plate.credit || '') + '</small>';
        s.plate.querySelector('img').style.objectPosition = C.plate.pos || '50% 50%';
        stage.appendChild(s.plate);
      }
      if (C.modes && C.modes.length > 1) {
        // a real control: switches how the floors are painted (true-to-life facade or the data colours)
        s.modeBar = el('div', 'ts-modes');
        C.modes.forEach(function (md) {
          var b = el('button', 'ts-mode');
          b.type = 'button'; b.textContent = md.label; b.setAttribute('data-mode', md.id);
          b.addEventListener('click', function () { s.mode = md.id; paintModes(s); sync(s); });
          s.modeBar.appendChild(b);
        });
        stage.appendChild(s.modeBar);
        paintModes(s);
      }
      if (C.timeline) buildTimeline(s, stage);
      s.pinLayer = el('div', 'ts-pins');
      stage.appendChild(s.pinLayer);
      s.pinEls = [];
      paintModes(s);                 // the photo mode needs the pin layer to set its stacked pins
      s.ro.disconnect();
      s.ro.observe(stage);
      resize(s);
    }
  }

  function paintModes(s) {
    if (!s.modeBar) return;
    if (!s.mode) s.mode = C.mode || C.modes[0].id;
    [].forEach.call(s.modeBar.children, function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-mode') === s.mode ? 'true' : 'false'); });
    var photo = s.mode === 'photo' && s.plate;
    if (s.plate) s.plate.style.display = photo ? 'block' : 'none';
    s.renderer.domElement.style.visibility = photo ? 'hidden' : 'visible';
    if (s.pinLayer) s.pinLayer.classList.toggle('stack', !!(photo && !(C.plate.map)));
  }

  // a curtain wall drawn on a canvas: 4 x 4 bays of glass (each its own shade, lighter at the top where it catches the
  // sky) in a light frame, with a darker spandrel band at each floor slab. Repeats in world metres (ExtrudeGeometry
  // sides are UV-mapped in model units), tinted by the facade colour.
  function facadeTexture(f) {
    var n = 4, px = 64, cv = document.createElement('canvas');
    cv.width = cv.height = n * px;
    var g = cv.getContext('2d'), seed = 7;
    var rnd = function () { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
    g.fillStyle = f.frame || '#eef1f4'; g.fillRect(0, 0, cv.width, cv.height);
    for (var i = 0; i < n; i++) for (var j = 0; j < n; j++) {
      var x = i * px, y = j * px, sh = 0.55 + rnd() * 0.3, lit = f.lit && rnd() < f.lit;
      var gr = g.createLinearGradient(0, y, 0, y + px);
      var a = Math.round(255 * Math.min(1, sh + 0.22)), b = Math.round(255 * sh * 0.82);
      gr.addColorStop(0, lit ? '#fff3d6' : 'rgb(' + a + ',' + a + ',' + a + ')');
      gr.addColorStop(1, lit ? '#f3d9a4' : 'rgb(' + b + ',' + b + ',' + b + ')');
      g.fillStyle = gr;
      g.fillRect(x + px * 0.07, y + px * 0.05, px * 0.86, px * 0.72);
      g.fillStyle = f.spandrel || 'rgba(60,70,80,.55)';
      g.fillRect(x, y + px * 0.8, px, px * 0.2);
    }
    var t = new T.CanvasTexture(cv);
    t.wrapS = t.wrapT = T.RepeatWrapping;
    t.colorSpace = T.SRGBColorSpace;
    t.anisotropy = 4;
    t.repeat.set(1 / (n * (f.w || 3)), 1 / (n * (f.h || 3.6)));
    return t;
  }

  function el(tag, cls) { var d = document.createElement(tag); d.className = cls; return d; }

  function resize(s) {
    if (!s.stage) return;
    var w = s.stage.clientWidth || 1, h = s.stage.clientHeight || 1;
    s.renderer.setSize(w, h, false);
    s.camera.aspect = w / h;
    s.camera.updateProjectionMatrix();
    s.dirty = true;
  }

  function schedule(s) {
    clearTimeout(s.t);
    s.t = setTimeout(function () { sync(s); }, 40);
  }

  function readRows() {
    var out = [], els = document.querySelectorAll('.ts-d');
    for (var i = 0; i < els.length; i++) {
      var d = els[i].dataset, pts = [];
      (d.p || '').trim().split(/\s+/).forEach(function (pair) {
        var xy = pair.split(',');
        if (xy.length === 2 && isFinite(+xy[0]) && isFinite(+xy[1])) pts.push([+xy[0], +xy[1]]);
      });
      var h = +d.h, g = null;
      if (d.g) {                      // a shape descriptor: unreadable or unknown = skip, never guess
        try { g = JSON.parse(d.g); } catch (e) { g = null; }
        if (!d.k || !g || !SHAPES[g.t]) continue;
        h = +g.h || 0;
      } else if (!d.k || pts.length < 3 || !(h > 0)) continue; // invalid geometry or height: skip, never guess
      out.push({ k: d.k, n: d.n || d.k, p: pts, g: g, pk: g ? d.g : d.p + '|' + (d.z || 0) + '|' + (d.r || ''), h: h, z: +d.z || 0, r: d.r ? d.r.split(',').map(Number) : null, t: d.t || '', x: d.x === '1', v: d.v === '' || d.v == null ? null : +d.v,
        q: d.q ? d.q.split(',').map(function (x) { return x === '' ? null : +x; }) : null, l: d.l || '',
        s: d.s || (d.v ? 'v' : 'n'), f: d.f || '', b: (d.b || '').split(',').filter(function (x) { return x !== ''; }).map(Number) });
    }
    return out;
  }

  // the value shown: the timeline's slot when one is picked (rows then carry data-q), else the row's own value
  function cur(row) {
    if (row.s === 'f') return null;
    if (S && S.slot != null && row.q) return row.q[S.slot] == null || !isFinite(row.q[S.slot]) ? null : row.q[S.slot];
    return row.s === 'n' || row.v == null || !isFinite(row.v) ? null : row.v;
  }

  function fmtV(v) {
    var t = C.pinFmt === 'pct' ? (v * 100).toFixed(C.pinDigits == null ? 0 : C.pinDigits) + '%' : (+v).toLocaleString('en-US', { maximumFractionDigits: C.pinDigits == null ? 1 : C.pinDigits });
    return t + (C.pinUnit ? ' ' + C.pinUnit : '');
  }

  function colorFor(row, mode) {
    if (row.s === 'f') return C.ghostColor;
    if (mode === 'facade' && row.g && row.g.m) return matSpec(row.g.m).c;
    if (mode === 'facade' && C.glass) return C.glass;
    var v = cur(row);
    if (v == null) return C.noDataColor;
    var b = row.b, i = 0;
    while (i < b.length && v >= b[i]) i++;
    return C.ramp[Math.min(i, C.ramp.length - 1)];
  }

  function sync(s) {
    if (!s.stage || !s.stage.isConnected) attach(s, document.getElementById('ts-stage'));
    var rows = readRows(), seen = {};
    s.syncs++;
    var groundCol = new T.Color(C.ground), bgCol = new T.Color(C.bg);
    s.scene.background = C.transparent ? null : bgCol;
    // transparent scenes can still fade distant objects into the page colour, so nothing ends at a hard canvas edge
    s.scene.fog = C.transparent ? (C.fogColor ? new T.Fog(new T.Color(C.fogColor), 1, 2) : null) : new T.Fog(bgCol, 1, 2);
    s.groundMat.color = groundCol;

    rows.forEach(function (row, idx) {
      seen[row.k] = 1;
      var m = s.meshes[row.k];
      if (!m || m.pk !== row.pk || m.h !== row.h) {
        if (m) { dispose(s, m); delete s.meshes[row.k]; }
        m = build(row);
        if (!m) return;                 // a node of a model that has not loaded yet: the load re-syncs
        s.meshes[row.k] = m;
        s.city.add(m.group);
        // a hidden page (minimized Desktop, a background tab, an export render, a Desktop page capture) runs no animation frames: no grow-in
        // there, and a timer finishes any grow that the frame loop has not, so no block can stay flat
        var still = reduce || document.hidden || C.grow !== true;   // the kit has no entrance motion: grow-in only on request
        m.group.scale.y = still ? 1 : 0.001;
        m.grow = !still;
        m.delay = idx * 45;
        if (m.grow) { clearTimeout(s.settleT); s.settleT = setTimeout(function () { settle(s); }, m.delay + 1600); }
      }
      m.row = row;
      var target = new T.Color(colorFor(row, s.mode || C.mode));
      var ghost = row.s === 'f';
      if (!m.col) m.col = target.clone();
      m.from = m.mat.color.clone();
      m.to = target;
      m.t0 = performance.now();
      m.mat.transparent = ghost;
      m.mat.opacity = ghost ? C.ghostOpacity : 1;
      m.mat.depthWrite = !ghost;
      m.mesh.castShadow = !ghost;
      m.edgeMat.opacity = ghost ? C.ghostEdgeOpacity : C.edgeOpacity;
      var fac = (s.mode || C.mode) === 'facade';
      var map = fac && s.facTex && !ghost && (!row.g || row.g.t === 'ext') ? s.facTex : null;
      if (m.node) m.node.forEach(function (o) { o.material = fac && !ghost ? o.userData.orig : m.mat; });   // the model's own look in facade mode
      if (m.shell) {                   // fill: the shell is the capacity, the solid inside is the value
        var fv = cur(row), mx = row.g.max || C.fillMax || 1;
        m.fillTo = ghost ? 0 : fv == null ? 1 : Math.max(0, Math.min(1, fv / mx));
        m.shell.visible = true;
        m.mesh.visible = !ghost;
      }
      if (m.mat.map !== map) { m.mat.map = map; m.mat.needsUpdate = true; }
      m.mat.roughness = fac ? (C.glassRough == null ? 0.22 : C.glassRough) : 0.48;
      m.mat.metalness = fac ? (C.glassMetal == null ? 0.35 : C.glassMetal) : 0.08;
      m.edgeMat.color.set(row.x && C.flagEdge ? C.flagEdge : C.edge);
      if (row.x && C.flagEdge) m.edgeMat.opacity = 1;
    });
    (s.solids || []).forEach(function (sm) {
      var fm = (s.mode || C.mode) === 'facade';
      if (sm.userData.facadeOnly) sm.visible = fm;
      if (sm.userData.dataOnly) sm.visible = !fm;
    });
    Object.keys(s.meshes).forEach(function (k) { if (!seen[k]) { dispose(s, s.meshes[k]); delete s.meshes[k]; } });
    s.pick = [];
    Object.keys(s.meshes).forEach(function (k) { (s.meshes[k].node || [s.meshes[k].mesh]).forEach(function (o) { s.pick.push(o); }); });

    fit(s, rows);
    legend(s, rows);
    timeline(s, rows);
    pinsPick(s);
    s.stage.dataset.tsCount = String(rows.length);
    s.stage.dataset.tsContexts = String(s.created);
    s.stage.dataset.tsSyncs = String(s.syncs);
    s.dirty = true;
  }

  function build(row) {
    if (row.g) return row.g.t === 'node' ? buildNode(row) : buildShape(row);
    var shape = new T.Shape();
    row.p.forEach(function (pt, i) { if (i) shape.lineTo(pt[0], -pt[1]); else shape.moveTo(pt[0], -pt[1]); });
    var gap = Math.min(C.floorGap || 0, row.h * 0.4);
    var geo = new T.ExtrudeGeometry(shape, { depth: row.h - gap, bevelEnabled: false });
    geo.rotateX(-Math.PI / 2); // extrude upward (Y), footprint on the ground (XZ)
    geo.translate(0, row.z, 0);
    if (row.r) rake(geo, row);
    var mat = new T.MeshStandardMaterial({ color: colorFor(row), roughness: 0.48, metalness: 0.08 });
    var mesh = new T.Mesh(geo, mat);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    var edgeMat = new T.LineBasicMaterial({ color: C.edge, transparent: true, opacity: C.edgeOpacity });
    var edges = new T.LineSegments(new T.EdgesGeometry(geo, 25), edgeMat);
    var g = new T.Group();
    g.add(mesh, edges);
    if (C.mullion > 0) g.add(mullions(row, row.h - gap, edgeMat));
    mesh.userData.key = row.k;
    return { group: g, mesh: mesh, mat: mat, edges: edges, edgeMat: edgeMat, pk: row.pk, h: row.h };
  }

  // a raked seating tier: data-r = "a,b,n,d0,d1,rise". The footprint lies between two superellipse offsets
  // (|x|/(a+d))^n + (|y|/(b+d))^n = 1 at d0 and d1; the top rises linearly by `rise` from the front edge to the back
  function rake(geo, row) {
    var a = row.r[0], b = row.r[1], n = row.r[2], d0 = row.r[3], d1 = row.r[4], rise = row.r[5];
    var pos = geo.attributes.position, top = row.z + row.h - Math.min(C.floorGap || 0, row.h * 0.4) - 1e-3;
    for (var i = 0; i < pos.count; i++) {
      if (pos.getY(i) < top) continue;
      var x = Math.abs(pos.getX(i)), y = Math.abs(pos.getZ(i)), lo = d0 - 5, hi = d1 + 5;
      for (var it = 0; it < 24; it++) { var m = (lo + hi) / 2; if (Math.pow(x / (a + m), n) + Math.pow(y / (b + m), n) > 1) lo = m; else hi = m; }
      pos.setY(i, pos.getY(i) + rise * Math.max(0, Math.min(1, ((lo + hi) / 2 - d0) / (d1 - d0))));
    }
    pos.needsUpdate = true;
    geo.computeVertexNormals();
  }

  // vertical curtain-wall lines every C.mullion metres along each footprint edge
  function mullions(row, h, mat) {
    var pos = [], p = row.p, n = p.length;
    for (var i = 0; i < n; i++) {
      var a = p[i], b = p[(i + 1) % n], len = Math.hypot(b[0] - a[0], b[1] - a[1]), k = Math.max(1, Math.round(len / C.mullion));
      for (var j = 1; j < k; j++) {
        var x = a[0] + (b[0] - a[0]) * j / k, y = a[1] + (b[1] - a[1]) * j / k;
        pos.push(x, row.z, y, x, row.z + h, y);
      }
    }
    var g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    return new T.LineSegments(g, mat);
  }

  function dispose(s, m) {
    s.city.remove(m.group);
    if (m.node) { m.node.forEach(function (o) { o.material = o.userData.orig; delete o.userData.key; }); m.mat.dispose(); if (s.hovered === m) s.hovered = null; return; }
    m.group.children.forEach(function (o) { o.geometry.dispose(); }); // mesh, edges, mullions
    m.mat.dispose(); m.edgeMat.dispose();
    if (s.hovered === m) s.hovered = null;
  }

  function fit(s, rows) {
    if (!rows.length && !s.staticBox && !s.modelBox) return;
    var box = new T.Box3();
    if (C.scene || C.model || rows.some(function (r) { return r.g; })) {
      // any scene with shapes: frame the data (and the static parts marked fit:true, and the model)
      Object.keys(s.meshes).forEach(function (k) { var m = s.meshes[k]; (m.node || [m.shell || m.mesh]).forEach(function (o) { box.expandByObject(o); }); });
      if (s.staticBox) box.union(s.staticBox);
      if (s.modelBox && !(C.model && C.model.fit === false)) box.union(s.modelBox);
      if (box.isEmpty()) return;
      box.min.y = Math.min(0, box.min.y);
    } else
    rows.forEach(function (r) { r.p.forEach(function (p) { box.expandByPoint(new T.Vector3(p[0], 0, p[1])); box.expandByPoint(new T.Vector3(p[0], r.z + r.h + (r.r ? r.r[5] : 0), p[1])); }); });
    var c = box.getCenter(new T.Vector3()), size = box.getSize(new T.Vector3());
    var span = Math.max(size.x, size.z), R = Math.max(span, size.y) * 1.0 + 1;
    var key = [c.x, c.z, span, size.y].map(function (x) { return Math.round(x); }).join('|');
    s.ground.scale.set(span * 60 + 2000, span * 60 + 2000, 1); // edge far past the fog: no horizon line
    s.ground.position.set(c.x, 0, c.z);
    if (s.contact) { s.contact.scale.set(size.x * 1.35 + 4, size.z * 1.35 + 4, 1); s.contact.position.set(c.x, 0.03, c.z); }
    s.city.position.set(0, 0, 0);
    var sun = s.sun;
    sun.position.set(c.x - R * 0.9, R * 1.6, c.z + R * 0.55);
    sun.target.position.set(c.x, 0, c.z);
    var sh = sun.shadow.camera, e = R * 1.1;
    sh.left = -e; sh.right = e; sh.top = e; sh.bottom = -e; sh.near = 1; sh.far = R * 5;
    sh.updateProjectionMatrix();
    s.fill.position.set(c.x + R, R * 0.6, c.z - R);
    if (s.scene.fog) { s.scene.fog.near = R * (C.fogNear || 2.2); s.scene.fog.far = R * (C.fogFar || 6); }
    if (s.fitKey !== key) {
      // re-frame only when the footprint set changes, never on a color-only update (keeps the user's orbit)
      s.fitKey = key;
      grid(s, c, span);
      var dist = R / Math.tan((s.camera.fov * Math.PI / 180) / 2) * 0.85 * (C.fitScale || 1);
      var az = C.az != null ? C.az : C.dir === 'rtl' ? -Math.PI / 4 : Math.PI / 4, el = C.elev || 0.58;
      s.controls.target.set(c.x, size.y * (C.targetY || 0.36), c.z);
      s.camera.position.set(c.x + dist * Math.cos(el) * Math.sin(az), dist * Math.sin(el), c.z + dist * Math.cos(el) * Math.cos(az));
      s.camera.near = Math.max(0.5, dist / 200); s.camera.far = dist * 20;
      s.camera.updateProjectionMatrix();
      s.controls.minDistance = R * 0.35; s.controls.maxDistance = dist * 3;
      s.controls.update();
    }
  }

  function grid(s, c, span) {
    while (s.gridGroup.children.length) { var o = s.gridGroup.children.pop(); o.geometry.dispose(); o.material.dispose(); }
    if (C.grid === 'none') return; // no ground grid at all
    var step = Math.pow(10, Math.floor(Math.log10(Math.max(span, 10) / 4))), half = Math.ceil(span * 1.5 / step) * step, pos = [];
    for (var v = -half; v <= half + 1e-6; v += step) {
      if (C.transparent) { // round edge: clip every line to a circle, no hard square on the panel
        if (Math.abs(v) >= half) continue;
        var w = Math.sqrt(half * half - v * v);
        pos.push(c.x - w, 0.05, c.z + v, c.x + w, 0.05, c.z + v, c.x + v, 0.05, c.z - w, c.x + v, 0.05, c.z + w);
      } else pos.push(c.x - half, 0.05, c.z + v, c.x + half, 0.05, c.z + v, c.x + v, 0.05, c.z - half, c.x + v, 0.05, c.z + half);
    }
    var g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
    s.gridGroup.add(new T.LineSegments(g, new T.LineBasicMaterial({ color: C.grid, transparent: true, opacity: 0.55 })));
  }

  function esc(t) { return String(t).replace(/[&<>"']/g, function (ch) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]; }); }
  function iso(t) { return '<bdi>' + esc(t) + '</bdi>'; } // numbers and units stay readable inside RTL text

  function legend(s, rows) {
    if (!C.legend) { s.legend.style.display = 'none'; return; }
    var b = (rows.find(function (r) { return r.b.length; }) || { b: [] }).b, fmt = function (x) { return (+x).toLocaleString('en-US', { maximumFractionDigits: 1 }); };
    var items = [];
    for (var i = 0; i <= b.length; i++) {
      var lab = i === 0 ? esc(C.upTo) + ' ' + iso(fmt(b[0])) : i === b.length ? iso(fmt(b[i - 1])) + ' ' + esc(C.andUp) : iso(fmt(b[i - 1]) + '–' + fmt(b[i]));
      items.push('<span class="ts-li"><i style="background:' + C.ramp[Math.min(i, C.ramp.length - 1)] + '"></i>' + lab + '</span>');
    }
    if (!b.length) items = [];
    var hasN = rows.some(function (r) { return r.s === 'n'; }), hasF = rows.some(function (r) { return r.s === 'f'; });
    items.push('<span class="ts-li' + (hasN ? '' : ' ts-off') + '"><i style="background:' + C.noDataColor + '"></i>' + esc(C.noData) + '</span>');
    items.push('<span class="ts-li' + (hasF ? '' : ' ts-off') + '"><i class="ts-ghost"></i>' + esc(C.filtered) + '</span>');
    s.legend.innerHTML = '<b>' + esc(C.title) + (C.unit ? ' <small>' + iso(C.unit) + '</small>' : '') + '</b><div>' + items.join('') + '</div>' +
      (C.debug ? '<small>rows ' + rows.length + ' · ctx ' + s.created + ' · sync ' + s.syncs + '</small>' : '');
  }

  function hover(s, e) {
    var rect = s.renderer.domElement.getBoundingClientRect();
    s.ptr.set(((e.clientX - rect.left) / rect.width) * 2 - 1, -((e.clientY - rect.top) / rect.height) * 2 + 1);
    s.ray.setFromCamera(s.ptr, s.camera);
    var hit = s.ray.intersectObjects(s.pick || [], false)[0];
    var m = hit ? s.meshes[hit.object.userData.key] : null;
    setHover(s, m, e.clientX - rect.left, e.clientY - rect.top);
  }

  function setHover(s, m, x, y) {
    if (s.hovered && s.hovered !== m && s.hovered.mat.emissive) { s.hovered.mat.emissive.set(0x000000); s.dirty = true; }
    s.hovered = m;
    if (!m) { s.tip.style.opacity = 0; return; }
    m.mat.emissive.set(0x2a2a2a);
    var r = m.row, cv = cur(r), slot = s.slot != null && r.q;
    var val = r.s === 'f' ? esc(C.filtered) : cv == null ? esc(C.noData) : slot ? iso(fmtV(cv)) + ' · ' + esc(C.timeline.labels[s.slot]) : iso(r.f || r.v);
    s.tip.innerHTML = '<b>' + esc(r.n) + '</b><span>' + esc(C.title) + ': ' + val + '</span>' + (r.t ? '<span>' + esc(r.t) + '</span>' : '<span>' + esc(C.heightLabel) + ': ' + iso(Math.round(r.h) + ' ' + C.heightUnit) + '</span>');
    var w = s.stage.clientWidth;
    s.tip.style.left = Math.min(Math.max(8, x + 14), w - 220) + 'px';
    s.tip.style.top = Math.max(8, y - 12) + 'px';
    s.tip.style.opacity = 1;
    s.dirty = true;
  }

  // ---- shapes: one descriptor -> one BufferGeometry in world metres (x, height, y). Used by data parts and static parts.
  function place(geo, g) {
    geo.rotateY(-(g.a || 0) * Math.PI / 180);
    if (g.c) geo.translate(g.c[0], 0, g.c[1]);
    return geo;
  }
  function geom(g) {
    var z = +g.z || 0, h = +g.h || 0, n = g.n || 32, geo;
    if (g.t === 'ext') {
      if (!g.p || g.p.length < 3 || !(h > 0)) return null;
      var sh = new T.Shape();
      g.p.forEach(function (q, i) { if (i) sh.lineTo(q[0], -q[1]); else sh.moveTo(q[0], -q[1]); });
      geo = new T.ExtrudeGeometry(sh, { depth: h, bevelEnabled: false });
      geo.rotateX(-Math.PI / 2); geo.translate(0, z, 0);
      return geo;
    }
    if (g.t === 'box') {
      if (!(g.w > 0 && g.d > 0 && h > 0)) return null;
      geo = new T.BoxGeometry(g.w, h, g.d); geo.translate(0, z + h / 2, 0);
      return place(geo, g);
    }
    if (g.t === 'cyl') {
      if (!(g.r > 0 && h > 0)) return null;
      geo = new T.CylinderGeometry(g.r2 == null ? g.r : g.r2, g.r, h, n); geo.translate(0, z + h / 2, 0);
      return place(geo, g);
    }
    if (g.t === 'lathe') {
      if (!g.pr || g.pr.length < 2) return null;
      geo = new T.LatheGeometry(g.pr.map(function (q) { return new T.Vector2(Math.max(0, q[0]), z + q[1]); }), n);
      return place(geo, g);
    }
    if (g.t === 'sph') {
      if (!(g.r > 0)) return null;
      geo = new T.SphereGeometry(g.r, n, Math.max(8, n / 2), 0, Math.PI * 2, 0, g.half ? Math.PI / 2 : Math.PI); geo.translate(0, z, 0);
      return place(geo, g);
    }
    if (g.t === 'tube') {
      if (!g.p || g.p.length < 2 || !(g.r > 0)) return null;
      var pts = g.p.map(function (q) { return new T.Vector3(q[0], q[2] || 0, q[1]); });
      var cv = new T.CatmullRomCurve3(pts, !!g.cl, 'catmullrom', g.k == null ? 0 : g.k);
      return new T.TubeGeometry(cv, Math.max(8, pts.length * (g.k ? 12 : 2)), g.r, g.rs || 8, !!g.cl);
    }
    if (g.t === 'vault') {           // a barrel roof: half a cylinder lying along x, rising `rise` over a span of `w`
      if (!(g.l > 0 && g.w > 0)) return null;
      geo = new T.CylinderGeometry(1, 1, g.l, n, 1, true, -Math.PI / 2, Math.PI);
      geo.rotateZ(Math.PI / 2); geo.rotateX(-Math.PI / 2); geo.scale(1, g.rise || g.w / 2, g.w / 2); geo.translate(0, z, 0);
      return place(geo, g);
    }
    return null;
  }

  // the material library: true-to-life surfaces for the facade view and the static parts. A scene adds its own in C.materials.
  function matSpec(m) {
    var d = typeof m === 'string' ? (C.materials && C.materials[m]) || MATS[m] || { c: m } : m || {};
    return { c: d.c || '#cccccc', o: d.o == null ? 1 : d.o, r: d.r == null ? 0.6 : d.r, m: d.m || 0, e: d.e || null };
  }
  function material(spec, side) {
    var o = spec.o, mt = new T.MeshStandardMaterial({ color: spec.c, roughness: spec.r, metalness: spec.m, transparent: o < 1, opacity: o,
      depthWrite: o >= 1, side: side || T.FrontSide });
    if (spec.e) { mt.emissive = new T.Color(spec.e); mt.emissiveIntensity = 0.9; }
    return mt;
  }

  // static parts, merged into one mesh (and one edge set) per material, so a scene of thousands of parts costs a few draws
  function staticScene(s, sc) {
    if (!C.scene || !C.scene.length) return;
    var groups = {}, fitBox = new T.Box3();
    C.scene.forEach(function (it) {
      var geo = it.g && geom(it.g);
      if (!geo) return;
      var key = JSON.stringify(it.m || 'concrete') + '|' + (it.mode || '') + '|' + (it.ctx ? 1 : 0) + '|' + (OPEN[it.g.t] || it.ds ? 1 : 0);
      var gr = groups[key] || (groups[key] = { it: it, geos: [], edges: [] });
      if (geo.index) geo = geo.toNonIndexed();
      if (geo.attributes.uv) geo.deleteAttribute('uv');
      if (it.ed || (it.ed !== 0 && (it.g.t === 'box' || it.g.t === 'ext') && !it.ctx)) gr.edges.push(new T.EdgesGeometry(geo, 30));
      gr.geos.push(geo);
      if (it.fit) { geo.computeBoundingBox(); fitBox.union(geo.boundingBox); }
    });
    s.statics = [];
    Object.keys(groups).forEach(function (key) {
      var gr = groups[key], it = gr.it, geo = T.mergeGeometries(gr.geos, false);
      if (!geo) return;
      geo.computeVertexNormals();
      var spec = matSpec(it.m || 'concrete'), open = OPEN[it.g.t] || it.ds;
      var mesh = new T.Mesh(geo, material(spec, open ? T.DoubleSide : T.FrontSide));
      mesh.castShadow = !it.ctx && spec.o >= 0.9; mesh.receiveShadow = true;
      mesh.userData.facadeOnly = it.mode === 'facade'; mesh.userData.dataOnly = it.mode === 'data';
      sc.add(mesh);
      (s.solids = s.solids || []).push(mesh);
      if (gr.edges.length) {
        var eg = T.mergeGeometries(gr.edges, false);
        var el = new T.LineSegments(eg, new T.LineBasicMaterial({ color: C.staticEdge || C.edge, transparent: true, opacity: C.staticEdgeOpacity == null ? 0.25 : C.staticEdgeOpacity, depthWrite: false }));
        el.userData.facadeOnly = mesh.userData.facadeOnly; el.userData.dataOnly = mesh.userData.dataOnly;
        sc.add(el); s.solids.push(el);
      }
    });
    if (!fitBox.isEmpty()) s.staticBox = fitBox;     // static parts frame the camera only when marked fit:true
  }

  // a data part drawn from a descriptor. e: "fill" = a translucent shell (the capacity) and a solid that fills it to the value
  function buildShape(row) {
    var g = row.g, geo = geom(g);
    if (!geo) return null;
    var open = OPEN[g.t];
    var mat = new T.MeshStandardMaterial({ color: colorFor(row), roughness: 0.5, metalness: 0.06, side: open ? T.DoubleSide : T.FrontSide });
    var mesh = new T.Mesh(geo, mat);
    mesh.castShadow = true; mesh.receiveShadow = true; mesh.userData.key = row.k;
    var edgeMat = new T.LineBasicMaterial({ color: C.edge, transparent: true, opacity: C.edgeOpacity });
    var grp = new T.Group(), out = { group: grp, mesh: mesh, mat: mat, edgeMat: edgeMat, pk: row.pk, h: row.h };
    grp.add(mesh);
    if (g.t === 'box' || g.t === 'ext' || g.ed) { out.edges = new T.LineSegments(new T.EdgesGeometry(geo, 30), edgeMat); grp.add(out.edges); }
    if (g.e === 'fill') {
      out.shell = new T.Mesh(geo, new T.MeshStandardMaterial({ color: C.shellColor || '#ffffff', transparent: true, opacity: C.shellOpacity == null ? 0.18 : C.shellOpacity,
        depthWrite: false, roughness: 0.2, metalness: 0.1 }));
      out.shell.userData.key = row.k;
      out.z0 = +g.z || 0;
      grp.add(out.shell);
      if (out.edges) { grp.remove(out.edges); out.edges = new T.LineSegments(new T.EdgesGeometry(geo, 30), edgeMat); grp.add(out.edges); }
    }
    return out;
  }

  // a node of the loaded model (C.model) bound to a row by name: its meshes share one data material; facade mode shows the model's own
  function buildNode(row) {
    var node = s0().nodes && s0().nodes[row.g.n];
    if (!node) return null;
    var mat = new T.MeshStandardMaterial({ color: colorFor(row), roughness: 0.5, metalness: 0.05 }), list = [];
    node.traverse(function (o) { if (o.isMesh) { if (!o.userData.orig) o.userData.orig = o.material; o.material = mat; o.userData.key = row.k; list.push(o); } });
    return { group: new T.Group(), mesh: list[0] || node, node: list, mat: mat, edgeMat: new T.LineBasicMaterial(), pk: row.pk, h: row.h };
  }
  function s0() { return W.__ts3 || {}; }

  function loadModel(s, sc) {
    try {
      var b64 = String(C.model.src).split(',').pop(), bin = atob(b64), buf = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
      new T.GLTFLoader().parse(buf.buffer, '', function (gl) {
        var root = gl.scene, M = C.model;
        root.scale.setScalar(M.s || 1);
        root.rotation.y = -(M.a || 0) * Math.PI / 180;
        if (M.p) root.position.set(M.p[0], M.p[2] || 0, M.p[1]);
        s.nodes = {};
        root.traverse(function (o) { if (o.name) s.nodes[o.name] = o; if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
        sc.add(root);
        root.updateMatrixWorld(true);
        s.modelBox = new T.Box3().setFromObject(root);
        s.fitKey = null;
        schedule(s);
      }, function (e) { s.modelErr = String(e && e.message || e); if (s.stage) s.stage.dataset.tsModelError = s.modelErr; });
    } catch (e) { s.modelErr = String(e); }
  }

  // moving vehicles (e.g. trains): decoration, never data. Each runs a fixed path [x,h,y,...]: rolls in braking, waits at
  // its stop, pulls out accelerating, then waits off-path until its cycle restarts. Reduced motion or a page with no
  // animation frames shows every vehicle standing at its stop.
  function movers(s, sc) {
    s.movers = [];
    (C.movers || []).forEach(function (mv) {
      var pts = [], cum = [0];
      for (var i = 0; i + 2 < mv.p.length; i += 3) pts.push(new T.Vector3(mv.p[i], mv.p[i + 1], mv.p[i + 2]));
      for (i = 1; i < pts.length; i++) cum.push(cum[i - 1] + pts[i].distanceTo(pts[i - 1]));
      var L = cum[cum.length - 1], len = mv.len || 25, gap = mv.gap || 0.8, w = mv.w || 2.9, h = mv.h || 3.8;
      var body = new T.BoxGeometry(len, h, w), band = new T.BoxGeometry(len * 0.94, h * 0.26, w * 1.02);
      var bodyMat = new T.MeshStandardMaterial({ color: mv.c, roughness: 0.45, metalness: 0.1 });
      var bandMat = new T.MeshStandardMaterial({ color: mv.c2 || '#1d2430', roughness: 0.3, metalness: 0.2 });
      var stripeMat = mv.c3 ? new T.MeshStandardMaterial({ color: mv.c3, roughness: 0.5 }) : null;
      var stripe = stripeMat ? new T.BoxGeometry(len * 0.98, h * 0.07, w * 1.03) : null;
      var cars = [];
      if (mv.shape === 'plane') { cars.push(plane(sc, mv, len, w, h, bodyMat, bandMat, stripeMat)); }
      for (var k = 0; k < (mv.shape === 'plane' ? 0 : (mv.cars || 1)); k++) {
        var g = new T.Group(), m0 = new T.Mesh(body, bodyMat), m1 = new T.Mesh(band, bandMat);
        m0.castShadow = true;
        m1.position.y = h * 0.14;
        g.add(m0, m1);
        if (stripe) { var m2 = new T.Mesh(stripe, stripeMat); m2.position.y = -h * 0.2; g.add(m2); }
        g.visible = false;
        sc.add(g);
        cars.push(g);
      }
      var trainLen = (mv.cars || 1) * (len + gap), v = mv.v || 22, stop = Math.min(mv.stop || L / 2, L - 1);
      var ta = 2 * stop / v, td = 2 * (L + trainLen - stop) / v, dwell = mv.dwell || 25;
      s.movers.push({ plane: mv.shape === 'plane', parked: !!mv.parked, pts: pts, cum: cum, L: L, cars: cars, len: len, gap: gap, h: h, stop: stop, ta: ta, td: td, dwell: dwell,
        cycle: Math.max(mv.cycle || 0, ta + dwell + td + 2), t0: mv.t0 || 0 });
    });
  }

  // a generic airliner (no livery): fuselage along x, nose and tail cones, swept wings and tailplane, two engines, a fin.
  // len = length, w = wingspan, h = fuselage diameter; c body, c2 fin, c3 engines and belly line
  function plane(sc, mv, len, w, h, bodyMat, finMat, engMat) {
    var g = new T.Group(), r = h / 2, add = function (geo, mat, x, y, z) {
      var m = new T.Mesh(geo, mat); m.position.set(x || 0, y || 0, z || 0); m.castShadow = true; g.add(m); return m; };
    var body = len * 0.72;
    add(new T.CylinderGeometry(r, r, body, 20).rotateZ(Math.PI / 2), bodyMat, len * 0.02, 0, 0);
    add(new T.SphereGeometry(r, 20, 12).scale(2.2, 1, 1), bodyMat, len * 0.02 + body / 2, 0, 0);
    add(new T.CylinderGeometry(r * 0.25, r, len * 0.25, 20).rotateZ(Math.PI / 2), bodyMat, len * 0.02 - body / 2 - len * 0.12, r * 0.35, 0);
    var planform = function (span, root, x0, sweep, tip) {
      var sh = new T.Shape();
      sh.moveTo(x0, 0); sh.lineTo(x0 - sweep, span / 2); sh.lineTo(x0 - sweep - tip, span / 2); sh.lineTo(x0 - root, 0);
      sh.lineTo(x0 - sweep - tip, -span / 2); sh.lineTo(x0 - sweep, -span / 2); sh.lineTo(x0, 0);
      return new T.ExtrudeGeometry(sh, { depth: r * 0.16, bevelEnabled: false }).rotateX(Math.PI / 2);
    };
    add(planform(w, len * 0.2, len * 0.12, len * 0.2, len * 0.07), bodyMat, 0, -r * 0.35, 0);
    add(planform(w * 0.34, len * 0.11, -len * 0.33, len * 0.08, len * 0.05), bodyMat, 0, r * 0.4, 0);
    var fin = new T.Shape(), fx = -len * 0.3;
    fin.moveTo(fx, 0); fin.lineTo(fx - len * 0.12, h * 1.9); fin.lineTo(fx - len * 0.19, h * 1.9); fin.lineTo(fx - len * 0.2, 0); fin.lineTo(fx, 0);
    add(new T.ExtrudeGeometry(fin, { depth: r * 0.18, bevelEnabled: false }).translate(0, 0, -r * 0.09), finMat || bodyMat, 0, r * 0.5, 0);
    [-1, 1].forEach(function (sd) {
      add(new T.CylinderGeometry(r * 0.42, r * 0.36, len * 0.12, 16).rotateZ(Math.PI / 2), engMat || finMat || bodyMat, len * 0.06, -r * 0.95, sd * w * 0.17);
    });
    g.rotation.order = 'YZX';
    g.visible = false;
    sc.add(g);
    return g;
  }

  function along(mv, d, out) {
    var c = mv.cum, i = 1;
    while (i < c.length - 1 && c[i] < d) i++;
    var a = mv.pts[i - 1], b = mv.pts[i], u = (d - c[i - 1]) / ((c[i] - c[i - 1]) || 1);
    out.pos.copy(a).lerp(b, Math.max(0, Math.min(1, u)));
    out.yaw = Math.atan2(-(b.z - a.z), b.x - a.x);
    out.pitch = Math.atan2(b.y - a.y, Math.hypot(b.x - a.x, b.z - a.z));
  }

  function moveAll(s, now) {
    if (!s.movers || !s.movers.length) return false;
    var o = { pos: new T.Vector3(), yaw: 0 }, still = reduce || document.hidden;
    s.movers.forEach(function (mv) {
      var t = ((now / 1000 + mv.t0) % mv.cycle + mv.cycle) % mv.cycle, head;
      if (still || mv.parked) head = mv.stop;
      else if (t < mv.ta) { var u = t / mv.ta; head = mv.stop * (1 - (1 - u) * (1 - u)); }
      else if (t < mv.ta + mv.dwell) head = mv.stop;
      else if (t < mv.ta + mv.dwell + mv.td) { var q = (t - mv.ta - mv.dwell) / mv.td; head = mv.stop + (mv.L + mv.cars.length * (mv.len + mv.gap) - mv.stop) * q * q; }
      else head = -1e9;
      mv.cars.forEach(function (g, k) {
        var c = head - k * (mv.len + mv.gap) - mv.len / 2;
        g.visible = c - mv.len / 2 >= 0 && c + mv.len / 2 <= mv.L;
        if (!g.visible) return;
        along(mv, c, o);
        g.position.set(o.pos.x, o.pos.y + mv.h / 2, o.pos.z);
        g.rotation.y = o.yaw;
        if (mv.plane) g.rotation.z = o.pitch;
      });
    });
    return !still;
  }

  function settle(s) {
    Object.keys(s.meshes).forEach(function (k) { var m = s.meshes[k]; if (m.grow) { m.grow = false; m.group.scale.y = 1; } });
    moveAll(s, performance.now());
    if (!s.lost) { s.renderer.render(s.scene, s.camera); placePins(s); }
  }

  // ---- timeline: one value per slot on every row (data-q). A strip under the scene: play, the slot's name, and a bar
  // per slot (the mean over the rows in view, in the ramp colour). "All" goes back to the rows' own value.
  function buildTimeline(s, stage) {
    var tl = C.timeline, bar = el('div', 'ts-tl');
    bar.innerHTML = '<button type="button" class="ts-play" aria-label="Play the day">' +
      '<svg viewBox="0 0 16 16" width="14" height="14"><path d="M4 2.5v11l9-5.5z" fill="currentColor"/></svg></button>' +
      '<div class="ts-now"><b></b><small></small></div><div class="ts-strip"></div>' +
      '<button type="button" class="ts-all">' + esc(tl.allLabel || 'All') + '</button>';
    stage.appendChild(bar);
    s.tl = { bar: bar, play: bar.querySelector('.ts-play'), now: bar.querySelector('.ts-now'), strip: bar.querySelector('.ts-strip'), all: bar.querySelector('.ts-all') };
    s.slot = tl.start == null ? null : tl.start;
    s.tl.play.addEventListener('click', function () { if (s.playT) stopPlay(s); else startPlay(s); });
    s.tl.all.addEventListener('click', function () { stopPlay(s); s.slot = null; sync(s); });
    s.tl.strip.addEventListener('pointerdown', function (e) {
      stopPlay(s);
      var pick = function (ev) {
        var r = s.tl.strip.getBoundingClientRect(), n = tl.labels.length;
        var i = Math.max(0, Math.min(n - 1, Math.floor((ev.clientX - r.left) / r.width * n)));
        if (i !== s.slot) { s.slot = i; sync(s); }
      };
      pick(e);
      s.tl.strip.setPointerCapture(e.pointerId);
      s.tl.strip.onpointermove = function (ev) { if (ev.buttons) pick(ev); };
    });
  }

  function startPlay(s) {
    if (reduce) return;
    s.tl.play.setAttribute('aria-pressed', 'true');
    s.tl.play.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14"><path d="M4 2.5h3v11H4zM9 2.5h3v11H9z" fill="currentColor"/></svg>';
    s.playT = setInterval(function () { s.slot = s.slot == null ? 0 : (s.slot + 1) % C.timeline.labels.length; sync(s); }, C.timeline.step || 900);
  }

  function stopPlay(s) {
    if (!s.playT) return;
    clearInterval(s.playT); s.playT = null;
    s.tl.play.setAttribute('aria-pressed', 'false');
    s.tl.play.innerHTML = '<svg viewBox="0 0 16 16" width="14" height="14"><path d="M4 2.5v11l9-5.5z" fill="currentColor"/></svg>';
  }

  function timeline(s, rows) {
    if (!s.tl) return;
    var tl = C.timeline, n = tl.labels.length, b = (rows.find(function (r) { return r.b.length; }) || { b: [] }).b, html = '';
    var live = rows.filter(function (r) { return r.s !== 'f' && r.q; });
    for (var i = 0; i < n; i++) {
      var sum = 0, k = 0;
      live.forEach(function (r) { var v = r.q[i]; if (v != null && isFinite(v)) { sum += v; k++; } });
      var v = k ? sum / k : null, j = 0;
      if (v != null) while (j < b.length && v >= b[j]) j++;
      var c = v == null ? C.noDataColor : C.ramp[Math.min(j, C.ramp.length - 1)], hgt = v == null ? 18 : Math.max(18, Math.min(100, v / (tl.max || 1) * 100));
      html += '<i title="' + esc(tl.labels[i]) + (v == null ? '' : ' · ' + esc(fmtV(v))) + '" class="' + (i === s.slot ? 'on' : '') + '"><u style="height:' + hgt.toFixed(0) + '%;background:' + c + '"></u>' +
        (i % (tl.every || 3) === 0 ? '<em>' + esc(tl.labels[i]) + '</em>' : '') + '</i>';
    }
    s.tl.strip.innerHTML = html;
    var mean = null;
    if (s.slot != null) {
      var sm = 0, kk = 0;
      live.forEach(function (r) { var v = r.q[s.slot]; if (v != null && isFinite(v)) { sm += v; kk++; } });
      mean = kk ? sm / kk : null;
    }
    s.tl.now.querySelector('b').textContent = s.slot == null ? (tl.allLabel || 'All') : tl.labels[s.slot];
    s.tl.now.querySelector('small').textContent = s.slot == null ? (tl.allNote || '') : (mean == null ? C.noData : (tl.meanLabel || 'mean') + ' ' + fmtV(mean));
    s.tl.all.setAttribute('aria-pressed', s.slot == null ? 'true' : 'false');
  }

  // ---- pins: the C.pins.n rows with the highest (or lowest) current value carry a label chip pinned to their top
  function pinsPick(s) {
    if (!C.pins || !s.pinLayer) return;
    var list = Object.keys(s.meshes).map(function (k) { return s.meshes[k]; }).filter(function (m) { return m.row && cur(m.row) != null; });
    var asc = C.pins.order === 'asc';
    list.sort(function (a, b) { return asc ? cur(a.row) - cur(b.row) : cur(b.row) - cur(a.row); });
    s.pinned = list.slice(0, C.pins.n || 3);
    while (s.pinEls.length < s.pinned.length) { var p = el('div', 'ts-pin' + (C.pinSide === 'right' ? ' r' : '')); s.pinLayer.appendChild(p); s.pinEls.push(p); }
    s.pinEls.forEach(function (p, i) {
      var m = s.pinned[i];
      if (!m) { p.style.display = 'none'; return; }
      p.style.display = '';
      p.innerHTML = '<i style="background:' + colorFor(m.row, 'energy') + '"></i><b>' + esc(m.row.l || (C.pinName ? String(m.row.n).split(' · ')[0] : (C.pinPrefix || '') + m.row.k)) + '</b><span>' + iso(fmtV(cur(m.row))) + '</span>';
    });
    s.dirty = true;
  }

  // pins on the photo. With C.plate.map {x, z0, y0, z1, y1} (image pixels: the floor at height z0 sits at y0, z1 at y1)
  // each pin sits on its floor; without a map they stack as a card in the photo's lower left corner
  function photoPins(s, w, h) {
    var P = C.plate, mp = P.map, iw = P.w, ih = P.h, sc = Math.max(w / iw, h / ih);
    var pos = (P.pos || '50% 50%').split(' ').map(function (t) { return parseFloat(t) / 100; });
    var ox = (w - iw * sc) * pos[0], oy = (h - ih * sc) * pos[1], placed = [];
    s.pinned.forEach(function (m, i) {
      var p = s.pinEls[i], x, y, lift = 0;
      if (mp) {
        var z = m.row.z + m.row.h / 2, yi = mp.y0 + (z - mp.z0) * (mp.y1 - mp.y0) / (mp.z1 - mp.z0);
        x = ox + mp.x * sc; y = oy + yi * sc;
        for (var it = 0; it < 6; it++) {
          if (!placed.some(function (q) { return Math.abs(q - (y - lift)) < 34; })) break;
          lift += 36;
        }
        placed.push(y - lift);
      } else { x = 20; y = h - 64 - i * 40; }
      p.style.visibility = 'visible';
      p.style.setProperty('--lift', lift + 'px');
      p.style.transform = 'translate(' + x.toFixed(1) + 'px,' + (y - lift).toFixed(1) + 'px)';
    });
  }

  function placePins(s) {
    if (!s.pinned || !s.stage) return;
    var w = s.stage.clientWidth, h = s.stage.clientHeight, v = new T.Vector3(), placed = [];
    if (s.mode === 'photo' && s.plate) { photoPins(s, w, h); return; }
    s.pinned.forEach(function (m, i) {
      if (!m.anchor) { var bx = new T.Box3(); (m.node || [m.shell || m.mesh]).forEach(function (o) { bx.expandByObject(o); }); m.anchor = new T.Vector3((bx.min.x + bx.max.x) / 2, bx.max.y, (bx.min.z + bx.max.z) / 2); }
      v.copy(m.anchor).project(s.camera);
      var p = s.pinEls[i], off = v.z > 1 || Math.abs(v.x) > 1.05 || Math.abs(v.y) > 1.05;
      var x = (v.x + 1) / 2 * w, y = (1 - v.y) / 2 * h, pw = p.offsetWidth || 140, lift = 0;
      // never on top of another pin: lift it (its stem grows) until it clears the ones already placed
      for (var it = 0; it < 6; it++) {
        var hit = placed.some(function (q) { return Math.abs(q.x - x) < (q.w + pw) / 2 + 6 && Math.abs(q.y - (y - lift)) < 34; });
        if (!hit) break;
        lift += 36;
      }
      placed.push({ x: x, y: y - lift, w: pw });
      p.style.visibility = off ? 'hidden' : 'visible';
      p.style.setProperty('--lift', lift + 'px');
      p.style.transform = 'translate(' + x.toFixed(1) + 'px,' + (y - lift).toFixed(1) + 'px)';
    });
  }

  function loop(s) {
    var ease = function (t) { return 1 - Math.pow(1 - t, 3); };
    (function frame() {
      if (s.lost) return;
      requestAnimationFrame(frame);
      if (!s.stage || !s.stage.isConnected) return;
      var now = performance.now(), busy = s.controls.update();
      Object.keys(s.meshes).forEach(function (k) {
        var m = s.meshes[k];
        if (m.grow) {
          if (m.start == null) m.start = now + m.delay;
          var t = Math.min(1, Math.max(0, (now - m.start) / 750));
          m.group.scale.y = Math.max(0.001, ease(t));
          if (t >= 1) m.grow = false;
          busy = true;
        }
        if (m.shell && m.fillTo != null && m.fill !== m.fillTo) {
          var df = m.fillTo - (m.fill == null ? m.fillTo : m.fill);
          m.fill = reduce || Math.abs(df) < 0.004 ? m.fillTo : m.fill + df * 0.18;
          m.mesh.scale.y = Math.max(0.001, m.fill);
          m.mesh.position.y = m.z0 * (1 - m.mesh.scale.y);
          busy = true;
        }
        if (m.to) {
          var u = reduce ? 1 : Math.min(1, (now - m.t0) / 450);
          m.mat.color.copy(m.from).lerp(m.to, ease(u));
          if (u >= 1) m.to = null;
          busy = true;
        }
      });
      if (moveAll(s, now)) busy = true;
      if (busy || s.dirty) { s.renderer.render(s.scene, s.camera); s.dirty = false; placePins(s); }
    })();
  }
})();
