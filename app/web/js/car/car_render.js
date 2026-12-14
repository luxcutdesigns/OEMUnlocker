// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// The MMI 3D car (Kanzi "CharismaView" scene of the STOCK content.kzb), drawn with plain WebGL - no 3D library, nothing
// from the internet. Data (2026-12-11) = the CAR'S OWN vehicle variant exported by the app from the car's virtual unit
// content.kzb (app/tools/export_car_scene.py via lib/carmodels.py, served at /car/<VIN>/: scene.json, geometry.bin,
// carmenu.json, tex/). No old-sandbox data any more (it was missing in the public release: GitHub issue #1).
// The head unit's own GLSL shaders (materialTypes in scene.json) are used as they are, with the same uniform mapping
// the sandbox used (sandbox/web/app.js getMaterial / frame).
//
// Preview rule: material values come from the stock file + the byte sets of the CHECKED carlook changes only
// (setOverrides). Nothing else is changed here.
//
// Render on demand only (requestRender); no frame loop.

const W = 800, H = 480;
const MARK = '7.wolslaeR';

const u32le = (hex) => { const b = hexBytes(hex); return (b[0] | (b[1] << 8) | (b[2] << 16) | (b[3] << 24)) >>> 0; };
export function hexBytes(h) { const o = new Uint8Array(h.length >> 1); for (let i = 0; i < o.length; i++) o[i] = parseInt(h.substr(i * 2, 2), 16); return o; }
export const hexF32 = (h) => Array.from(new Float32Array(hexBytes(h).buffer));
export function f32Hex(arr) { const b = new Uint8Array(new Float32Array(arr).buffer); let s = ''; for (const x of b) s += (x < 16 ? '0' : '') + x.toString(16); return s; }

// ------------------------------------------------------------------ small mat4 helpers (column-major, like Kanzi / GL)
const I4 = () => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
function mul(a, b) {
  const o = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  }
  return o;
}
function inv(m) {
  const [a00, a01, a02, a03, a10, a11, a12, a13, a20, a21, a22, a23, a30, a31, a32, a33] = m;
  const b00 = a00 * a11 - a01 * a10, b01 = a00 * a12 - a02 * a10, b02 = a00 * a13 - a03 * a10, b03 = a01 * a12 - a02 * a11;
  const b04 = a01 * a13 - a03 * a11, b05 = a02 * a13 - a03 * a12, b06 = a20 * a31 - a21 * a30, b07 = a20 * a32 - a22 * a30;
  const b08 = a20 * a33 - a23 * a30, b09 = a21 * a32 - a22 * a31, b10 = a21 * a33 - a23 * a31, b11 = a22 * a33 - a23 * a32;
  let d = b00 * b11 - b01 * b10 + b02 * b09 + b03 * b08 - b04 * b07 + b05 * b06;
  if (!d) return I4();
  d = 1 / d;
  return [(a11 * b11 - a12 * b10 + a13 * b09) * d, (a02 * b10 - a01 * b11 - a03 * b09) * d, (a31 * b05 - a32 * b04 + a33 * b03) * d, (a22 * b04 - a21 * b05 - a23 * b03) * d,
    (a12 * b08 - a10 * b11 - a13 * b07) * d, (a00 * b11 - a02 * b08 + a03 * b07) * d, (a32 * b02 - a30 * b05 - a33 * b01) * d, (a20 * b05 - a22 * b02 + a23 * b01) * d,
    (a10 * b10 - a11 * b08 + a13 * b06) * d, (a01 * b08 - a00 * b10 - a03 * b06) * d, (a30 * b04 - a31 * b02 + a33 * b00) * d, (a21 * b02 - a20 * b04 - a23 * b00) * d,
    (a11 * b07 - a10 * b09 - a12 * b06) * d, (a00 * b09 - a01 * b07 + a02 * b06) * d, (a31 * b01 - a30 * b03 - a32 * b00) * d, (a20 * b03 - a21 * b01 + a22 * b00) * d];
}
const det3 = (m) => m[0] * (m[5] * m[10] - m[6] * m[9]) - m[4] * (m[1] * m[10] - m[2] * m[9]) + m[8] * (m[1] * m[6] - m[2] * m[5]);
const translate = (x, y, z) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
function perspective(fovyDeg, aspect, near, far) {
  const f = 1 / Math.tan((fovyDeg * Math.PI) / 360), nf = 1 / (near - far);
  return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0];
}
function lookAt(eye, target, up) {
  let zx = eye[0] - target[0], zy = eye[1] - target[1], zz = eye[2] - target[2];
  let l = Math.hypot(zx, zy, zz) || 1; zx /= l; zy /= l; zz /= l;
  let xx = up[1] * zz - up[2] * zy, xy = up[2] * zx - up[0] * zz, xz = up[0] * zy - up[1] * zx;
  l = Math.hypot(xx, xy, xz) || 1; xx /= l; xy /= l; xz /= l;
  const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
  return [xx, xy, xz, 0, yx, yy, yz, 0, zx, zy, zz, 0, eye[0], eye[1], eye[2], 1];       // camera WORLD matrix
}

