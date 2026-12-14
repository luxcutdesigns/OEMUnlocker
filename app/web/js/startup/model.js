// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Startup animation model for the editor. The SAME rules as installer/builder/payloads/_canim.py (the card builder):
//   .canim reader + player (parseCanim, run, stateAt), the oemu.startup/1 project (integers: 1/100 px, micro-radians,
//   1/100 % opacity, ease = index into project.eases x 10000 or -1 = linear) and its evaluation (layerState,
//   frameSlots, projectState), and projectFromStock (stock animation -> editable project, exact).
// installer/tests/test_startup.py checks the Python side against the player; tools/check_startup_model.mjs checks this
// file gives the same numbers as the Python side.

const OPN = { 161: 1, 162: 1, 201: 1, 202: 1, 204: 1, 205: 1, 17: 5, 21: 5 };
const KEYS = { op: ['op'], rot: ['rot'], pos: ['x', 'y'], size: ['w', 'h'] };
export const PROPS = ['pos', 'size', 'rot', 'op'];
export const SCREEN = { w: 800, h: 480 };
const f32 = (u) => { const b = new DataView(new ArrayBuffer(4)); b.setUint32(0, u >>> 0, true); return b.getFloat32(0, true); };

export async function inflate(bytes) {
  return new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer());
}

/** .canim bytes (zlib) or inflated ANIM1 bytes -> {w, h, count, program, blob} */
export async function readCanim(bytes) {
  const raw = (bytes[0] === 65 && bytes[1] === 78) ? bytes : await inflate(bytes);
  const magic = String.fromCharCode(...raw.slice(0, 5));
  if (magic !== 'ANIM1') throw new Error('not an ANIM1 animation');
  const d = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
  const w = d.getUint32(8, true), h = d.getUint32(12, true), clen = d.getUint32(16, true), count = d.getUint32(20, true);
  const program = new Array(clen / 4);
  for (let i = 0; i < clen / 4; i++) program[i] = d.getUint32(24 + i * 4, true);
  // after the program: u32 image count, u32 pixel bytes, then the pixels; image offsets count from the pixels
  // (same as _canim.read; until 2026-12-08 the footer was taken as pixels = pictures 2 px wrapped)
  const nImg = d.getUint32(24 + clen, true), nPx = d.getUint32(28 + clen, true);
  if (nPx !== raw.byteLength - 32 - clen) throw new Error('pixel size footer does not match the pixel data');
  return { w, h, count, program, images: nImg, blob: raw.subarray(32 + clen) };
}

