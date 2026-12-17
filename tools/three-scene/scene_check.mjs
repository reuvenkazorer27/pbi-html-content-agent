// Scene gate: renders a 3D body preview (scene.py --preview) in headless Edge (software WebGL) and fails what a person
// would see as broken. No npm packages: Edge + DevTools protocol + Node's WebSocket, like fitcheck.mjs.
//   node scene_check.mjs a.html [b.html ...] [--shot out.png] [--min-fill 0.6]
// Per page:
//   ERRORS   no script error, no model load error
//   ROWS     every row became a part (a part whose shape cannot be built is reported, never guessed)
//   PIXELS   the canvas is not blank (>= 8% of its pixels differ from the background)
//   FILL     the model fills the stage: its projected box covers >= min-fill of the width OR the height (default 0.6),
//            and no more than 3% of it falls outside the stage (nothing cut off)
//   PINS     every pin is inside the stage, no two pins overlap, no pin covers the mode bar or the timeline
// Writes <page>.png (or --shot for the first page). Exit 1 on any failure.
import { spawn, spawnSync } from 'node:child_process';
import { writeFileSync, mkdtempSync, existsSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const args = process.argv.slice(2);
const opt = (k, d) => (args.includes(k) ? args[args.indexOf(k) + 1] : d);
const shot = opt('--shot', null), minFill = +opt('--min-fill', 0.6);
const pages = args.filter((a, i) => !a.startsWith('--') && !['--shot', '--min-fill'].includes(args[i - 1])).map(a => resolve(a));
const EDGE = [process.env.EDGE_PATH, 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  process.env.LOCALAPPDATA && join(process.env.LOCALAPPDATA, 'Microsoft/Edge/Application/msedge.exe')].find(p => p && existsSync(p));
if (!EDGE) { console.log('SCENE CHECK DID NOT RUN (Microsoft Edge not found - set EDGE_PATH)'); process.exit(2); }
const port = 9800 + Math.floor(Math.random() * 400);
const prof = mkdtempSync(join(tmpdir(), 'scck-'));
spawn(EDGE, ['--headless=new', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', `--remote-debugging-port=${port}`,
  `--user-data-dir=${prof}`, '--window-size=1920,1080', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
function shutdown() {
  const leaf = prof.split(/[\\/]/).pop();
  spawnSync('powershell', ['-NoProfile', '-Command',
    `Get-CimInstance Win32_Process -Filter "Name='msedge.exe'" | Where-Object { $_.CommandLine -and $_.CommandLine.Contains('${leaf}') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }`], { stdio: 'ignore' });
  try { rmSync(prof, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch {}
}
process.on('exit', shutdown);
const sleep = ms => new Promise(r => setTimeout(r, ms));
let target;
for (let i = 0; i < 60 && !target; i++) { await sleep(250); try { target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find(t => t.type === 'page'); } catch {} }
if (!target) { console.log('SCENE CHECK DID NOT RUN (Edge did not start)'); process.exit(2); }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r, { once: true }));
let id = 0; const pending = new Map(), errors = [];
ws.addEventListener('message', e => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === 'Runtime.exceptionThrown') errors.push(m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  if (m.method === 'Runtime.consoleAPICalled' && m.params.type === 'error') errors.push(m.params.args.map(a => a.value ?? a.description).join(' '));
});
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
await send('Runtime.enable');
await send('Page.enable');

const CHECK = `(function(){
  var s = window.__ts3, T = window.TS3, out = {};
  if (!s || !T) return { fatal: 'runtime did not start' };
  var st = s.stage, W = st.clientWidth, H = st.clientHeight;
  out.rows = document.querySelectorAll('.ts-d').length;
  out.parts = Object.keys(s.meshes).length;
  out.modelError = s.modelErr || null;
  // pixels: render now and read back in the same task (no preserveDrawingBuffer needed)
  s.renderer.render(s.scene, s.camera);
  var gl = s.renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4);
  gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
  var n = 0, lit = 0;
  for (var i = 0; i < px.length; i += 16) { n++; if (px[i + 3] > 20) lit++; }
  out.pixels = lit / n;
  // projected box of everything that should be framed (data parts, non-context statics, the model)
  var box = new T.Box3();
  Object.keys(s.meshes).forEach(function (k) { var m = s.meshes[k]; (m.node || [m.shell || m.mesh]).forEach(function (o) { box.expandByObject(o); }); });
  if (s.staticBox) box.union(s.staticBox);
  if (s.modelBox) box.union(s.modelBox);
  var mn = [1e9, 1e9], mx = [-1e9, -1e9], v = new T.Vector3(), inside = 0, total = 0;
  for (var a = 0; a < 2; a++) for (var b = 0; b < 2; b++) for (var c = 0; c < 2; c++) {
    v.set(a ? box.max.x : box.min.x, b ? box.max.y : box.min.y, c ? box.max.z : box.min.z).project(s.camera);
    var x = (v.x + 1) / 2 * W, y = (1 - v.y) / 2 * H;
    mn = [Math.min(mn[0], x), Math.min(mn[1], y)]; mx = [Math.max(mx[0], x), Math.max(mx[1], y)];
  }
  // what share of the parts' own anchor points are on screen (the box corners overstate a rotated scene)
  Object.keys(s.meshes).forEach(function (k) { var m = s.meshes[k], bb = new T.Box3(); (m.node || [m.shell || m.mesh]).forEach(function (o) { bb.expandByObject(o); });
    var cc = bb.getCenter(new T.Vector3()); [cc, new T.Vector3(cc.x, bb.max.y, cc.z)].forEach(function (p) { p.project(s.camera); total++; if (Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1) inside++; }); });
  out.cover = [Math.min(mx[0], W) - Math.max(mn[0], 0), Math.min(mx[1], H) - Math.max(mn[1], 0)].map(function (d, i) { return Math.max(0, d) / [W, H][i]; });
  out.partsOnScreen = total ? inside / total : 1;
  // pins
  var rect = function (e) { var r = e.getBoundingClientRect(), o = st.getBoundingClientRect(); return { l: r.left - o.left, t: r.top - o.top, r: r.right - o.left, b: r.bottom - o.top }; };
  var pins = [].slice.call(st.querySelectorAll('.ts-pin')).filter(function (p) { return p.style.display !== 'none' && p.style.visibility !== 'hidden'; }).map(rect);
  var bars = [].slice.call(st.querySelectorAll('.ts-modes,.ts-tl')).map(rect);
  var hit = function (a, b) { return a.l < b.r && b.l < a.r && a.t < b.b && b.t < a.b; };
  out.pins = pins.length;
  out.pinProblems = [];
  pins.forEach(function (p, i) {
    if (p.l < 0 || p.t < 0 || p.r > W || p.b > H) out.pinProblems.push('pin ' + (i + 1) + ' outside the stage');
    pins.slice(i + 1).forEach(function (q, j) { if (hit(p, q)) out.pinProblems.push('pins ' + (i + 1) + ' and ' + (i + j + 2) + ' overlap'); });
    bars.forEach(function (bb) { if (hit(p, bb)) out.pinProblems.push('pin ' + (i + 1) + ' covers a control'); });
  });
  return out;
})()`;

let allOk = true;
for (let p = 0; p < pages.length; p++) {
  errors.length = 0;
  await send('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: pathToFileURL(pages[p]).href });
  let r;
  for (let i = 0; i < 80; i++) {
    await sleep(150);
    r = await send('Runtime.evaluate', { expression: "!!(window.__ts3 && window.__ts3.syncs > 0 && (!window.__ts3.C.model || window.__ts3.modelBox || window.__ts3.modelErr))", returnByValue: true });
    if (r.result?.result?.value) break;
  }
  await sleep(900);
  const res = (await send('Runtime.evaluate', { expression: CHECK, returnByValue: true })).result?.result?.value || { fatal: 'check did not run' };
  const lines = [], fail = m => { lines.push('  FAIL ' + m); };
  if (res.fatal) fail(res.fatal + (errors.length ? ': ' + errors.slice(0, 3).join(' | ') : ''));
  else {
    if (errors.length) fail('script errors: ' + errors.slice(0, 3).join(' | '));
    if (res.modelError) fail('model did not load: ' + res.modelError);
    if (res.parts < res.rows) fail(`${res.rows - res.parts} of ${res.rows} rows have a shape that could not be built`);
    if (res.pixels < 0.08) fail(`canvas nearly blank (${(res.pixels * 100).toFixed(1)}% drawn)`);
    const cov = Math.max(res.cover[0], res.cover[1]);
    if (cov < minFill) fail(`model too small: covers ${(res.cover[0] * 100).toFixed(0)}% of the width, ${(res.cover[1] * 100).toFixed(0)}% of the height (min ${minFill * 100}%)`);
    if (res.partsOnScreen < 0.97) fail(`${((1 - res.partsOnScreen) * 100).toFixed(0)}% of the parts are off screen (cut off)`);
    res.pinProblems.forEach(fail);
  }
  const ok = lines.length === 0;
  allOk = allOk && ok;
  console.log(`== ${pages[p]}`);
  console.log(ok ? `SCENE OK  rows ${res.rows} · drawn ${(res.pixels * 100).toFixed(0)}% · cover ${res.cover.map(x => (x * 100).toFixed(0) + '%').join(' x ')} · pins ${res.pins}`
                 : 'SCENE FAIL\n' + lines.join('\n'));
  const img = await send('Page.captureScreenshot', { format: 'png' });
  const out = p === 0 && shot ? shot : pages[p].replace(/\.html?$/i, '') + '.png';
  writeFileSync(out, Buffer.from(img.result.data, 'base64'));
}
process.exit(allOk ? 0 : 1);