// ------------------------------------------------------------------ shader glue (same mapping as the sandbox)
const VS_HEAD = `precision highp float;
uniform mat4 modelMatrix; uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 cameraPosition;
mat4 kzNM(mat4 m){ return mat4(m[0].xyz,0.0, m[1].xyz,0.0, m[2].xyz,0.0, 0.0,0.0,0.0,1.0); }
#define kzWorldMatrix modelMatrix
#define kzCameraMatrix viewMatrix
#define kzProjectionMatrix projectionMatrix
#define kzProjectionCameraWorldMatrix (projectionMatrix * viewMatrix * modelMatrix)
#define kzNormalMatrix kzNM(modelMatrix)
#define kzCameraPosition cameraPosition
`;
const FS_HEAD = 'precision mediump float;\n';
const stripBuiltins = (src) => src.replace(/uniform\s+(?:(?:lowp|mediump|highp)\s+)?(?:mat4|vec3)\s+kz(?:WorldMatrix|CameraMatrix|ProjectionMatrix|ProjectionCameraWorldMatrix|NormalMatrix|CameraPosition)\s*;/g, '');

// ------------------------------------------------------------------ the renderer
export class CarRenderer {
  constructor() {
    this.canvas = document.createElement('canvas');
    this.canvas.width = W; this.canvas.height = H;
    this.canvas.dataset.oemu = MARK.split('').reverse().join('');
    const opt = { antialias: true, preserveDrawingBuffer: true, alpha: false };
    this.gl = this.canvas.getContext('webgl2', opt) || this.canvas.getContext('webgl', opt);
    this.loaded = null;          // promise
    this.ready = false;
    this.model = 0;              // 0 = A6/A7 meshes, 1 = S, 2 = RS (scene's own model sites)
    this.overrides = new Map();  // file offset -> float array (from checked carlook changes)
    this.view = 'driveselect';
    this.listeners = new Set();
    this._raf = 0;
    this.status = 'not loaded';
    this.base = null;            // '/car/<VIN>/' of the open car (setSource)
  }

  /** The car's export folder (URL ending in /). A new source drops the loaded car; it loads again on use. */
  setSource(base) {
    if (base === this.base) return false;
    const was = !!this.loaded;
    this.base = base; this.loaded = null; this.ready = false; this.status = 'not loaded';
    if (was) this.load().catch(() => {});
    return true;
  }

