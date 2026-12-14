// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Startup tab: the MMI startup animation editor.
//   Stage (800x480): click a layer to select it, drag to move, corner handles to resize (Shift keeps the shape), the
//   round handle to rotate. Every edit writes a keyframe at the playhead ("Keyframe" mode) or shifts the whole track
//   ("Move all keys" mode). Timeline: one row per layer (click the arrow for its position / size / rotation / opacity
//   rows); click a diamond to select it, drag it to retime, Del removes it; click the ruler to move the playhead.
//   Add: photos, vectors (SVG, drawn to a picture at the size you choose), text (the MMI's own fonts), video (cut into
//   frames). Keep or drop the car's original animation (each stock layer can be hidden, moved or retimed too).
//   "Card preview" compiles the project with the card builder's own code and plays THOSE bytes.
// Saved as ONE change (kind "startup") = the project the builder compiles; Export puts it in the full update, and
// "Export startup only" makes an add-on card that keeps everything else already installed on the car.
import * as M from './model.js';

let host, ctx;
const E = {
  info: null, pr: null, targets: [], meta: {}, sel: -1, key: null, t: 0, playing: false, mode: 'key',
  card: null, cardBmp: [], dirty: false, hist: [], fut: [], expanded: {}, pxPerMs: 0.12, scrollMs: 0, loading: false,
  loop: true, saveT: null, lastExport: null, busy: '',
};
const bmp = new Map();                       // 'stock:<i>' | 'asset:<name>' -> ImageBitmap
let stock = null;                            // run() of the base animation
const $ = (s) => host.querySelector(s);
const EASES = { 'Linear': null, 'Audi zoom (stock)': [0, 9000, 9900, 10000], 'Ease in-out': [4200, 0, 5800, 10000],
  'Ease out': [0, 0, 5800, 10000], 'Ease in': [4200, 0, 10000, 10000], 'Overshoot': [3400, 15600, 6400, 10000] };
const PROP_LABEL = { pos: 'position', size: 'size', rot: 'rotation', op: 'opacity' };
const PROP_COL = { pos: '#5aa9ff', size: '#c38bff', rot: '#f3c056', op: '#6fdc8c' };
const r = Math.round;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const fmtS = (ms) => (ms / 1000).toFixed(2) + ' s';

export function mount(h, c) {
  host = h; ctx = c;
  host.innerHTML = '<h2>Startup animation</h2><p class="hint">Open a car first.</p>';
  ctx.on('profile', () => load());
  ctx.on('tab', (t) => { if (t === 'startup') { if (!E.pr && ctx.S.profile) load(); requestAnimationFrame(tick); } });
  document.addEventListener('keydown', onKey);
}

// ------------------------------------------------------------------ load / save
async function load() {
  if (!ctx.S.profile || E.loading) return;
  E.loading = true;
  try {
    const vin = ctx.S.profile.vin;
    E.info = await ctx.api(`/api/startup/info?vin=${encodeURIComponent(vin)}`);
    const ch = ctx.S.changes.find((c) => c.kind === 'startup' && c.inputs && c.inputs.project);
    if (ch) {
      E.pr = ch.inputs.project; E.targets = ch.inputs.targets || []; E.meta = ch.inputs.editor || {};
    } else {
      E.targets = E.info.default_target ? [E.info.default_target] : [];
      E.meta = {};
      E.pr = { schema: 'oemu.startup/1', base: '', duration: 7000, eases: [], layers: [] };
      if (E.info.default_target) await setBase(E.info.default_target, true);
    }
    await loadBase(E.pr.base);
    await loadAssets();
    E.sel = -1; E.key = null; E.t = 0; E.hist = []; E.fut = []; E.card = null; E.dirty = false;
    layout(); refresh();
  } catch (e) {
    host.innerHTML = `<h2>Startup animation</h2><div class="badbox">Could not open the startup editor: ${ctx.esc(e.message)}</div>`;
  } finally { E.loading = false; }
}

async function loadBase(name) {
  stock = null;
  for (const k of [...bmp.keys()]) if (k.startsWith('stock:')) bmp.delete(k);
  if (!name) return;
  const r0 = await fetch(`/api/startup/stock?vin=${encodeURIComponent(ctx.S.profile.vin)}&name=${encodeURIComponent(name)}`);
  if (!r0.ok) throw new Error(`stock animation ${name} not in this car's firmware profile`);
  stock = M.run(await M.readCanim(new Uint8Array(await r0.arrayBuffer())));
  await Promise.all(stock.images.map(async (im, i) => { bmp.set('stock:' + i, await rgbaBitmap(im.rgba, im.w, im.h)); }));
}
const rgbaBitmap = (rgba, w, h) => createImageBitmap(new ImageData(new Uint8ClampedArray(rgba.buffer.slice(rgba.byteOffset, rgba.byteOffset + w * h * 4)), w, h));

async function loadAssets() {
  const names = new Set();
  for (const L of E.pr.layers) {
    if (L.src.png) names.add(L.src.png.slice(7));
    if (L.src.frames) L.src.frames.forEach((f) => names.add(f.slice(7)));
  }
  await Promise.all([...names].filter((n) => !bmp.has('asset:' + n)).map(async (n) => {
    try {
      const b = await (await fetch(ctx.assetUrl(n))).blob();
      bmp.set('asset:' + n, await createImageBitmap(b));
    } catch { /* missing picture: drawn as a grey box */ }
  }));
}

function title() {
  const base = E.pr.base ? E.pr.base.replace(/^AudiMIBHigh_SUA_|\.canim$/g, '') : 'black screen';
  const own = E.pr.layers.filter((L) => !L.src.stock).length;
  return `Startup animation: ${base}${own ? ` + ${own} layer${own === 1 ? '' : 's'}` : ''} -> ${E.targets.map((t) => t.replace(/^AudiMIBHigh_SUA_|\.canim$/g, '')).join(', ')}`;
}

function touch() { E.dirty = true; E.card = null; clearTimeout(E.saveT); E.saveT = setTimeout(save, 4000); refresh(); }
async function save() {
  clearTimeout(E.saveT);
  if (!E.dirty || !E.pr) return;
  E.dirty = false; status('Saving…');
  try {
    await ctx.upsertChange({ kind: 'startup', mod: 'startup', title: title(),
      inputs: { key: 'startup', project: E.pr, targets: E.targets, editor: E.meta } });
    status('Saved: the startup animation is in your update (Export tab) and in "Export startup only".');
  } catch (e) { E.dirty = true; status('Save failed: ' + e.message, true); }
  drawSide();
}
function status(t, bad) { const el = $('#su-status'); if (el) { el.textContent = t; el.classList.toggle('bad', !!bad); } }

// undo / redo: whole-project snapshots, taken when an edit STARTS
function snap() {
  E.hist.push(JSON.stringify({ pr: E.pr, targets: E.targets, meta: E.meta }));
  if (E.hist.length > 80) E.hist.shift();
  E.fut = [];
}
async function undo(redo) {
  const from = redo ? E.fut : E.hist, to = redo ? E.hist : E.fut;
  if (!from.length) return;
  to.push(JSON.stringify({ pr: E.pr, targets: E.targets, meta: E.meta }));
  const s = JSON.parse(from.pop());
  const baseChanged = s.pr.base !== E.pr.base;
  E.pr = s.pr; E.targets = s.targets; E.meta = s.meta;
  if (baseChanged) await loadBase(E.pr.base);
  await loadAssets();
  if (E.sel >= E.pr.layers.length) E.sel = -1;
  E.key = null; touch();
}

// ------------------------------------------------------------------ base animation
async function setBase(name, fresh) {
  const own = fresh ? [] : E.pr.layers.filter((L) => !L.src.stock);
  const ownEases = own.map((L) => remapEases(L, E.pr.eases));
  let base = { eases: [], layers: [], duration: 3000 };
  if (name) {
    const r0 = await fetch(`/api/startup/stock?vin=${encodeURIComponent(ctx.S.profile.vin)}&name=${encodeURIComponent(name)}`);
    const sc = M.run(await M.readCanim(new Uint8Array(await r0.arrayBuffer())));
    base = M.projectFromStock(name, sc);
  }
  const pr = { schema: 'oemu.startup/1', base: name || '', duration: Math.max(base.duration + 1000, fresh ? 0 : E.pr.duration),
    eases: [...base.eases], layers: [...base.layers] };
  own.forEach((L, i) => { pr.layers.push(applyEases(L, ownEases[i], pr.eases)); });
  E.pr = pr;
}
// a layer's ease references as values (to move it into another project's ease list)
function remapEases(L, eases) {
  const out = {};
  for (const p of ['pos', 'size']) out[p] = ((L.keys || {})[p] || []).map((k) => (k[3] >= 0 ? eases[k[3]] : null));
  return out;
}
function applyEases(L, vals, eases) {
  const L2 = JSON.parse(JSON.stringify(L));
  for (const p of ['pos', 'size']) ((L2.keys || {})[p] || []).forEach((k, i) => { k[3] = easeIndex(eases, vals[p][i]); });
  return L2;
}
function easeIndex(eases, e) {
  if (!e) return -1;
  let k = eases.findIndex((x) => x.join() === e.join());
  if (k < 0) { eases.push([...e]); k = eases.length - 1; }
  return k;
}

