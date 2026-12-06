// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// "Edit the car": the MMI 3D car's look. Each choice = ONE change (kind 'carlook', mod 'customize_car') with a
// content.kzb recipe the card builder applies to the STOCK content.kzb on the PC (installer PLAN_OPS: car look = a PUT
// of the whole patched file; no on-car patching). The preview applies exactly the same byte sets, only for changes
// that are checked and not excluded from the plan.
//
// Recipes (inputs.recipe; params = the other inputs): 'paint', 'rim_finish', 'trim'. All three share one form:
//   target  '/mnt/app/eso/content.kzb', stock_sha256, stock_size,
//   sets    [{off, old, new, what}]  hex little-endian float32; old = the stock bytes at off (the builder refuses if
//           they differ), new = the bytes to write. Sites/stock values: carlook_data.json (made from the stock file).
// Groups the package cannot do are listed as NOT editable with the reason; no change is made for them.
import { CarRenderer, f32Hex, hexF32 } from './car_render.js';

const MARK = '7.wolslaeR';
const css = document.createElement('link');
css.rel = 'stylesheet'; css.href = new URL('./car.css', import.meta.url).href;
document.head.appendChild(css);

const R = new CarRenderer();
let DATA = null;
const dataP = fetch(new URL('./carlook_data.json', import.meta.url)).then((r) => r.json()).then((d) => (DATA = d));

// shared with the emulator (it draws the car under the see-through firmware Car screens)
window.__oemuCar = {
  get canvas() { R.load(); return R.canvas; },
  setView: (name) => R.setView(name),
  views: () => R.views(),
  load: () => R.load(),
  render: () => R.requestRender(),
  onRender: (fn) => R.onRender(fn),
  get ready() { return R.ready; },
  get status() { return R.status; },
  get view() { return R.view; },
  mark: MARK,
};

const modelIndex = (m) => (/^RS/i.test(m || '') ? 2 : /^S\d/i.test(m || '') ? 1 : 0);
const MODEL_NAMES = ['A6 / A7 (C7.5 A7 Sportback meshes)', 'S6 / S7 (C7.5 S7 meshes)', 'RS 6 / RS 7 (C7.5 RS 7 meshes)'];
const rgbHex = (c) => '#' + c.map((v) => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, '0')).join('');
const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);

// groups the unit can't be given by a package (yet), with the reason (evidence in the old code, see the report)
const NOT_EDITABLE = [
  ['Model (body)', 'Swapping the body rewrites mesh links and wheel placements in several content.kzb scenes. The only table of those sites is the upstream ClusterMap CarLookTable, which we may not ship (unit/INVENTORY.md F2); our own per-train table is not made yet. The unit picks the model from the car\'s coding.'],
  ['Rims (wheel model)', 'Same mesh/placement table as Model (not ours yet). The Stance SF10 / custom wheel also needs new geometry in the wheel slot; that patch had a stock-diff bug in earlier builds.', 'mod.sf10_wheels_rim_colours'],
  ['Brake calipers', 'On every stock wheel the calipers are painted into the wheel texture; only the 20-spoke (BBS) wheel uses the colourable caliper material (A3RubberNew), and wheel swaps are not available.'],
  ['Seat colour / Steering wheel colour', 'These recolour blocks of the ETC1 texture atlases. The old block list is the ClusterMap package\'s kzb_tint.txt (not ours) and the builder has no ETC1 writer yet.'],
  ['Steering wheel button picture', 'Upstream ClusterMap feature (CarLook WHEELS); no own implementation.'],
  ['Grille mesh', 'Needs the RealSlow.7 body v6, where the grille is a separate part; the stock body has none.'],
  ['RealSlow.7 body / Stance SF10 wheels', 'Geometry made for one car (the owner\'s RS 7), not part of this release. The preview always shows the STOCK body and wheels.', 'mod.car_body'],
];