  load() {
    if (this.loaded) return this.loaded;
    this.loaded = (async () => {
      if (!this.gl) throw new Error('WebGL is not available in this browser');
      if (!this.base) throw new Error('no car open');
      const base = this.base;
      this.status = 'loading car data...';
      const why = (r, what) => new Error(r.status === 404
        ? `the 3D car could not be made from this firmware's content.kzb (${what} missing). Check that firmware/<MMI version>/unit/mnt/app/eso/content.kzb exists and that numpy + Pillow are installed (see the server window).`
        : `${what}: HTTP ${r.status}`);
      const [S, BIN, CM] = await Promise.all([
        fetch(base + 'scene.json').then((r) => { if (!r.ok) throw why(r, 'scene.json'); return r.json(); }),
        fetch(base + 'geometry.bin').then((r) => { if (!r.ok) throw why(r, 'geometry.bin'); return r.arrayBuffer(); }),
        fetch(base + 'carmenu.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
      ]);
      if (base !== this.base) return;                // the car changed while loading: the new load wins
      this.S = S; this.BIN = BIN; this.CM = CM;
      this._init();
      this.ready = true;
      this.status = 'ready';
      this.requestRender();
    })();
    this.loaded.catch((e) => { this.status = 'failed: ' + e.message; });
    return this.loaded;
  }

  _init() {
    const S = this.S, gl = this.gl;
    this.isGL2 = typeof WebGL2RenderingContext !== 'undefined' && gl instanceof WebGL2RenderingContext;
    this.progs = {}; this.geo = {}; this.tex = {};
    // material property by file offset (what a kzb byte set changes)
    this.matByOff = {};
    for (const [ref, m] of Object.entries(S.materials)) for (const [k, p] of Object.entries(m.props)) if (p && p.off != null) this.matByOff[p.off] = [ref, k];
    // model sites: nodes whose mesh link differs per model (A7, S7, RS7 / 7 wheel choices); preview only
    this.siteByNode = {};
    for (const c of S.carlook || []) if (c.node) this.siteByNode[c.node] = c.values.map(u32le);
    // passes
    const mirrorPass = S.passes.find((p) => /Reflection|Mirror/i.test(p.name) && p.target);
    this.mainPass = S.passes.find((p) => /^Car_?57\d/.test(p.name)) || S.passes[1];
    this.mirrorRefs = new Set(mirrorPass ? mirrorPass.pipelineRefs : []);
    this.mirrorClear = mirrorPass && mirrorPass.props.ColorBufferClearColor ? mirrorPass.props.ColorBufferClearColor.v : [0, 0, 0, 1];
    const pc = S.targets.passClear.find((p) => p.pass === this.mainPass.name) || S.targets.passClear[0];
    this.clearColor = hexF32(pc.stock);
    // camera (the drive-select head-unit camera, stock)
    const cn = S.nodes[S.camera].props;
    this.zNear = cn.CameraZNear ? cn.CameraZNear.v : 1;
    this.zFar = cn.CameraZFar ? cn.CameraZFar.v : 100;
    this.aspect = cn.CameraAspectRatio ? cn.CameraAspectRatio.v : W / H;
    const t = S.targets.camera.find((c) => c.active) || S.targets.camera[0];
    this.stockCam = { m: hexF32(t.xfStock), fov: hexF32(t.fovStock)[0] };
    // reflection render target
    this.rt = this._makeRT();
    this.white = this._solidTex([255, 255, 255, 255]);
    this.blackCube = this._solidCube();
    this._build();
  }

  // ---------------------------------------------------------------- scene graph
  _build() {
    const S = this.S;
    this.draws = []; this.lights = [];
    const walk = (ref, parentWorld, layer, hidden) => {
      const n = S.nodes[ref]; if (!n) return;
      const local = n.props && n.props.Transformation ? n.props.Transformation.v : I4();
      const world = mul(parentWorld, local);
      if (this.mirrorRefs.has(+ref) && n.type !== 140) layer = 1;
      const charisma = /^(CharismaObjects|CharismaRing1|CharismaSelector)$/.test(n.name);
      const hid = hidden || charisma;
      if (n.type === 120 && n.mesh) {
        const key = this._meshKeyFor(+ref, n.mesh);
        const src = S.meshes[key];
        if (src) src.clusters.forEach((c, ci) => this.draws.push({ key, ci, material: c.material, world, layer, charisma: hid, flip: det3(world) < 0, order: this.draws.length }));
      }
      if (n.type === 140) this.lights.push({ world, n });
      if (n.type === 170 && n.instance && S.nodes[n.instance]) walk(n.instance, world, layer, hid);
      for (const c of n.children) walk(c, world, layer, hid);
    };
    walk(S.root, I4(), 0, false);
    // two point lights (first two light nodes, like the sandbox)
    this.lightPos = [0, 0, 0, 0, 0, 0]; this.lightCol = [1, 1, 1, 1, 0, 0, 0, 1];
    this.lights.slice(0, 2).forEach(({ world, n }, i) => {
      this.lightPos.splice(i * 3, 3, world[12], world[13], world[14]);
      this.lightCol.splice(i * 4, 4, ...(n.props.PointLightColor ? n.props.PointLightColor.v : [1, 1, 1, 1]));
    });
    // car frame (for the car-menu camera presets)
    this.carWorld = I4();
    const find = (ref, pw) => {
      const n = S.nodes[ref]; if (!n) return false;
      const w = mul(pw, n.props && n.props.Transformation ? n.props.Transformation.v : I4());
      if (n.name === 'Exterior_Left') { this.carWorld = w; return true; }
      if (n.type === 170 && n.instance && find(n.instance, w)) return true;
      return n.children.some((c) => find(c, w));
    };
    find(S.root, I4());
  }

  _meshKeyFor(nodeRef, stock) {
    const refs = this.siteByNode[nodeRef];
    if (!refs) return stock;
    const r = refs[this.model];                   // 3 values = body model, 7 = wheels (first three = the models' own)
    return this.S.meshes[r] ? String(r) : stock;
  }

  setModel(i) {
    if (this.model === i) return;
    this.model = i;
    if (this.ready) { this._build(); this.requestRender(); }
  }

  /** overrides: Map(off -> float array). */
  setOverrides(map) { this.overrides = map; this.requestRender(); }

  // ---------------------------------------------------------------- views
  views() {
    const v = [['driveselect', 'Drive select (stock camera)'], ['carmenu', 'Car menu (vehicle settings)']];
    const cm = this.CM && this.CM.items ? this.CM.items : {};
    for (const [k, it] of Object.entries(cm)) if (it.cam && it.depth === 0 && k !== 'fahrzeugeinstellungen') v.push([k, 'Car menu: ' + (it.node || k)]);
    for (const k of ['luftfederradwechsel', 'sitze', 'belegunglenkradtaste']) if (cm[k] && cm[k].cam) v.push([k, 'Car menu: ' + (cm[k].node || k)]);
    return v;
  }

  setView(name) {
    this.view = name || 'driveselect';
    this.requestRender();
    return this.load();
  }

  _camera() {
    const vf = (fovH) => (2 * Math.atan(Math.tan((fovH * Math.PI) / 360) / this.aspect) * 180) / Math.PI;   // fov is horizontal
    let world = this.stockCam.m, fov = this.stockCam.fov, ring = true;
    const cm = this.CM && this.CM.items ? this.CM.items : {};
    const key = this.view === 'carmenu' ? 'fahrzeugeinstellungen' : this.view;
    const it = cm[key];
    if (this.view !== 'driveselect' && it && it.cam) {
      // the S7 / RS7 meshes sit offset from the A7 ones; the car-menu cameras follow the body (sandbox hmi.js MODEL_SHIFT)
      // (own-variant exports: the cameras are already relative to this variant's car, no shift)
      const d = this.S.schema === 'oemu.carscene/1' ? [0, 0, 0] : ([[0, 0, 0], [0.253, 0, -0.32], [0.304, 0, -0.318]][this.model] || [0, 0, 0]);
      world = mul(mul(this.carWorld, translate(d[0], d[1], d[2])), it.cam);
      fov = it.fov || fov; ring = false;
    } else if (this.view === 'side' || this.view === 'top') {
      const c = this.carWorld, cx = c[12], cy = c[13], cz = c[14];
      world = this.view === 'top' ? lookAt([cx, cy + 14, cz + 0.01], [cx, cy, cz], [0, 1, 0]) : lookAt([cx, cy + 1.2, cz + 13], [cx, cy + 0.6, cz], [0, 1, 0]);
      ring = false;
    }
    return { world, view: inv(world), proj: perspective(vf(fov), W / H, this.zNear, this.zFar), ring };
  }

  // ---------------------------------------------------------------- GL resources
  _makeRT() {
    const gl = this.gl, tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    const fb = gl.createFramebuffer(), rb = gl.createRenderbuffer();
    gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, W, H);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return { fb, tex };
  }
  _solidTex(px) {
    const gl = this.gl, t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(px));
    return { t, cube: false };
  }
  _solidCube() {
    const gl = this.gl, t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_CUBE_MAP, t);
    for (let i = 0; i < 6; i++) gl.texImage2D(gl.TEXTURE_CUBE_MAP_POSITIVE_X + i, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([0, 0, 0, 255]));
    return { t, cube: true };
  }
  _texture(ref, wantCube) {
    if (this.tex[ref]) return this.tex[ref];
    const t = this.S.textures[ref];
    let out = wantCube ? this.blackCube : this.white;
    if (t && t.kind === 'rendertarget') out = { t: this.rt.tex, cube: false };
    else if (t && t.kind === 'image' && t.file && !wantCube) {
      const gl = this.gl, tx = gl.createTexture();
      out = { t: tx, cube: false, pending: true };
      gl.bindTexture(gl.TEXTURE_2D, tx);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));
      const img = new Image();
      img.onload = () => {
        const pot = (n) => (n & (n - 1)) === 0;
        const mip = this.isGL2 || (pot(img.width) && pot(img.height));
        gl.bindTexture(gl.TEXTURE_2D, tx);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, t.flipY !== false);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, mip ? gl.REPEAT : gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, mip ? gl.REPEAT : gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, mip ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
        if (mip) gl.generateMipmap(gl.TEXTURE_2D);
        out.pending = false;
        this.requestRender();
      };
      img.onerror = () => { out.pending = false; };
      img.src = this.base + t.file;
    } else if (t && t.kind === 'cube' && wantCube) out = this.blackCube;   // stock export has no cube images
    this.tex[ref] = out;
    return out;
  }
  _program(typeRef) {
    if (this.progs[typeRef]) return this.progs[typeRef];
    const gl = this.gl, t = this.S.materialTypes[typeRef];
    const sh = (type, src) => {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`${t.name} shader: ${gl.getShaderInfoLog(s)}`);
      return s;
    };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, VS_HEAD + stripBuiltins(t.vs)));
    gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS_HEAD + stripBuiltins(t.fs)));
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(`${t.name} link: ${gl.getProgramInfoLog(p)}`);
    const uniforms = [];
    const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
    for (let i = 0; i < n; i++) {
      const a = gl.getActiveUniform(p, i);
      uniforms.push({ name: a.name.replace(/\[0\]$/, ''), type: a.type, size: a.size, loc: gl.getUniformLocation(p, a.name) });
    }
    const attribs = {};
    const na = gl.getProgramParameter(p, gl.ACTIVE_ATTRIBUTES);
    for (let i = 0; i < na; i++) { const a = gl.getActiveAttrib(p, i); attribs[a.name] = gl.getAttribLocation(p, a.name); }
    return (this.progs[typeRef] = { p, uniforms, attribs, name: t.name });
  }
  _geometry(key) {
    if (this.geo[key]) return this.geo[key];
    const gl = this.gl, m = this.S.meshes[key];
    const attrs = {};
    for (const a of m.attrs) {
      const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(this.BIN, a.off, m.count * a.dims), gl.STATIC_DRAW);
      attrs[a.name] = { b, dims: a.dims };
    }
    const clusters = m.clusters.map((c) => {
      const b = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(this.BIN, c.off, c.count), gl.STATIC_DRAW);
      return { b, count: c.count };
    });
    return (this.geo[key] = { attrs, clusters });
  }

  // ---------------------------------------------------------------- material values
  _value(mat, name) {
    const p = mat.props[name];
    if (!p) return undefined;
    if (p.off != null && this.overrides.has(p.off)) { const f = this.overrides.get(p.off); return Array.isArray(p.v) ? f : f[0]; }
    return p.v;
  }
  _blend(matRef) {
    const m = this.S.materials[matRef], t = this.S.materialTypes[m.type];
    const bm = m.props.BlendMode ? (m.props.BlendMode.v.int ?? m.props.BlendMode.v) : (/Alpha/.test(t.name) ? 1 : 0);
    return bm;
  }

  // ---------------------------------------------------------------- drawing
  requestRender() {
    if (!this.ready || this._raf) return;
    this._raf = requestAnimationFrame(() => { this._raf = 0; try { this.render(); } catch (e) { console.error('car render', e); this.status = 'render failed: ' + e.message; } });
  }
  onRender(fn) { this.listeners.add(fn); return () => this.listeners.delete(fn); }

  render() {
    if (!this.ready) return;
    const gl = this.gl, cam = this._camera();
    const camPos = [cam.world[12], cam.world[13], cam.world[14]];
    gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LEQUAL);
    // reflection pass (layer 1) into the floor's render target, then the main pass (layer 0)
    for (const layer of [1, 0]) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, layer === 1 ? this.rt.fb : null);
      gl.viewport(0, 0, W, H);
      const cc = layer === 1 ? this.mirrorClear : this.clearColor;
      gl.clearColor(cc[0], cc[1], cc[2], 1); gl.depthMask(true);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      const list = this.draws.filter((d) => d.layer === layer && (cam.ring || !d.charisma));
      const opaque = [], trans = [];
      for (const d of list) (this._blend(d.material) ? trans : opaque).push(d);
      const depth = (d) => { const w = d.world, v = cam.view; return v[2] * w[12] + v[6] * w[13] + v[10] * w[14] + v[14]; };
      trans.sort((a, b) => depth(a) - depth(b) || a.order - b.order);           // far first (view z is negative)
      for (const d of [...opaque, ...trans]) this._draw(d, cam, camPos);
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    for (const f of this.listeners) { try { f(this.canvas); } catch (e) { console.error(e); } }
    window.dispatchEvent(new CustomEvent('oemu-car-render'));
  }

  _draw(d, cam, camPos) {
    const gl = this.gl, S = this.S, mat = S.materials[d.material];
    if (!mat) return;
    const prog = this._program(mat.type), g = this._geometry(d.key), cl = g.clusters[d.ci];
    gl.useProgram(prog.p);
    // attributes
    for (let i = 0; i < 8; i++) gl.disableVertexAttribArray(i);
    for (const [name, loc] of Object.entries(prog.attribs)) {
      const a = g.attrs[name];
      if (!a || loc < 0) { if (loc >= 0) gl.vertexAttrib4f(loc, 0, 0, 0, 1); continue; }
      gl.bindBuffer(gl.ARRAY_BUFFER, a.b);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, a.dims, gl.FLOAT, false, 0, 0);
    }
    // uniforms
    let unit = 0;
    for (const u of prog.uniforms) {
      const T = u.type;
      if (u.name === 'modelMatrix') { gl.uniformMatrix4fv(u.loc, false, d.world); continue; }
      if (u.name === 'viewMatrix') { gl.uniformMatrix4fv(u.loc, false, cam.view); continue; }
      if (u.name === 'projectionMatrix') { gl.uniformMatrix4fv(u.loc, false, cam.proj); continue; }
      if (u.name === 'cameraPosition') { gl.uniform3fv(u.loc, camPos); continue; }
      if (u.name === 'PointLightPosition') { gl.uniform3fv(u.loc, this.lightPos.slice(0, 3 * u.size)); continue; }
      if (u.name === 'PointLightColor') { gl.uniform4fv(u.loc, this.lightCol.slice(0, 4 * u.size)); continue; }
      if (u.name === 'kzViewport') { gl.uniform4f(u.loc, 0, 0, W, H); continue; }
      if (u.name === 'kzTime') { gl.uniform1f(u.loc, 0); continue; }
      if (u.name === 'kzTextureWidth0' || u.name === 'kzTextureHeight0') { gl.uniform1f(u.loc, 1024); continue; }
      const v = this._value(mat, u.name);
      if (T === gl.SAMPLER_2D || T === gl.SAMPLER_CUBE) {
        const cube = T === gl.SAMPLER_CUBE;
        const tx = v && typeof v === 'object' && 'int' in v ? this._texture(v.int, cube) : (cube ? this.blackCube : this.white);
        gl.activeTexture(gl.TEXTURE0 + unit);
        gl.bindTexture(cube ? gl.TEXTURE_CUBE_MAP : gl.TEXTURE_2D, tx.cube === cube ? tx.t : (cube ? this.blackCube.t : this.white.t));
        gl.uniform1i(u.loc, unit++);
        continue;
      }
      const num = (x) => (typeof x === 'number' ? x : x && typeof x === 'object' && 'int' in x ? x.int : null);
      if (T === gl.FLOAT) {
        let x = num(v);
        if (x == null) x = /Intensity|Blend|Saturation|Fade|TextureIntensityMultiply/.test(u.name) ? 1 : 0;
        gl.uniform1f(u.loc, x);
      } else if (T === gl.FLOAT_VEC4) {
        const def = /Color|Ambient|Diffuse|ColorMask/.test(u.name) && !/Specular|Reflection/.test(u.name) ? [1, 1, 1, 1] : [0, 0, 0, 1];
        gl.uniform4fv(u.loc, Array.isArray(v) && v.length === 4 ? v : def);
      } else if (T === gl.FLOAT_VEC3) gl.uniform3fv(u.loc, Array.isArray(v) && v.length === 3 ? v : [0, 0, 0]);
      else if (T === gl.FLOAT_VEC2) gl.uniform2fv(u.loc, Array.isArray(v) && v.length === 2 ? v : [0, 0]);
      else if (T === gl.INT || T === gl.BOOL) gl.uniform1i(u.loc, num(v) || 0);
    }
    // state
    const bm = this._blend(d.material);
    gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); gl.frontFace(d.flip ? gl.CW : gl.CCW);
    if (!bm) { gl.disable(gl.BLEND); gl.depthMask(true); }
    else {
      gl.enable(gl.BLEND); gl.depthMask(false); gl.blendEquation(gl.FUNC_ADD);
      if (bm === 1) gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      else if (bm === 2) gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
      else gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, cl.b);
    gl.drawElements(gl.TRIANGLES, cl.count, gl.UNSIGNED_SHORT, 0);
  }
}