// ------------------------------------------------------------------ keys
function keyAt(L, prop, t) { return ((L.keys || {})[prop] || []).findIndex((k) => Math.abs(k[0] - t) < 0.5); }
function setKey(L, prop, t, vals, ease) {
  L.keys = L.keys || {};
  const ks = L.keys[prop] = L.keys[prop] || [];
  t = clamp(r(t), 0, E.pr.duration);
  let row;
  if (prop === 'pos' || prop === 'size') row = [t, r(vals[0] * 100), r(vals[1] * 100), -1];
  else if (prop === 'rot') row = [t, r(vals[0] * 1e6)];
  else row = [t, clamp(r(vals[0] * 100), 0, 10000)];
  if (prop === 'size') { row[1] = Math.max(1, row[1]); row[2] = Math.max(1, row[2]); }
  const i = keyAt(L, prop, t);
  if (i >= 0) {
    if (row.length === 4) row[3] = ease === undefined ? ks[i][3] : ease;
    ks[i] = row;
  } else {
    if (row.length === 4) row[3] = ease === undefined ? defaultEase() : ease;
    ks.push(row); ks.sort((a, b) => a[0] - b[0]);
  }
}
function defaultEase() { const v = EASES[$('#su-ease') ? $('#su-ease').value : 'Linear']; return v ? easeIndex(E.pr.eases, v) : -1; }
// write a transform at the playhead (Keyframe mode) or shift the whole track (Move all keys mode)
function writeProp(L, prop, vals, before) {
  const ks = (L.keys || {})[prop] || [];
  if (E.mode === 'shift' && ks.length && !(prop === 'op')) {
    const d = vals.map((v, j) => v - before[j]);
    for (const k of ks) {
      if (prop === 'pos' || prop === 'size') { k[1] = r(k[1] + d[0] * 100); k[2] = r(k[2] + d[1] * 100); if (prop === 'size') { k[1] = Math.max(1, k[1]); k[2] = Math.max(1, k[2]); } }
      else k[1] = r(k[1] + d[0] * 1e6);
    }
    return;
  }
  setKey(L, prop, E.t, vals);
}
function stateNow(L) {
  if (L.src.frames) {
    const slots = M.frameSlots(E.pr, L);
    const s = slots.find(([a, b]) => a <= E.t && E.t < b);
    return M.layerState(E.pr, L, s ? s[0] : E.t);
  }
  return M.layerState(E.pr, L, E.t);
}

// ------------------------------------------------------------------ layout
function layout() {
  const esc = ctx.esc, slots = E.info.slots.filter((s) => s.anim !== 'animated_black_800_480.canim');
  host.innerHTML = `
  <div class="su">
    <div class="su-bar">
      <label>Start from <select id="su-base"><option value="">Black screen (nothing of the original)</option>
        ${slots.map((s) => `<option value="${esc(s.anim)}">${esc(s.anim.replace(/^AudiMIBHigh_SUA_|\.canim$/g, '').replace('_', ' '))} original</option>`).join('')}</select></label>
      <label>Length <input id="su-dur" type="number" min="0.5" max="30" step="0.1" style="width:64px"> s</label>
      <span class="su-sep"></span>
      <span class="su-add">Add: <button data-add="photo">Photo</button><button data-add="svg">Vector (SVG)</button>
        <button data-add="text">Text</button><button data-add="video">Video</button></span>
      <span class="su-sep"></span>
      <button id="su-undo" title="Undo (Ctrl+Z)">&#8630;</button><button id="su-redo" title="Redo (Ctrl+Y)">&#8631;</button>
      <span class="su-mode" title="What dragging on the screen does"><label><input type="radio" name="su-mode" value="key" checked> Keyframe at playhead</label>
        <label><input type="radio" name="su-mode" value="shift"> Move all keys</label></span>
      <label title="Easing of new position/size keyframes">Ease <select id="su-ease">${Object.keys(EASES).map((k) => `<option>${k}</option>`).join('')}</select></label>
    </div>
    <div class="su-main">
      <div class="su-left">
        <div class="su-stage-wrap"><canvas id="su-stage" width="800" height="480"></canvas><div id="su-badge" class="su-badge" hidden>CARD PREVIEW</div></div>
        <div class="su-transport">
          <button id="su-play" class="primary">&#9654; Play</button><button id="su-home" title="Start">&#9198;</button>
          <button id="su-prevk" title="Previous keyframe">&#9664;&#9670;</button><button id="su-nextk" title="Next keyframe">&#9670;&#9654;</button>
          <span id="su-time" class="su-time"></span>
          <label><input type="checkbox" id="su-loop" checked> loop</label>
          <label title="Timeline zoom">zoom <input type="range" id="su-zoom" min="0.03" max="0.6" step="0.01" value="0.12"></label>
          <button id="su-card" title="Compile with the card builder and play the exact bytes the card will carry">Card preview</button>
        </div>
        <canvas id="su-tl" class="su-tl" height="200"></canvas>
        <div id="su-import" class="su-import" hidden></div>
      </div>
      <div class="su-side" id="su-side"></div>
    </div>
    <div class="su-foot"><span id="su-status" class="hint"></span><span id="su-budget" class="hint"></span></div>
  </div>`;
  $('#su-base').value = E.pr.base || '';
  $('#su-base').onchange = async () => {
    snap(); status('Loading the base animation…');
    try { await setBase($('#su-base').value, false); await loadBase(E.pr.base); E.sel = -1; E.key = null; touch(); status(''); }
    catch (e) { status(e.message, true); }
  };
  $('#su-dur').onchange = () => { snap(); E.pr.duration = clamp(r(+$('#su-dur').value * 1000), E.info.limits.min_ms, E.info.limits.max_ms); clampKeys(); touch(); };
  host.querySelectorAll('[data-add]').forEach((b) => { b.onclick = () => addMedia(b.dataset.add); });
  $('#su-undo').onclick = () => undo(false); $('#su-redo').onclick = () => undo(true);
  host.querySelectorAll('[name=su-mode]').forEach((x) => { x.onchange = () => { E.mode = x.value; }; });
  $('#su-play').onclick = togglePlay;
  $('#su-home').onclick = () => { E.t = 0; refresh(); };
  $('#su-prevk').onclick = () => jumpKey(-1); $('#su-nextk').onclick = () => jumpKey(1);
  $('#su-loop').onchange = () => { E.loop = $('#su-loop').checked; };
  $('#su-zoom').oninput = () => { E.pxPerMs = +$('#su-zoom').value; drawTimeline(); };
  $('#su-card').onclick = cardPreview;
  stageEvents(); timelineEvents();
  new ResizeObserver(() => drawTimeline()).observe($('#su-tl'));
}

function clampKeys() {
  for (const L of E.pr.layers) for (const p of M.PROPS) for (const k of ((L.keys || {})[p] || [])) k[0] = Math.min(k[0], E.pr.duration);
  if (E.t > E.pr.duration) E.t = E.pr.duration;
}

function refresh() {
  if (!$('#su-stage')) return;
  $('#su-dur').value = (E.pr.duration / 1000).toFixed(1);
  drawStage(); drawTimeline(); drawSide(); budget();
}

// ------------------------------------------------------------------ playback
let last = 0;
function tick(now) {
  if (ctx.S.tab !== 'startup' || !E.pr) { last = 0; return; }
  if (E.playing) {
    E.t += now - (last || now);
    const end = E.card ? E.card.total : E.pr.duration;
    if (E.t >= end) { if (E.loop) E.t = 0; else { E.t = end; E.playing = false; playBtn(); } }
    drawStage(); drawPlayhead();
  }
  last = now;
  requestAnimationFrame(tick);
}
function togglePlay() { E.playing = !E.playing; if (E.playing && E.t >= E.pr.duration) E.t = 0; playBtn(); if (!E.playing) refresh(); }
function playBtn() { const b = $('#su-play'); if (b) b.innerHTML = E.playing ? '&#10074;&#10074; Pause' : '&#9654; Play'; }
function jumpKey(dir) {
  const L = E.pr.layers[E.sel];
  const times = new Set();
  for (const X of L ? [L] : E.pr.layers) for (const p of M.PROPS) for (const k of ((X.keys || {})[p] || [])) times.add(k[0]);
  const list = [...times].sort((a, b) => a - b);
  const n = dir > 0 ? list.find((x) => x > E.t + 0.5) : [...list].reverse().find((x) => x < E.t - 0.5);
  if (n !== undefined) { E.t = n; E.playing = false; playBtn(); refresh(); }
}