export async function mount(host, ctx) {
  const { S, esc } = ctx;
  let hwTable = null;
  ctx.api('/api/hw').then((h) => { hwTable = h; draw(); }).catch(() => {});
  await dataP.catch((e) => { host.innerHTML = `<div class="badbox">Car-look data missing: ${esc(e.message)}</div>`; throw e; });

  host.innerHTML = `
    <div class="car-panel">
      <div class="car-view">
        <canvas id="car-copy" width="800" height="480"></canvas>
        <div class="car-view-bar"><select id="car-viewsel"></select><span id="car-status" class="hint"></span></div>
        <div id="car-model" class="hint"></div>
      </div>
      <div id="car-groups"></div>
      <details class="car-no"><summary>Not editable (why)</summary><div id="car-no"></div></details>
    </div>`;
  const $ = (id) => host.querySelector('#' + id);
  const copy = $('car-copy').getContext('2d');
  R.onRender((c) => { copy.drawImage(c, 0, 0); $('car-status').textContent = ''; });
  const sel = $('car-viewsel');
  const fillViews = () => { sel.innerHTML = R.views().map(([k, l]) => `<option value="${k}"${k === R.view ? ' selected' : ''}>${esc(l)}</option>`).join(''); };
  fillViews();
  sel.onchange = () => R.setView(sel.value);

  // lazy: the 17 MB geometry only when the section is opened (or __oemuCar is used)
  const det = host.closest('details');
  const open = () => {
    $('car-status').textContent = 'loading car...';
    R.load().then(() => { fillViews(); R.requestRender(); }).catch((e) => { $('car-status').textContent = 'Car preview failed: ' + e.message; });
  };
  if (!det || det.open) open();
  else det.addEventListener('toggle', () => { if (det.open) open(); });

  // ---------------------------------------------------------------- hw status
  function hwFor(key) {
    const items = (hwTable && hwTable.items) || {};
    for (const k of [key, 'mod:customize_car', 'customize_car', 'kind:carlook', 'carlook']) if (k && items[k]) return { ...items[k], key: k };
    return { status: 'BUILT_UNTESTED', note: 'no hardware record yet' };
  }

  // ---------------------------------------------------------------- groups the package applies
  const D = () => DATA;
  const src = () => ({ target: D().source.unit_path, stock_sha256: D().source.sha256, stock_size: D().source.size });
  const GROUPS = [
    {
      id: 'paint', label: 'Paint', recipe: 'paint', hw: 'mod.paint_caliper_livery',
      options: () => D().paint.presets.map(([n]) => n),
      custom: true,
      sets(value) {
        const p = D().paint.presets.find(([n]) => n === value);
        const rgb = p ? p[1] : (/^#[0-9a-f]{6}$/i.test(value) ? hexRgb(value) : null);
        if (!rgb) return null;
        const k = D().paint.ambient_ratio;
        return D().paint.sites.map((s) => ({ off: s.off, old: s.old, what: s.what,
          new: f32Hex(s.prop === 'Ambient' ? [...rgb.map((x) => x * k), 1] : [...rgb, 1]) }));
      },
      note: 'Every paint material of the unit (A6, A7, S6, S7, RS 6, RS 7, allroad) gets the colour; Diffuse = colour, Ambient = colour x 0.15 (the stock silver\'s own ratio).',
    },
    {
      id: 'rim_finish', label: 'Rim finish', recipe: 'rim_finish', hw: 'mod.sf10_wheels_rim_colours',
      options: () => D().rim_finish.names,
      sets(value) { return tableSets(D().rim_finish, value); },
      note: 'Colours the stock wheel materials (all models\' wheels).',
    },
    {
      id: 'trim', label: 'Exterior trim (RS)', recipe: 'trim', hw: 'mod.paint_caliper_livery',
      options: () => D().trim.names,
      sets(value) { return tableSets(D().trim, value); },
      only: () => (modelIndex(S.profile && S.profile.model) === 2 ? '' : 'Only the RS 6 / RS 7 body uses this trim material (AU573_RS_PA_Matt: grille, intakes, window surrounds); it would not show on this car.'),
      note: 'Grille, lower intakes, window surrounds and sill strip of the RS body.',
    },
  ];
  function tableSets(T, value) {
    const i = T.names.indexOf(value);
    if (i <= 0) return null;
    return T.sites.filter((s) => s.values[i] !== s.old).map((s) => ({ off: s.off, old: s.old, new: s.values[i], what: s.what }));
  }
  const stockOf = (g) => g.options()[0];

  const myChanges = () => S.changes.filter((c) => c.kind === 'carlook' && c.inputs && typeof c.inputs.key === 'string' && c.inputs.key.startsWith('carlook:'));
  const changeOf = (g) => myChanges().find((c) => c.inputs.key === 'carlook:' + g.id);

  async function choose(g, value) {
    const old = changeOf(g);
    try {
      if (value === stockOf(g)) { if (old) await ctx.removeChange(old.id); return; }
      const sets = g.sets(value);
      if (!sets || !sets.length) { ctx.toast('Nothing to change for ' + value); return; }
      const label = /^#/.test(value) ? `custom ${value}` : value;
      await ctx.upsertChange({
        kind: 'carlook', mod: 'customize_car', title: `Car: ${g.label} = ${label}`,
        inputs: { key: 'carlook:' + g.id, recipe: g.recipe, hw_key: g.hw, group: g.id, value, ...src(), sets },
      });
    } catch (e) { ctx.toast('Car change failed: ' + e.message); }
  }

  // ---------------------------------------------------------------- preview = checked, not excluded changes only
  function applyPreview() {
    const ov = new Map();
    for (const c of S.changes) {
      if (c.kind !== 'carlook' || !c.checked || c.excluded || !c.inputs || !c.inputs.recipe) continue;
      if (c.inputs.target && c.inputs.target !== '/mnt/app/eso/content.kzb') continue;
      for (const s of c.inputs.sets || []) ov.set(s.off, hexF32(s.new));
    }
    R.setOverrides(ov);
  }

  // ---------------------------------------------------------------- UI
  function draw() {
    if (!S.profile) { $('car-groups').innerHTML = '<div class="placeholder">Open a car first.</div>'; return; }
    const mi = modelIndex(S.profile.model);
    R.setModel(mi);
    $('car-model').innerHTML = `Your car: <b>${esc(S.profile.model || '?')} ${esc(S.profile.year || '')} ${esc(S.profile.body || '')}</b> &middot; shown with ${esc(MODEL_NAMES[mi])}` +
      (S.profile.body === 'C7' || /^(A6|S6|RS6|RS 6)/i.test(S.profile.model || '') ? ' <span class="car-approx">(preview body is approximate: the export holds only the C7.5 A7/S7/RS7 meshes)</span>' : '');
    $('car-groups').innerHTML = GROUPS.map((g) => {
      const ch = changeOf(g), cur = ch ? ch.inputs.value : stockOf(g);
      const block = g.only ? g.only() : '';
      // before a change exists the registry's overall status is about the OLD on-car menu; never show that as verified
      let h = ch && ch.hw ? ch.hw : hwFor(g.hw);
      if (!ch && h.status === 'VERIFIED_ON_CAR') h = { ...h, status: 'BUILT_UNTESTED', note: `${h.note || ''}\nRegistry ${h.key}: verified with the old on-car menu; this package recipe is not yet.`.trim() };
      const broken = h.status === 'BROKEN_ON_CAR';
      const opts = g.options().map((n) => `<option${n === cur ? ' selected' : ''}>${esc(n)}</option>`).join('') +
        (g.custom ? `<option value="__custom"${/^#/.test(cur) ? ' selected' : ''}>Custom colour...</option>` : '');
      let state = '';
      if (ch && !ch.checked) state = '<div class="car-warn">Unchecked in Export: not in the update and not in the preview.</div>';
      else if (ch && ch.excluded) state = `<div class="car-warn">Left out of the plan: ${esc(ch.excluded)}</div>`;
      return `<div class="car-g${broken ? ' car-broken' : ''}${block ? ' car-off' : ''}" data-g="${g.id}">
        <div class="car-gh"><b>${esc(g.label)}</b> ${ctx.hwBadge(h)}</div>
        ${block ? `<div class="hint">${esc(block)}</div>` : `
        <div class="car-row"><select class="car-sel">${opts}</select>
          ${g.custom ? `<input type="color" class="car-col" value="${/^#/.test(cur) ? cur : rgbHex([0.79, 0.77, 0.75])}"${/^#/.test(cur) ? '' : ' hidden'}>` : ''}
          ${ch ? '<button class="car-reset" title="Back to stock (removes the change)">Stock</button>' : ''}</div>
        <div class="hint">${esc(g.note)}</div>${state}`}
      </div>`;
    }).join('');
    $('car-groups').querySelectorAll('.car-g').forEach((el) => {
      const g = GROUPS.find((x) => x.id === el.dataset.g);
      const s = el.querySelector('.car-sel'), col = el.querySelector('.car-col'), rst = el.querySelector('.car-reset');
      if (s) s.onchange = () => {
        if (s.value === '__custom') { if (col) { col.hidden = false; col.click(); } return; }
        choose(g, s.value);
      };
      if (col) col.onchange = () => choose(g, col.value.toLowerCase());
      if (rst) rst.onclick = () => choose(g, stockOf(g));
    });
    $('car-no').innerHTML = NOT_EDITABLE.map(([n, why, key]) => {
      const h = key ? hwFor(key) : { status: 'NOT_POSSIBLE', note: why };
      const st = h.status === 'BROKEN_ON_CAR' ? h : { status: 'NOT_POSSIBLE', note: why };
      return `<div class="car-g car-off${h.status === 'BROKEN_ON_CAR' ? ' car-broken' : ''}"><div class="car-gh"><b>${esc(n)}</b> ${ctx.hwBadge(st)}</div><div class="hint">${esc(why)}</div></div>`;
    }).join('');
  }

  ctx.on('profile', () => { draw(); applyPreview(); });
  ctx.on('changes', () => { draw(); applyPreview(); });
  draw(); applyPreview();
}