/** Execute the program -> {w, h, images [{w,h,op,rgba}], sprites, scene, anims, total} */
export function run(a) {
  const P = a.program, st = [], iv = {}, fv = {};
  const images = [], sprites = [], scene = [], anims = [];
  let t = 0, i = 0;
  const pop = () => st.pop();
  while (i < P.length) {
    const op = P[i], n = OPN[op] || 0, arg = P.slice(i + 1, i + 1 + n); i += 1 + n;
    switch (op) {
      case 161: st.push(arg[0] | 0); break;
      case 162: st.push(f32(arg[0])); break;
      case 201: st.push(iv[arg[0]]); break;
      case 202: st.push(fv[arg[0]]); break;
      case 204: iv[arg[0]] = pop(); break;
      case 205: fv[arg[0]] = pop(); break;
      case 17: case 21: {
        const [, w, h, , off] = arg;
        images.push({ w, h, op, rgba: a.blob.subarray(off, off + w * h * 4) }); st.push({ img: images.length - 1 }); break;
      }
      case 169: case 170: { const b = pop(); st.push(pop() + b); break; }
      case 172: { const b = pop(); st.push(pop() - b); break; }
      case 176: { const b = pop(); st.push(pop() * b); break; }
      case 178: { const b = pop(); st.push(Math.trunc(pop() / b)); break; }
      case 179: { const b = pop(); st.push(pop() / b); break; }
      case 230: st.push(+pop()); break;
      case 165: if (st.length) st.pop(); break;
      case 224: st.push(images[pop().img].w); break;
      case 225: st.push(images[pop().img].h); break;
      case 16: { const img = pop().img, x = pop(), y = pop(), w = pop(), h = pop();
        sprites.push({ img, x, y, w, h, rot: 0, op: 100 }); st.push({ spr: sprites.length - 1 }); break; }
      case 3: { const o = pop().spr; sprites[o].x = pop(); sprites[o].y = pop(); st.push(0); break; }
      case 4: { const o = pop().spr; sprites[o].w = pop(); sprites[o].h = pop(); st.push(0); break; }
      case 5: { const o = pop().spr; sprites[o].rot = pop(); st.push(0); break; }
      case 6: { const o = pop().spr; sprites[o].op = pop(); st.push(0); break; }
      case 1: scene.push(pop().spr); st.push(0); break;
      case 20: { const x1 = pop(), y1 = pop(), x2 = pop(), y2 = pop(); st.push({ ease: [x1, y1, x2, y2] }); break; }
      case 15: t += pop(); st.push(0); break;
      case 14: t = Math.max(t, anims[pop().anim].end); st.push(0); break;
      case 10: case 8: { const o = pop().spr, v = pop(), ms = pop();
        anims.push({ spr: o, prop: op === 10 ? 'op' : 'rot', to: [v], start: t, end: t + ms, ease: null }); st.push({ anim: anims.length - 1 }); break; }
      case 23: case 25: { const o = pop().spr, x = pop(), y = pop(), ms = pop(), e = pop().ease;
        anims.push({ spr: o, prop: op === 23 ? 'pos' : 'size', to: [x, y], start: t, end: t + ms, ease: e }); st.push({ anim: anims.length - 1 }); break; }
      case 227: case 228: case 233: break;
      default: throw new Error(`unknown opcode ${op} at word ${i}`);
    }
  }
  const total = Math.max(t, 0, ...anims.map((x) => x.end));
  return { w: a.w, h: a.h, images, sprites, scene, anims, total };
}

export function bezier([x1, y1, x2, y2]) {
  return (t) => {
    if (t <= 0) return 0; if (t >= 1) return 1;
    let lo = 0, hi = 1, s;
    for (let k = 0; k < 40; k++) { s = (lo + hi) / 2; const x = 3 * (1 - s) ** 2 * s * x1 + 3 * (1 - s) * s * s * x2 + s ** 3; if (x < t) lo = s; else hi = s; }
    s = (lo + hi) / 2; return 3 * (1 - s) ** 2 * s * y1 + 3 * (1 - s) * s * s * y2 + s ** 3;
  };
}

/** Player state of every sprite at T (ms). */
export function stateAt(m, T) {
  const by = {};
  for (const a of m.anims) (by[a.spr] = by[a.spr] || []).push(a);
  return m.sprites.map((s, k) => {
    const cur = { x: s.x, y: s.y, w: s.w, h: s.h, rot: s.rot, op: s.op };
    for (const a of (by[k] || []).slice().sort((p, q) => p.start - q.start)) {
      if (T < a.start) continue;
      const fr = KEYS[a.prop].map((q) => cur[q]);
      const u = a.end <= a.start ? 1 : Math.min(1, (T - a.start) / (a.end - a.start));
      const e = a.ease ? bezier(a.ease)(u) : u;
      KEYS[a.prop].forEach((q, j) => { cur[q] = fr[j] + (a.to[j] - fr[j]) * e; });
    }
    return cur;
  });
}

// ------------------------------------------------------------------ project
export function easeOf(pr, k) { return k == null || k < 0 ? null : pr.eases[k].map((v) => v / 10000); }

export function trackVals(prop, key) {
  if (prop === 'pos' || prop === 'size') return [key[1] / 100, key[2] / 100];
  if (prop === 'rot') return [key[1] / 1e6];
  return [key[1] / 100];
}