// ------------------------------------------------------------------ stage
function drawStage() {
  const cv = $('#su-stage'); if (!cv) return;
  const c = cv.getContext('2d');
  c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = '#000'; c.fillRect(0, 0, 800, 480);
  $('#su-badge').hidden = !E.card;
  if (E.card) {
    const S = M.stateAt(E.card.m, E.t);
    for (const k of E.card.m.scene) drawSprite(c, E.cardBmp[E.card.m.sprites[k].img], S[k]);
  } else {
    for (const v of M.projectState(E.pr, E.t)) {
      const L = E.pr.layers[v.li];
      drawSprite(c, bitmapOf(L, v.frame), v.s);
    }
    const L = E.pr.layers[E.sel];
    if (L && !L.hidden) drawSelection(c, stateNow(L));
  }
  $('#su-time').textContent = `${fmtS(E.t)} / ${fmtS(E.card ? E.card.total : E.pr.duration)}`;
}
function bitmapOf(L, frame) {
  if (L.src.stock !== undefined) return bmp.get('stock:' + L.src.stock);
  if (L.src.png) return bmp.get('asset:' + L.src.png.slice(7));
  if (L.src.frames) return bmp.get('asset:' + L.src.frames[frame || 0].slice(7));
  return null;
}
function drawSprite(c, b, s) {
  if (s.op <= 0.01 || s.w < 0.5 || s.h < 0.5) return;
  c.save(); c.globalAlpha = Math.min(1, s.op / 100); c.translate(s.x, s.y); c.rotate(s.rot);
  if (b) c.drawImage(b, -s.w / 2, -s.h / 2, s.w, s.h); else { c.fillStyle = '#555'; c.fillRect(-s.w / 2, -s.h / 2, s.w, s.h); }
  c.restore();
}
const HANDLE = 7;
function drawSelection(c, s) {
  c.save(); c.translate(s.x, s.y); c.rotate(s.rot);
  c.strokeStyle = '#ff2a45'; c.lineWidth = 1.5; c.setLineDash([5, 4]); c.strokeRect(-s.w / 2, -s.h / 2, s.w, s.h); c.setLineDash([]);
  c.fillStyle = '#fff';
  for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { c.fillRect(sx * s.w / 2 - HANDLE / 2, sy * s.h / 2 - HANDLE / 2, HANDLE, HANDLE); c.strokeRect(sx * s.w / 2 - HANDLE / 2, sy * s.h / 2 - HANDLE / 2, HANDLE, HANDLE); }
  c.beginPath(); c.moveTo(0, -s.h / 2); c.lineTo(0, -s.h / 2 - 22); c.stroke();
  c.beginPath(); c.arc(0, -s.h / 2 - 26, 5, 0, Math.PI * 2); c.fill(); c.stroke();
  c.restore();
  if (s.op <= 0.01) { c.save(); c.fillStyle = '#ff8a73'; c.font = '12px Segoe UI'; c.fillText('hidden at this time (opacity 0)', s.x - 80, s.y); c.restore(); }
}
function toLocal(s, x, y) { const dx = x - s.x, dy = y - s.y, cs = Math.cos(-s.rot), sn = Math.sin(-s.rot); return [dx * cs - dy * sn, dx * sn + dy * cs]; }
function toWorld(s, lx, ly) { const cs = Math.cos(s.rot), sn = Math.sin(s.rot); return [s.x + lx * cs - ly * sn, s.y + lx * sn + ly * cs]; }
function hitHandle(s, x, y) {
  const [lx, ly] = toLocal(s, x, y), tol = HANDLE + 3;
  if (Math.hypot(lx, ly + s.h / 2 + 26) < 9) return { kind: 'rot' };
  for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) if (Math.abs(lx - sx * s.w / 2) < tol && Math.abs(ly - sy * s.h / 2) < tol) return { kind: 'size', sx, sy };
  if (Math.abs(lx) <= s.w / 2 && Math.abs(ly) <= s.h / 2) return { kind: 'move' };
  return null;
}
function stagePoint(ev) { const b = $('#su-stage').getBoundingClientRect(); return [(ev.clientX - b.left) * 800 / b.width, (ev.clientY - b.top) * 480 / b.height]; }

function stageEvents() {
  const cv = $('#su-stage');
  let drag = null;
  cv.onpointerdown = (ev) => {
    if (E.card) { E.card = null; E.playing = false; playBtn(); refresh(); return; }
    const [x, y] = stagePoint(ev);
    let L = E.pr.layers[E.sel], h = L && !L.hidden ? hitHandle(stateNow(L), x, y) : null;
    if (!h) {                                          // pick the top visible layer under the pointer
      const vis = M.projectState(E.pr, E.t).filter((v) => v.s.op > 0.01).reverse();
      const hit = vis.find((v) => { const [lx, ly] = toLocal(v.s, x, y); return Math.abs(lx) <= v.s.w / 2 && Math.abs(ly) <= v.s.h / 2; });
      E.sel = hit ? hit.li : -1; E.key = null;
      L = E.pr.layers[E.sel]; h = L ? { kind: 'move' } : null;
      refresh();
      if (!L) return;
    }
    E.playing = false; playBtn();
    snap();
    const s0 = stateNow(L);
    drag = { h, s0, x, y, L };
    cv.setPointerCapture(ev.pointerId);
  };
  cv.onpointermove = (ev) => {
    const [x, y] = stagePoint(ev);
    if (!drag) {
      const L = E.pr.layers[E.sel], h = L && !L.hidden && !E.card ? hitHandle(stateNow(L), x, y) : null;
      cv.style.cursor = !h ? 'default' : h.kind === 'move' ? 'move' : h.kind === 'rot' ? 'grab' : (h.sx * h.sy > 0 ? 'nwse-resize' : 'nesw-resize');
      return;
    }
    const { h, s0, L } = drag;
    if (h.kind === 'move') {
      let nx = s0.x + x - drag.x, ny = s0.y + y - drag.y;
      if (ev.shiftKey) { if (Math.abs(x - drag.x) > Math.abs(y - drag.y)) ny = s0.y; else nx = s0.x; }
      for (const [g, v] of [[400, 'x'], [240, 'y']]) { const cur = v === 'x' ? nx : ny; if (Math.abs(cur - g) < 4 && !ev.altKey) { if (v === 'x') nx = g; else ny = g; } }
      writeProp(L, 'pos', [nx, ny], [s0.x, s0.y]);
    } else if (h.kind === 'size') {
      const [mx, my] = toLocal(s0, x, y), ox = -h.sx * s0.w / 2, oy = -h.sy * s0.h / 2;
      let w = Math.max(2, Math.abs(mx - ox)), hh = Math.max(2, Math.abs(my - oy));
      if (ev.shiftKey) { const k = Math.max(w / s0.w, hh / s0.h); w = s0.w * k; hh = s0.h * k; }
      const cxl = ox + h.sx * w / 2, cyl = oy + h.sy * hh / 2, [cx, cy] = toWorld(s0, cxl, cyl);
      writeProp(L, 'size', [w, hh], [s0.w, s0.h]);
      writeProp(L, 'pos', [cx, cy], [s0.x, s0.y]);
    } else if (h.kind === 'rot') {
      let a = Math.atan2(y - s0.y, x - s0.x) + Math.PI / 2;
      if (ev.shiftKey) a = Math.round(a / (Math.PI / 12)) * (Math.PI / 12);
      writeProp(L, 'rot', [a], [s0.rot]);
    }
    drawStage(); drawTimeline();
  };
  cv.onpointerup = () => { if (drag) { drag = null; touch(); } };
  cv.ondblclick = () => { const L = E.pr.layers[E.sel]; if (L && E.meta[L.id] && E.meta[L.id].type === 'text') editText(L); };
}

// ------------------------------------------------------------------ timeline
const TL = { name: 170, ruler: 22, row: 22, sub: 18 };
function tlRows() {
  const rows = [];
  [...E.pr.layers.keys()].reverse().forEach((li) => {
    rows.push({ li, prop: null, h: TL.row });
    if (E.expanded[E.pr.layers[li].id]) for (const p of M.PROPS) rows.push({ li, prop: p, h: TL.sub });
  });
  return rows;
}
const msToX = (ms) => TL.name + (ms - E.scrollMs) * E.pxPerMs;
const xToMs = (x) => (x - TL.name) / E.pxPerMs + E.scrollMs;
function drawTimeline() {
  const cv = $('#su-tl'); if (!cv || !E.pr) return;
  const rows = tlRows(), H = TL.ruler + rows.reduce((a, b) => a + b.h, 0) + 6;
  const W = cv.clientWidth || 800;
  if (cv.width !== W) cv.width = W;
  if (cv.height !== H) { cv.height = H; cv.style.height = H + 'px'; }
  const c = cv.getContext('2d');
  c.fillStyle = '#0b0d12'; c.fillRect(0, 0, W, H);
  // ruler
  c.fillStyle = '#151922'; c.fillRect(0, 0, W, TL.ruler);
  const step = [50, 100, 250, 500, 1000, 2000].find((s) => s * E.pxPerMs >= 60) || 2000;
  c.font = '10px Segoe UI'; c.textBaseline = 'middle';
  for (let ms = Math.floor(E.scrollMs / step) * step; msToX(ms) < W; ms += step) {
    if (ms < 0) continue;
    const x = msToX(ms); if (x < TL.name) continue;
    c.fillStyle = '#3a4252'; c.fillRect(x, 0, 1, H);
    c.fillStyle = '#8b93a3'; c.fillText((ms / 1000).toFixed(ms % 1000 ? 2 : 0) + 's', x + 3, 11);
  }
  // end of animation
  const xe = msToX(E.pr.duration); c.fillStyle = 'rgba(0,0,0,.55)'; c.fillRect(Math.max(xe, TL.name), TL.ruler, W, H);
  c.fillStyle = '#d0102c'; c.fillRect(xe, 0, 2, H);
  let y = TL.ruler;
  for (const row of rows) {
    const L = E.pr.layers[row.li], sel = row.li === E.sel;
    c.fillStyle = sel && !row.prop ? '#221318' : row.prop ? '#0f1218' : '#11141b'; c.fillRect(0, y, W, row.h);
    c.fillStyle = '#2a303c'; c.fillRect(0, y + row.h - 1, W, 1);
    c.fillStyle = L.hidden ? '#5b6270' : (sel ? '#fff' : '#cfd3da'); c.font = (row.prop ? '11px' : '12px') + ' Segoe UI';
    if (!row.prop) {
      c.fillText((E.expanded[L.id] ? '▾ ' : '▸ ') + (L.name || L.id).slice(0, 22), 6, y + row.h / 2);
      // visible span bar (opacity > 0)
      c.fillStyle = L.src.stock !== undefined ? 'rgba(160,170,190,.18)' : L.src.frames ? 'rgba(111,220,140,.18)' : 'rgba(255,42,69,.2)';
      spans(L).forEach(([a, b]) => c.fillRect(Math.max(TL.name, msToX(a)), y + 4, Math.max(0, msToX(b) - Math.max(TL.name, msToX(a))), row.h - 8));
    } else { c.fillStyle = PROP_COL[row.prop]; c.fillText('   ' + PROP_LABEL[row.prop], 6, y + row.h / 2); }
    const props = row.prop ? [row.prop] : M.PROPS;
    const times = new Map();
    for (const p of props) for (const [i, k] of ((L.keys || {})[p] || []).entries()) { const t = k[0]; (times.get(t) || times.set(t, []).get(t)).push([p, i]); }
    for (const [t, list] of times) {
      const x = msToX(t); if (x < TL.name - 4) continue;
      const isSel = E.key && E.key.li === row.li && list.some(([p, i]) => E.key.items.some((q) => q[0] === p && q[1] === i));
      diamond(c, x, y + row.h / 2, row.prop ? 5 : 6, isSel ? '#fff' : (row.prop ? PROP_COL[row.prop] : '#e6e8ec'), isSel);
    }
    y += row.h;
  }
  c.fillStyle = '#2a303c'; c.fillRect(TL.name - 1, 0, 1, H);
  drawPlayhead();
}
function spans(L) {
  if (L.src.frames) { const sl = M.frameSlots(E.pr, L); return sl.length ? [[sl[0][0], sl[sl.length - 1][1]]] : []; }
  const out = []; let a = null;
  for (let t = 0; t <= E.pr.duration; t += 20) {
    const v = M.layerState(E.pr, L, t).op > 0.01;
    if (v && a === null) a = t; if (!v && a !== null) { out.push([a, t]); a = null; }
  }
  if (a !== null) out.push([a, E.pr.duration]);
  return out;
}
function diamond(c, x, y, s, col, sel) {
  c.save(); c.translate(x, y); c.rotate(Math.PI / 4); c.fillStyle = col; c.fillRect(-s / 2 - 1, -s / 2 - 1, s + 2, s + 2);
  if (sel) { c.strokeStyle = '#ff2a45'; c.lineWidth = 2; c.strokeRect(-s / 2 - 2, -s / 2 - 2, s + 4, s + 4); }
  c.restore();
}
function drawPlayhead() {
  const cv = $('#su-tl'); if (!cv) return;
  const c = cv.getContext('2d'), x = msToX(E.t);
  // repaint only the old/new playhead column is fiddly; a cheap overlay line is enough while playing
  if (E.playing) { drawTimelineNoHead(); }
  c.fillStyle = '#ff2a45'; c.fillRect(x - 1, 0, 2, cv.height);
  c.beginPath(); c.moveTo(x - 6, 0); c.lineTo(x + 6, 0); c.lineTo(x, 8); c.fill();
  $('#su-time') && ($('#su-time').textContent = `${fmtS(E.t)} / ${fmtS(E.card ? E.card.total : E.pr.duration)}`);
}
let noHead = false;
function drawTimelineNoHead() { if (noHead) return; noHead = true; const p = E.playing; E.playing = false; drawTimeline(); E.playing = p; noHead = false; }

function tlHit(x, y) {
  let yy = TL.ruler;
  for (const row of tlRows()) {
    if (y >= yy && y < yy + row.h) {
      const L = E.pr.layers[row.li];
      if (x < TL.name) return { row, area: 'name' };
      const props = row.prop ? [row.prop] : M.PROPS;
      let best = null;
      for (const p of props) for (const [i, k] of ((L.keys || {})[p] || []).entries()) {
        const d = Math.abs(msToX(k[0]) - x);
        if (d <= 6 && (!best || d < best.d - 0.01)) best = { d, t: k[0] };
      }
      if (best) {
        const items = [];
        for (const p of props) ((L.keys || {})[p] || []).forEach((k, i) => { if (k[0] === best.t) items.push([p, i]); });
        return { row, area: 'key', t: best.t, items };
      }
      return { row, area: 'track' };
    }
    yy += row.h;
  }
  return { area: y < TL.ruler ? 'ruler' : 'none' };
}
function timelineEvents() {
  const cv = $('#su-tl');
  let drag = null;
  cv.onpointerdown = (ev) => {
    const b = cv.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top;
    const h = tlHit(x, y);
    E.playing = false; playBtn();
    if (h.area === 'name') {
      const L = E.pr.layers[h.row.li];
      if (x < 18 && !h.row.prop) E.expanded[L.id] = !E.expanded[L.id];
      E.sel = h.row.li; E.key = null; refresh(); return;
    }
    if (h.area === 'key') {
      E.sel = h.row.li; E.key = { li: h.row.li, t: h.t, items: h.items }; E.t = h.t;
      snap();
      drag = { t0: h.t, x0: x, li: h.row.li, items: h.items, moved: false };
      cv.setPointerCapture(ev.pointerId); refresh(); return;
    }
    if (h.area === 'track') { E.sel = h.row.li; E.key = null; }
    E.t = clamp(xToMs(x), 0, E.pr.duration); drag = { scrub: true }; cv.setPointerCapture(ev.pointerId); refresh();
  };
  cv.onpointermove = (ev) => {
    if (!drag) return;
    const b = cv.getBoundingClientRect(), x = ev.clientX - b.left;
    if (drag.scrub) { E.t = clamp(xToMs(x), 0, E.pr.duration); drawStage(); drawTimeline(); drawSide(); return; }
    let nt = drag.t0 + (x - drag.x0) / E.pxPerMs;
    nt = ev.shiftKey ? r(nt) : r(nt / 10) * 10;
    nt = clamp(nt, 0, E.pr.duration);
    const L = E.pr.layers[drag.li];
    for (const [p, i] of drag.items) L.keys[p][i][0] = nt;
    drag.moved = true; E.t = nt; E.key.t = nt;
    drawStage(); drawTimeline();
  };
  cv.onpointerup = () => {
    if (drag && drag.items && drag.moved) {
      const L = E.pr.layers[drag.li];
      const moved = drag.items.map(([p, i]) => [p, L.keys[p][i]]);
      for (const p of M.PROPS) if (L.keys[p]) L.keys[p].sort((a, b) => a[0] - b[0]);
      // a key dropped on another key of the same track replaces it
      for (const [p, k] of moved) { const ks = L.keys[p]; for (let i = ks.length - 1; i >= 0; i--) if (ks[i] !== k && ks[i][0] === k[0]) ks.splice(i, 1); }
      E.key.items = moved.map(([p, k]) => [p, L.keys[p].indexOf(k)]);
      touch();
    } else if (drag && drag.items) E.hist.pop();
    drag = null;
  };
  cv.onwheel = (ev) => {
    if (ev.ctrlKey) { ev.preventDefault(); E.pxPerMs = clamp(E.pxPerMs * (ev.deltaY < 0 ? 1.15 : 0.87), 0.03, 0.6); $('#su-zoom').value = E.pxPerMs; }
    else if (Math.abs(ev.deltaX) > Math.abs(ev.deltaY) || ev.shiftKey) { ev.preventDefault(); E.scrollMs = Math.max(0, E.scrollMs + (ev.deltaX || ev.deltaY) / E.pxPerMs); }
    else return;
    drawTimeline();
  };
}
function deleteKey() {
  if (!E.key) return;
  const L = E.pr.layers[E.key.li];
  snap();
  for (const [p] of E.key.items) {
    const ks = L.keys[p];
    if (ks.length <= 1) continue;                     // a track keeps one key (its value)
    const i = ks.findIndex((k) => k[0] === E.key.t); if (i >= 0) ks.splice(i, 1);
  }
  E.key = null; touch();
}