export function evalTrack(pr, prop, keys, T) {
  if (!keys || !keys.length) return null;
  if (T <= keys[0][0]) return trackVals(prop, keys[0]);
  for (let i = 0; i + 1 < keys.length; i++) {
    const a = keys[i], b = keys[i + 1];
    if (a[0] <= T && T < b[0]) {
      const u = (T - a[0]) / (b[0] - a[0]);
      const e = (prop === 'pos' || prop === 'size') ? easeOf(pr, b[3]) : null;
      const f = e ? bezier(e)(u) : u;
      const va = trackVals(prop, a), vb = trackVals(prop, b);
      return va.map((x, j) => x + (vb[j] - x) * f);
    }
  }
  return trackVals(prop, keys[keys.length - 1]);
}

const DEFAULT = { pos: [400, 240], size: [100, 100], rot: [0], op: [100] };
export function layerState(pr, L, T) {
  const s = {};
  for (const prop of PROPS) {
    const v = evalTrack(pr, prop, (L.keys || {})[prop], T) || DEFAULT[prop];
    KEYS[prop].forEach((q, j) => { s[q] = v[j]; });
  }
  return s;
}

/** [[start, end, frame index]] of a frames layer within the project duration. */
export function frameSlots(pr, L) {
  const src = L.src, n = src.frames.length, fd = src.frame_ms | 0, st = src.start | 0, dur = pr.duration | 0;
  const out = [];
  for (let j = 0; n && fd > 0; j++) {
    const a = st + j * fd;
    if (a >= dur) break;
    if (j >= n && !src.loop) break;
    let b = a + fd;
    if (!src.loop && j === n - 1 && src.hold !== false) b = dur;
    out.push([a, Math.min(b, dur), j % n]);
  }
  return out;
}

/** What shows at T: [{li, frame, s}] in draw order (frames layers: transform taken at the slot start). */
export function projectState(pr, T) {
  const out = [];
  pr.layers.forEach((L, li) => {
    if (L.hidden) return;
    if (L.src.frames) {
      for (const [a, b, k] of frameSlots(pr, L)) {
        if ((a <= T && T < b) || (T >= b && b === pr.duration && a <= T)) { out.push({ li, frame: k, s: layerState(pr, L, a) }); break; }
      }
    } else out.push({ li, frame: null, s: layerState(pr, L, T) });
  });
  return out;
}

const KNOWN = { '429x28': 'MMI text', '512x128': 'Audi rings', '124x124': 'ring glint', '314x192': 'ring shadow', '540x416': 'spotlight',
  '383x18': 'floor shadow', '538x142': 'floor glow', '249x37': 'model badge', '213x41': 'model badge', '128x50': 'model badge' };

/** Stock animation (run()) -> editable project that shows exactly the same (same as _canim.project_from_stock). */
export function projectFromStock(name, sc) {
  const eases = [];
  const easeId = (e) => {
    if (!e) return -1;
    const q = e.map((v) => Math.round(v * 10000));
    let k = eases.findIndex((x) => x.join() === q.join());
    if (k < 0) { eases.push(q); k = eases.length - 1; }
    return k;
  };
  const row = (prop, t, v, e = -1) => {
    t = Math.round(t);
    if (prop === 'pos' || prop === 'size') return [t, Math.round(v[0] * 100), Math.round(v[1] * 100), e];
    if (prop === 'rot') return [t, Math.round(v[0] * 1e6)];
    return [t, Math.round(v[0] * 100)];
  };
  const layers = sc.scene.map((k) => {
    const s = sc.sprites[k], keys = {};
    for (const prop of PROPS) {
      let cur = KEYS[prop].map((q) => s[q]);
      const ks = [row(prop, 0, cur)];
      for (const a of sc.anims.filter((a) => a.spr === k && a.prop === prop).sort((p, q) => p.start - q.start)) {
        if (a.start > ks[ks.length - 1][0]) ks.push(row(prop, a.start, cur));
        ks.push(row(prop, a.end, a.to, easeId(a.ease)));
        cur = [...a.to];
      }
      keys[prop] = ks;
    }
    const im = sc.images[s.img];
    return { id: 's' + k, name: KNOWN[`${im.w}x${im.h}`] || `layer ${k}`, hidden: false, src: { stock: s.img }, keys };
  });
  return { schema: 'oemu.startup/1', base: name, duration: Math.ceil(sc.total), eases, layers };
}