function onKey(ev) {
  if (ctx.S.tab !== 'startup' || !E.pr) return;
  if (/^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement && document.activeElement.tagName)) return;
  if (ev.key === ' ') { ev.preventDefault(); togglePlay(); }
  else if ((ev.key === 'Delete' || ev.key === 'Backspace') && E.key) { ev.preventDefault(); deleteKey(); }
  else if (ev.ctrlKey && (ev.key === 'z' || ev.key === 'Z')) { ev.preventDefault(); undo(ev.shiftKey); }
  else if (ev.ctrlKey && (ev.key === 'y' || ev.key === 'Y')) { ev.preventDefault(); undo(true); }
  else if (ev.key.startsWith('Arrow') && E.sel >= 0) {
    ev.preventDefault();
    const L = E.pr.layers[E.sel], s = stateNow(L), d = ev.shiftKey ? 10 : 1;
    snap();
    const dx = ev.key === 'ArrowLeft' ? -d : ev.key === 'ArrowRight' ? d : 0, dy = ev.key === 'ArrowUp' ? -d : ev.key === 'ArrowDown' ? d : 0;
    writeProp(L, 'pos', [s.x + dx, s.y + dy], [s.x, s.y]); touch();
  } else if (ev.key === 'Home') { E.t = 0; refresh(); }
}

// ------------------------------------------------------------------ side panel: layers + properties + export
function drawSide() {
  const side = $('#su-side'); if (!side || !E.pr) return;
  const esc = ctx.esc, L = E.pr.layers[E.sel];
  const ch = ctx.S.changes.find((c) => c.kind === 'startup');
  const slots = E.info.slots.filter((s) => s.anim !== 'animated_black_800_480.canim');
  const all = E.targets.length > 1;
  const focus = document.activeElement && side.contains(document.activeElement) ? document.activeElement.id : null;
  side.innerHTML = `
    <h3>Layers <span class="hint">(top first)</span></h3>
    <div class="su-layers">${[...E.pr.layers.keys()].reverse().map((i) => {
      const X = E.pr.layers[i];
      const kind = X.src.stock !== undefined ? 'original' : X.src.frames ? `video ${X.src.frames.length} fr` : (E.meta[X.id] && E.meta[X.id].type) || 'photo';
      return `<div class="su-layer ${i === E.sel ? 'on' : ''} ${X.hidden ? 'off' : ''}" data-li="${i}">
        <button data-eye="${i}" title="${X.hidden ? 'Show' : 'Hide'} (hidden layers are not on the card)">${X.hidden ? '&#9711;' : '&#9673;'}</button>
        <span class="n">${esc(X.name || X.id)}</span><small>${esc(kind)}</small></div>`;
    }).join('') || '<p class="hint">No layers. Add a photo, vector, text or video.</p>'}</div>
    ${L ? props(L) : '<p class="hint">Click a layer on the screen or in the list to edit it.</p>'}
    <h3>On the car</h3>
    <div class="form-grid"><span>Replace</span><select id="su-target">${slots.map((s) => `<option value="${esc(s.anim)}">${esc(s.anim.replace(/^AudiMIBHigh_SUA_|\.canim$/g, ''))} startup file</option>`).join('')}</select>
      <span></span><label><input type="checkbox" id="su-all" ${all ? 'checked' : ''}> every model's startup file (shows whatever startup screen the car is coded to)</label></div>
    <p class="hint">The car plays the startup file its coding picks (${esc(E.info.model || 'this model')}: ${esc(E.info.default_target || '?')}). The original is backed up on the car and on the card; Uninstall puts it back.</p>
    <p>${ch ? ctx.hwBadge(ch.hw) : ctx.hwBadge('BUILT_UNTESTED')} <span class="hint">Not seen on a car yet. Keep videos short: the MMI loads the whole animation into memory at boot.</span></p>
    <div class="su-actions">
      <button id="su-save" ${E.dirty ? '' : 'disabled'}>${E.dirty ? 'Save now' : 'Saved'}</button>
      <button class="primary" id="su-export" ${E.busy ? 'disabled' : ''}>${E.busy || 'Export startup only'}</button>
    </div>
    <p class="hint">"Export startup only" makes an add-on SD card with just this animation: it installs on top of what OEMUnlocker already put on the car and keeps all of it. The full Export tab includes the animation too (checked there).</p>
    <div id="su-exres">${E.lastExport ? exportResult(E.lastExport) : ''}</div>
    ${ch && ch.excluded ? `<div class="warnbox">Not in the update right now: ${esc(ch.excluded)}</div>` : ''}
    ${ch && !ch.checked ? '<div class="warnbox">Unchecked in the Export tab: the full update leaves it out (Export startup only still uses it).</div>' : ''}`;
  if (E.targets[0]) side.querySelector('#su-target').value = E.targets[0];
  side.querySelector('#su-target').onchange = (e) => { snap(); E.targets = all ? slots.map((s) => s.anim) : [e.target.value]; touch(); };
  side.querySelector('#su-all').onchange = (e) => {
    snap(); E.targets = e.target.checked ? slots.map((s) => s.anim) : [E.info.default_target || side.querySelector('#su-target').value]; touch();
  };
  side.querySelectorAll('[data-li]').forEach((d) => { d.onclick = (ev) => { if (ev.target.dataset.eye !== undefined) return; E.sel = +d.dataset.li; E.key = null; refresh(); }; });
  side.querySelectorAll('[data-eye]').forEach((b) => { b.onclick = () => { snap(); const X = E.pr.layers[+b.dataset.eye]; X.hidden = !X.hidden; touch(); }; });
  side.querySelector('#su-save').onclick = save;
  side.querySelector('#su-export').onclick = exportOnly;
  side.querySelectorAll('[data-open]').forEach((b) => { b.onclick = () => ctx.api('/api/open-folder', { folder: b.dataset.open }); });
  if (L) propEvents(side, L);
  if (focus && side.querySelector('#' + focus)) side.querySelector('#' + focus).focus();
}

function props(L) {
  const esc = ctx.esc, s = stateNow(L), m = E.meta[L.id] || {};
  const k = (p) => keyAt(L, p, E.t) >= 0;
  const posKey = ((L.keys || {}).pos || [])[keyAt(L, 'pos', E.t)];
  const easeName = posKey ? (Object.keys(EASES).find((n) => (EASES[n] ? EASES[n].join() : null) === (posKey[3] >= 0 ? E.pr.eases[posKey[3]].join() : null)) || 'custom') : null;
  const src = L.src.stock !== undefined ? `original picture ${L.src.stock}` : L.src.frames ? `video: ${L.src.frames.length} frames, ${L.src.w}x${L.src.h}` : `${m.type || 'photo'} ${L.src.w}x${L.src.h}`;
  const num = (id, v, step, title, keyed) => `<label class="${keyed ? 'k' : ''}" title="${title}${keyed ? ' (keyframe here)' : ''}">${id}<input id="su-p-${id}" type="number" step="${step}" value="${v}"></label>`;
  return `<h3>Selected layer</h3>
    <div class="form-grid"><span>Name</span><input id="su-name" value="${esc(L.name || '')}"><span>Source</span><span class="hint">${esc(src)}</span></div>
    <p class="hint">At ${fmtS(E.t)} (a <span style="color:#fff">white</span> field has a keyframe at this time; changing a value adds one):</p>
    <div class="su-props">${num('x', s.x.toFixed(1), 1, 'centre x (px)', k('pos'))}${num('y', s.y.toFixed(1), 1, 'centre y (px)', k('pos'))}
      ${num('w', s.w.toFixed(1), 1, 'width (px)', k('size'))}${num('h', s.h.toFixed(1), 1, 'height (px)', k('size'))}
      ${num('rot', (s.rot * 180 / Math.PI).toFixed(1), 1, 'rotation (degrees)', k('rot'))}${num('op', s.op.toFixed(0), 1, 'opacity (%)', k('op'))}</div>
    ${easeName ? `<div class="form-grid"><span>Ease into this key</span><select id="su-kease">${Object.keys(EASES).map((n) => `<option ${n === easeName ? 'selected' : ''}>${n}</option>`).join('')}${easeName === 'custom' ? '<option selected>custom</option>' : ''}</select></div>` : ''}
    <div class="su-btns">
      <button data-q="fadein" title="Opacity 0 just before the playhead, 100% 0.5 s later">Fade in here</button>
      <button data-q="fadeout" title="Opacity 100% here, 0 0.5 s later">Fade out here</button>
      <button data-q="center">Centre</button><button data-q="fit">Fit screen</button><button data-q="native">Picture size</button>
      <button data-q="keyall" title="Keyframe every property at the playhead">Key all here</button>
      <button data-q="delkeys" title="Remove this layer's keyframes at the playhead">Delete keys here</button>
    </div>
    ${L.src.frames ? `<div class="form-grid"><span>Starts at</span><span><input id="su-vstart" type="number" step="0.05" style="width:70px" value="${(L.src.start / 1000).toFixed(2)}"> s</span>
      <span>Frame rate</span><span><input id="su-vfps" type="number" step="1" min="1" max="50" style="width:70px" value="${(1000 / L.src.frame_ms).toFixed(1)}"> fps</span>
      <span></span><span><label><input type="checkbox" id="su-vloop" ${L.src.loop ? 'checked' : ''}> loop</label> <label><input type="checkbox" id="su-vhold" ${L.src.hold !== false ? 'checked' : ''}> keep the last frame</label></span></div>` : ''}
    ${m.type === 'text' ? '<p><button data-q="text">Edit text…</button></p>' : ''}
    ${m.type === 'svg' ? '<p><button data-q="svg" title="Draw the vector again at the size it has now (sharp edges)">Re-draw vector at this size</button></p>' : ''}
    <div class="su-btns"><button data-q="up">Up</button><button data-q="down">Down</button><button data-q="dup">Duplicate</button><button data-q="del" class="danger">Delete layer</button></div>`;
}

function propEvents(side, L) {
  const s = () => stateNow(L);
  const set = (prop, vals) => { snap(); setKey(L, prop, E.t, vals); touch(); };
  const v = (id) => +side.querySelector('#su-p-' + id).value;
  side.querySelector('#su-name').onchange = (e) => { snap(); L.name = e.target.value.slice(0, 40); touch(); };
  for (const id of ['x', 'y']) side.querySelector('#su-p-' + id).onchange = () => set('pos', [v('x'), v('y')]);
  for (const id of ['w', 'h']) side.querySelector('#su-p-' + id).onchange = () => set('size', [Math.max(1, v('w')), Math.max(1, v('h'))]);
  side.querySelector('#su-p-rot').onchange = () => set('rot', [v('rot') * Math.PI / 180]);
  side.querySelector('#su-p-op').onchange = () => set('op', [clamp(v('op'), 0, 100)]);
  const ke = side.querySelector('#su-kease');
  if (ke) ke.onchange = () => {
    if (!EASES.hasOwnProperty(ke.value)) return;
    snap();
    const e = EASES[ke.value] ? easeIndex(E.pr.eases, EASES[ke.value]) : -1;
    for (const p of ['pos', 'size']) { const i = keyAt(L, p, E.t); if (i >= 0) L.keys[p][i][3] = e; }
    touch();
  };
  const vs = side.querySelector('#su-vstart');
  if (vs) {
    vs.onchange = () => { snap(); L.src.start = clamp(r(+vs.value * 1000), 0, E.pr.duration); touch(); };
    side.querySelector('#su-vfps').onchange = (e) => { snap(); L.src.frame_ms = clamp(r(1000 / clamp(+e.target.value, 1, 50)), 20, 10000); touch(); };
    side.querySelector('#su-vloop').onchange = (e) => { snap(); L.src.loop = e.target.checked; touch(); };
    side.querySelector('#su-vhold').onchange = (e) => { snap(); L.src.hold = e.target.checked; touch(); };
  }
  side.querySelectorAll('[data-q]').forEach((b) => { b.onclick = () => quick(L, b.dataset.q, s()); });
}

async function quick(L, q, s) {
  const i = E.pr.layers.indexOf(L);
  if (q === 'text') return editText(L);
  if (q === 'svg') return redrawSvg(L, s);
  snap();
  if (q === 'fadein') { setKey(L, 'op', Math.max(0, E.t - 1), [0]); setKey(L, 'op', Math.min(E.pr.duration, E.t + 500), [100]); E.t = Math.min(E.pr.duration, E.t + 500); }
  else if (q === 'fadeout') { setKey(L, 'op', E.t, [s.op || 100]); setKey(L, 'op', Math.min(E.pr.duration, E.t + 500), [0]); }
  else if (q === 'center') setKey(L, 'pos', E.t, [400, 240]);
  else if (q === 'fit') { const k = Math.min(800 / s.w, 480 / s.h); setKey(L, 'size', E.t, [s.w * k, s.h * k]); setKey(L, 'pos', E.t, [400, 240]); }
  else if (q === 'native') { const b = bitmapOf(L, 0); if (b) setKey(L, 'size', E.t, [b.width, b.height]); }
  else if (q === 'keyall') { setKey(L, 'pos', E.t, [s.x, s.y]); setKey(L, 'size', E.t, [s.w, s.h]); setKey(L, 'rot', E.t, [s.rot]); setKey(L, 'op', E.t, [s.op]); }
  else if (q === 'delkeys') { for (const p of M.PROPS) { const ks = L.keys[p] || []; const j = keyAt(L, p, E.t); if (j >= 0 && ks.length > 1) ks.splice(j, 1); } }
  else if (q === 'up' && i < E.pr.layers.length - 1) { E.pr.layers.splice(i, 1); E.pr.layers.splice(i + 1, 0, L); E.sel = i + 1; }
  else if (q === 'down' && i > 0) { E.pr.layers.splice(i, 1); E.pr.layers.splice(i - 1, 0, L); E.sel = i - 1; }
  else if (q === 'dup') {
    const c = JSON.parse(JSON.stringify(L)); c.id = newId(); c.name = (L.name || 'layer') + ' copy';
    if (E.meta[L.id]) E.meta[c.id] = JSON.parse(JSON.stringify(E.meta[L.id]));
    for (const k of c.keys.pos || []) { k[1] += 1500; k[2] += 1500; }
    E.pr.layers.splice(i + 1, 0, c); E.sel = i + 1;
  } else if (q === 'del') {
    if (!host.querySelector('[data-q=del]').classList.contains('armed')) { E.hist.pop(); const b = host.querySelector('[data-q=del]'); b.classList.add('armed'); b.textContent = 'Click again to delete'; setTimeout(() => drawSide(), 3000); return; }
    E.pr.layers.splice(i, 1); delete E.meta[L.id]; E.sel = -1; E.key = null;
  }
  touch();
}

let idN = 0;
const newId = () => 'u' + Date.now().toString(36) + (idN++).toString(36);

// ------------------------------------------------------------------ add media
const LIMITS = () => E.info.limits;
function pickFile(accept) {
  return new Promise((ok) => {
    const inp = document.createElement('input'); inp.type = 'file'; inp.accept = accept;
    inp.onchange = () => ok(inp.files[0] || null); inp.click();
  });
}
const loadImg = (url) => new Promise((ok, no) => { const im = new Image(); im.onload = () => ok(im); im.onerror = () => no(new Error('cannot read the picture')); im.src = url; });
function fitBox(w, h, mw, mh) { const k = Math.min(1, mw / w, mh / h); return [Math.max(1, r(w * k)), Math.max(1, r(h * k))]; }
async function canvasToAsset(cv) {
  const url = cv.toDataURL('image/png');
  const name = await ctx.uploadAsset(url);
  bmp.set('asset:' + name, await createImageBitmap(cv));
  return name;
}
function newLayer(name, src, w, h, meta) {
  snap();
  const t0 = r(E.t);
  const L = { id: newId(), name, hidden: false, src,
    keys: { pos: [[0, 40000, 24000, -1]], size: [[0, r(w * 100), r(h * 100), -1]], rot: [[0, 0]],
      op: t0 > 0 ? [[0, 0], [Math.max(0, t0 - 1), 0], [Math.min(E.pr.duration, t0 + 400), 10000]] : [[0, 10000]] } };
  if (meta) E.meta[L.id] = meta;
  E.pr.layers.push(L); E.sel = E.pr.layers.length - 1; E.key = null;
  touch();
  ctx.toast(t0 > 0 ? `Added: fades in at ${fmtS(t0)}` : 'Added');
  return L;
}

async function addMedia(kind) {
  if (!E.pr) return;
  try {
    if (kind === 'photo') {
      const f = await pickFile('image/*'); if (!f) return;
      status('Adding the photo…');
      const url = URL.createObjectURL(f), im = await loadImg(url); URL.revokeObjectURL(url);
      const [w, h] = fitBox(im.naturalWidth, im.naturalHeight, 800, 480);
      const cv = Object.assign(document.createElement('canvas'), { width: w, height: h });
      cv.getContext('2d').drawImage(im, 0, 0, w, h);
      const name = await canvasToAsset(cv);
      newLayer(f.name.replace(/\.[^.]+$/, '').slice(0, 30), { png: 'assets/' + name, w, h }, w, h, { type: 'photo' });
      status('');
    } else if (kind === 'svg') {
      const f = await pickFile('.svg,image/svg+xml'); if (!f) return;
      const svg = await f.text();
      if (svg.length > 400000) throw new Error('SVG file too large (max 400 KB)');
      const nat = await svgNatural(svg);
      const [w, h] = fitBox(nat[0], nat[1], 560, 336);
      const [w2, h2] = nat[0] < 200 ? fitBox(nat[0] * 4, nat[1] * 4, 560, 336) : [w, h];
      const name = await canvasToAsset(await svgCanvas(svg, w2, h2));
      newLayer(f.name.replace(/\.[^.]+$/, '').slice(0, 30), { png: 'assets/' + name, w: w2, h: h2 }, w2, h2, { type: 'svg', svg });
    } else if (kind === 'text') {
      editText(null);
    } else if (kind === 'video') {
      const f = await pickFile('video/*'); if (!f) return;
      videoImport(f);
    }
  } catch (e) { status(e.message, true); }
}

async function svgNatural(svg) {
  const doc = new DOMParser().parseFromString(svg, 'image/svg+xml'), root = doc.documentElement;
  if (root.nodeName !== 'svg') throw new Error('not an SVG file');
  let w = parseFloat(root.getAttribute('width')), h = parseFloat(root.getAttribute('height'));
  const vb = (root.getAttribute('viewBox') || '').split(/[\s,]+/).map(Number);
  if (!(w > 0 && h > 0) && vb.length === 4) { w = vb[2]; h = vb[3]; }
  return w > 0 && h > 0 ? [w, h] : [300, 150];
}
async function svgCanvas(svg, w, h) {
  const doc = new DOMParser().parseFromString(svg, 'image/svg+xml'), root = doc.documentElement;
  if (!root.getAttribute('viewBox')) {
    const [nw, nh] = await svgNatural(svg); root.setAttribute('viewBox', `0 0 ${nw} ${nh}`);
  }
  root.setAttribute('width', w); root.setAttribute('height', h); root.setAttribute('preserveAspectRatio', 'none');
  const blob = new Blob([new XMLSerializer().serializeToString(root)], { type: 'image/svg+xml' });
  const url = URL.createObjectURL(blob);
  try {
    const im = await loadImg(url);
    const cv = Object.assign(document.createElement('canvas'), { width: w, height: h });
    cv.getContext('2d').drawImage(im, 0, 0, w, h);
    return cv;
  } finally { URL.revokeObjectURL(url); }
}
async function redrawSvg(L, s) {
  const m = E.meta[L.id]; if (!m || !m.svg) return;
  const [w, h] = fitBox(r(s.w), r(s.h), LIMITS().image_side, LIMITS().image_side);
  status('Drawing the vector…');
  const name = await canvasToAsset(await svgCanvas(m.svg, w, h));
  snap(); L.src = { png: 'assets/' + name, w, h }; touch(); status('Vector drawn at ' + w + 'x' + h);
}

// text layer: drawn on this PC with the car's own MMI fonts (or a PC font)
const fontsLoaded = {};
async function useFont(file) {
  if (!file || fontsLoaded[file]) return fontsLoaded[file] || 'Segoe UI';
  const fam = 'oemu_' + file.replace(/[^A-Za-z0-9]/g, '_');
  const ff = new FontFace(fam, `url(/api/startup/font?vin=${encodeURIComponent(ctx.S.profile.vin)}&name=${encodeURIComponent(file)})`);
  await ff.load(); document.fonts.add(ff);
  return (fontsLoaded[file] = fam);
}
function editText(L) {
  const m = (L && E.meta[L.id]) || { type: 'text', text: 'Welcome', font: (E.info.fonts.find((f) => /SemiExt_/.test(f)) || E.info.fonts[0] || ''), size: 34, color: '#ffffff', spacing: 0 };
  const box = $('#su-import');
  box.hidden = false;
  box.innerHTML = `<h3>${L ? 'Edit text' : 'Add text'}</h3>
    <div class="form-grid"><span>Text</span><input id="tx-text" value="${ctx.esc(m.text)}">
      <span>Font</span><select id="tx-font">${E.info.fonts.map((f) => `<option ${f === m.font ? 'selected' : ''}>${ctx.esc(f)}</option>`).join('')}<option value="" ${!m.font ? 'selected' : ''}>PC font (Segoe UI)</option></select>
      <span>Size</span><span><input id="tx-size" type="number" min="8" max="200" value="${m.size}" style="width:70px"> px</span>
      <span>Colour</span><input id="tx-col" type="color" value="${m.color}">
      <span>Letter spacing</span><span><input id="tx-sp" type="number" min="-5" max="40" value="${m.spacing || 0}" style="width:70px"> px</span></div>
    <canvas id="tx-prev" width="560" height="80" style="background:#000;margin-top:8px;max-width:100%"></canvas>
    <p><button class="primary" id="tx-ok">${L ? 'Apply' : 'Add text'}</button> <button id="tx-cancel">Cancel</button></p>`;
  const read = () => ({ type: 'text', text: $('#tx-text').value || ' ', font: $('#tx-font').value, size: clamp(+$('#tx-size').value || 34, 8, 200), color: $('#tx-col').value, spacing: clamp(+$('#tx-sp').value || 0, -5, 40) });
  const prev = async () => { const cv = await textCanvas(read()); const p = $('#tx-prev'); if (!p) return; const c = p.getContext('2d'); c.fillStyle = '#000'; c.fillRect(0, 0, 560, 80); const k = Math.min(1, 540 / cv.width, 70 / cv.height); c.drawImage(cv, 10, 5, cv.width * k, cv.height * k); };
  box.querySelectorAll('input,select').forEach((x) => { x.oninput = prev; });
  prev();
  $('#tx-cancel').onclick = () => { box.hidden = true; };
  $('#tx-ok').onclick = async () => {
    const mm = read(), cv = await textCanvas(mm), name = await canvasToAsset(cv);
    box.hidden = true;
    if (L) {
      snap(); const s = stateNow(L), k = s.h / L.src.h;
      L.src = { png: 'assets/' + name, w: cv.width, h: cv.height }; E.meta[L.id] = mm;
      setKey(L, 'size', E.t, [cv.width * k, cv.height * k]); L.name = mm.text.slice(0, 30); touch();
    } else newLayer(mm.text.slice(0, 30), { png: 'assets/' + name, w: cv.width, h: cv.height }, cv.width, cv.height, mm);
  };
}
async function textCanvas(m) {
  const fam = m.font ? await useFont(m.font).catch(() => 'Segoe UI') : 'Segoe UI';
  const font = `${m.size}px "${fam}"`;
  const c0 = document.createElement('canvas').getContext('2d'); c0.font = font;
  if ('letterSpacing' in c0) c0.letterSpacing = `${m.spacing || 0}px`;
  const mt = c0.measureText(m.text);
  const asc = Math.ceil(mt.actualBoundingBoxAscent || m.size * 0.8), desc = Math.ceil(mt.actualBoundingBoxDescent || m.size * 0.25), pad = 4;
  const w = Math.min(LIMITS().image_side, Math.ceil(mt.width) + pad * 2), h = asc + desc + pad * 2;
  const cv = Object.assign(document.createElement('canvas'), { width: w + (w % 2), height: h + (h % 2) });
  const c = cv.getContext('2d'); c.font = font; if ('letterSpacing' in c) c.letterSpacing = `${m.spacing || 0}px`;
  c.fillStyle = m.color; c.textBaseline = 'alphabetic'; c.fillText(m.text, pad, pad + asc);
  return cv;
}

// video: cut into frames on this PC (the MMI's format has no video: each frame is a picture shown in turn)
function videoImport(file) {
  const box = $('#su-import'), url = URL.createObjectURL(file);
  box.hidden = false;
  box.innerHTML = `<h3>Add video: ${ctx.esc(file.name)}</h3>
    <video id="vi-v" src="${url}" muted playsinline style="max-width:320px;max-height:192px;background:#000"></video>
    <div class="form-grid"><span>From</span><span><input id="vi-from" type="number" step="0.1" min="0" value="0" style="width:70px"> s</span>
      <span>Length</span><span><input id="vi-len" type="number" step="0.1" min="0.1" value="2" style="width:70px"> s</span>
      <span>Frame rate</span><span><input id="vi-fps" type="number" step="1" min="1" max="30" value="12" style="width:70px"> fps</span>
      <span>Picture width</span><span><input id="vi-w" type="number" step="10" min="40" max="800" value="400" style="width:70px"> px (shown at any size; smaller = less memory)</span></div>
    <div id="vi-est" class="hint"></div>
    <p><button class="primary" id="vi-go">Add video</button> <button id="vi-cancel">Cancel</button></p>`;
  const v = $('#vi-v');
  const est = () => {
    const n = Math.max(1, Math.round(+$('#vi-len').value * +$('#vi-fps').value)), w = +$('#vi-w').value;
    const h = v.videoWidth ? Math.round(w * v.videoHeight / v.videoWidth) : Math.round(w * 0.6);
    const mb = n * w * h * 4 / 1048576, used = pixelBytes() / 1048576, lim = LIMITS().pixel_bytes / 1048576;
    $('#vi-est').innerHTML = `${n} frames of ${w}x${h} = ${mb.toFixed(1)} MB of pixels (animation now ${used.toFixed(1)} MB; card limit ${lim} MB, the stock animation uses 1.9 MB).` +
      (n > LIMITS().frames ? ` <b style="color:#ff8a73">Too many frames (max ${LIMITS().frames}).</b>` : '') + (mb + used > lim ? ' <b style="color:#ff8a73">Over the limit.</b>' : mb > 8 ? ' <b style="color:#f3c056">Large: untested on a car.</b>' : '');
    return { n, w, h, ok: n <= LIMITS().frames && mb + used <= lim };
  };
  v.onloadedmetadata = () => { $('#vi-len').value = Math.min(2, v.duration || 2).toFixed(1); est(); };
  v.onerror = () => { $('#vi-est').innerHTML = '<b style="color:#ff8a73">This browser cannot decode that video (try an MP4 / H.264 or WebM file).</b>'; };
  box.querySelectorAll('input').forEach((x) => { x.oninput = est; });
  $('#vi-cancel').onclick = () => { box.hidden = true; URL.revokeObjectURL(url); };
  $('#vi-go').onclick = async () => {
    const e = est(); if (!e.ok || !v.videoWidth) return;
    const fps = +$('#vi-fps').value, from = +$('#vi-from').value;
    const cv = Object.assign(document.createElement('canvas'), { width: e.w, height: e.h }), c = cv.getContext('2d');
    const frames = [];
    $('#vi-go').disabled = true;
    try {
      for (let i = 0; i < e.n; i++) {
        const t = Math.min(v.duration - 0.001, from + i / fps);
        await new Promise((ok) => { v.onseeked = ok; v.currentTime = t; });
        c.clearRect(0, 0, e.w, e.h); c.drawImage(v, 0, 0, e.w, e.h);
        frames.push('assets/' + await canvasToAsset(cv));
        $('#vi-est').textContent = `Cutting frames: ${i + 1} / ${e.n}`;
      }
    } catch (err) { $('#vi-est').textContent = 'Failed: ' + err.message; $('#vi-go').disabled = false; return; }
    box.hidden = true; URL.revokeObjectURL(url);
    const [dw, dh] = fitBox(e.w, e.h, 800, 480);
    const L = newLayer(file.name.replace(/\.[^.]+$/, '').slice(0, 30),
      { frames, w: e.w, h: e.h, frame_ms: clamp(r(1000 / fps), 20, 10000), start: r(E.t), loop: false, hold: true }, dw, dh, { type: 'video' });
    L.keys.op = [[0, 10000]];
    touch();
  };
}

// ------------------------------------------------------------------ budget, card preview, export
function pixelBytes() {
  const seen = new Set(); let n = 0;
  for (const L of E.pr.layers) {
    if (L.hidden) continue;
    if (L.src.stock !== undefined) { const k = 'stock:' + L.src.stock; if (!seen.has(k) && stock && stock.images[L.src.stock]) { seen.add(k); n += stock.images[L.src.stock].w * stock.images[L.src.stock].h * 4; } }
    else if (L.src.png) { if (!seen.has(L.src.png)) { seen.add(L.src.png); n += L.src.w * L.src.h * 4; } }
    else if (L.src.frames) for (const f of L.src.frames) if (!seen.has(f)) { seen.add(f); n += L.src.w * L.src.h * 4; }
  }
  return n;
}
function budget() {
  const el = $('#su-budget'); if (!el) return;
  const mb = pixelBytes() / 1048576, lim = LIMITS().pixel_bytes / 1048576;
  const frames = E.pr.layers.reduce((a, L) => a + (L.src.frames && !L.hidden ? L.src.frames.length : 0), 0);
  el.innerHTML = `${E.pr.layers.length} layers · ${frames} video frames · pixels ${mb.toFixed(1)} / ${lim} MB` +
    (mb > lim ? ' <b style="color:#ff8a73">over the card limit</b>' : mb > 8 ? ' <b style="color:#f3c056">large (stock uses 1.9 MB)</b>' : '');
}

async function cardPreview() {
  if (E.card) { E.card = null; E.playing = false; playBtn(); refresh(); return; }
  await save();
  const b = $('#su-card'); b.disabled = true; b.textContent = 'Compiling…';
  try {
    const j = await ctx.api(`/api/startup/compile?vin=${encodeURIComponent(ctx.S.profile.vin)}`, { project: E.pr, targets: E.targets });
    const bytes = Uint8Array.from(atob(j.canim), (ch) => ch.charCodeAt(0));
    const m = M.run(await M.readCanim(bytes));
    E.cardBmp = await Promise.all(m.images.map((im) => rgbaBitmap(im.rgba, im.w, im.h)));
    E.card = { m, total: m.total, rep: j.report };
    E.t = 0; E.playing = true; playBtn();
    const rp = j.report;
    status(`Card preview: the exact file the card carries (${(rp.file_bytes / 1048576).toFixed(2)} MB file, ${(rp.pixel_bytes / 1048576).toFixed(1)} MB pixels, ${rp.images} pictures, ${rp.sprites} sprites, ${rp.animations} animations, ${rp.variables} variables). Click the screen to go back to editing.`);
  } catch (e) { status('The card builder refused it: ' + e.message, true); }
  b.disabled = false; b.textContent = 'Card preview';
  drawStage();
}

function exportResult(r0) {
  const esc = ctx.esc;
  if (r0.error) return `<div class="badbox">Export failed: ${esc(r0.error)}</div>`;
  const ok = r0.mode === 'card';
  return `<div class="${ok ? 'okbox' : 'badbox'}">${ok ? 'Add-on card built and checked.' : r0.mode === 'check-failed' ? 'Built, but check_card.py found problems: do NOT use it.' : 'The card builder refused it.'}<br>
    ${esc(r0.preview || '')}<br><code>${esc(r0.folder || '')}</code><br>${r0.folder ? `<button data-open="${esc(r0.folder)}">Show folder</button>` : ''}</div>
    ${ok ? '' : `<pre class="lic">${esc((r0.build_log || '') + '\n' + (r0.check_log || ''))}</pre>`}`;
}
async function exportOnly() {
  await save();
  E.busy = 'Building the card…'; drawSide();
  try { E.lastExport = await ctx.api(`/api/export?vin=${encodeURIComponent(ctx.S.profile.vin)}`, { only: 'startup' }); }
  catch (e) { E.lastExport = { error: e.message }; }
  E.busy = ''; drawSide();
}
