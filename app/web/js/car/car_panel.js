// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// "Edit the car": the MMI 3D car's look. Each choice = ONE change (kind 'carlook', mod 'customize_car') with a
// content.kzb recipe the card builder applies to the STOCK content.kzb on the PC (installer PLAN_OPS: car look = a PUT
// of the whole patched file; no on-car patching). The preview applies exactly the same byte sets, only for changes
// that are checked and not excluded from the plan.
//
// RealSlow.7 options (recipe 'kzb_set', inputs.name realslow7_body / stance_sf10): opt-in checkboxes, RS 7 only, see OPTIONS.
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

// the car's own 3D car: /car/<VIN>/ = its vehicle variant exported from its (virtual) unit's content.kzb (lib/carmodels.py)
const carBase = (S) => `/car/${encodeURIComponent(S.profile.vin)}/v_${encodeURIComponent((S.profile.variant || S.profile.model || 'x').replace(/[^A-Za-z0-9_.-]/g, ''))}${(S.checksum || '').slice(0, 10)}${S.vuState || ''}/`;
const rgbHex = (c) => '#' + c.map((v) => Math.round(Math.max(0, Math.min(1, v)) * 255).toString(16).padStart(2, '0')).join('');
const hexRgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);

// groups the unit can't be given by a package (yet), with the reason (evidence in the old code, see the report)
const NOT_EDITABLE = [
  ['Model (body) swap', 'Not baked into the card from here: pick it ON THE CAR in Setup MMI > Customize Car > Car model (mod "Customize Car menu", on by default). The builder points the drive select + car menu scenes at another stock 3D car (9 C7 cars; not on the A6 allroad, whose drive select has its own copy of the body). RS 7: the RealSlow.7 body is in RealSlow.7 options.'],
  ['Rims (wheel model swap)', 'Not baked into the card from here: pick it ON THE CAR in Setup MMI > Customize Car > Rims (A7, S7, RS 7, S6, RS 6, A6, 20-spoke; Stance SF10 with the RS 7 opt-in). Colour any wheel with Rim finish.'],
]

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
      <div id="car-pics"></div>
      <div id="car-opts"></div>
      <details class="car-no"><summary>Not editable yet (why)</summary><div id="car-no"></div></details>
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
    if (S.profile) R.setSource(carBase(S));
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
  // value groups from carlook_data.json (sites + presets + ambient ratio, made from the stock file): Diffuse = colour,
  // Ambient = colour x the material's own stock ratio
  function colourGroup(id, label, recipe) {
    return {
      id, label, recipe, hw: 'mod.paint_caliper_livery', custom: true,
      options: () => (D()[id] ? D()[id].presets.map(([n]) => n) : ['Stock']),
      sets(value) {
        const T = D()[id]; if (!T) return null;
        const p = T.presets.find(([n]) => n === value);
        const rgb = p ? p[1] : (/^#[0-9a-f]{6}$/i.test(value) ? hexRgb(value) : null);
        if (!rgb) return null;
        return T.sites.map((s) => { const a = hexF32(s.old)[3]; return { off: s.off, old: s.old, what: s.what,
          new: f32Hex(s.prop === 'Ambient' ? [...rgb.map((x) => x * T.ambient_ratio), a] : [...rgb, a]) }; });
      },
      note: (D() && D()[id] && D()[id].note) || '',
    };
  }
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
      only: () => (/^RS ?7/i.test((S.profile && S.profile.model) || '') ? '' : 'Only the RS 7 Sportback 3D car uses this trim material (AU573_RS_PA_Matt: grille, intakes, window surrounds; the RS 6 Avant has its own AU572_RS6_PA_Matt, no recipe yet); it would not show on this car.'),
      note: 'Grille, lower intakes, window surrounds and sill strip of the RS body.',
    },
    colourGroup('caliper', 'Brake calipers', 'caliper_colour'),
    colourGroup('grille', 'Grille', 'grille'),
    colourGroup('interior', 'Seats / steering wheel / interior', 'interior'),
    colourGroup('brake_disc', 'Brake discs', 'brake_disc'),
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

  // ---------------------------------------------------------------- RealSlow.7 options (opt-in, off by default)
  // ONE change each (kind 'carlook', recipe 'kzb_set'): the card builder writes the fixed byte sets of
  // installer/builder/payloads/kzb_sets/<name>.json into the stock content.kzb (full-file PUT, uninstall = stock).
  // Preview: the 3D car is exported from the virtual unit's content.kzb, i.e. with the plan installed (no overrides).
  const OPTIONS = [
    { name: 'realslow7_body', label: 'RealSlow.7 body', hw: 'mod.realslow7_body',
      note: 'The lowered RealSlow.7 RS 7 body from the owner\'s car (grille restore, trim split, texture-seam fix): same bytes as the owner\'s content.kzb. Leave it off for the standard Audi RS 7 body.' },
    { name: 'stance_sf10', label: 'Stance SF10 wheels', hw: 'mod.stance_sf10',
      note: 'The Stance SF10 (v19 round-tire wheel from the owner\'s car) on all four wheels, passenger side turned to face out. The wheels\' floor reflection goes away (its node carries the 4th wheel). Rim colour: Rim finish (e.g. SF10 Grey).' },
  ];
  const isRS7 = () => (S.profile && (S.profile.variant ? S.profile.variant === 'rs7' : /^RS ?7/i.test(S.profile.model || '')));
  const optChange = (o) => myChanges().find((c) => c.inputs.key === 'carlook:' + o.name);
  async function setOption(o, on) {
    const old = optChange(o);
    try {
      if (!on) { if (old) await ctx.removeChange(old.id); return; }
      if (old) return;
      await ctx.upsertChange({
        kind: 'carlook', mod: o.name, title: `Car: ${o.label}`,
        inputs: { key: 'carlook:' + o.name, recipe: 'kzb_set', name: o.name, hw_key: o.hw, target: '/mnt/app/eso/content.kzb' },
      });
    } catch (e) { ctx.toast('Car change failed: ' + e.message); }
  }
  function drawOptions() {
    const el = $('car-opts');
    if (!el) return;
    if (!S.profile) { el.innerHTML = ''; return; }
    const rs7 = isRS7();
    el.innerHTML = '<div class="car-opts-h"><b>RealSlow.7 options</b> <span class="hint">(off unless you tick them)</span></div>' + OPTIONS.map((o) => {
      const ch = optChange(o);
      const h = ch && ch.hw ? ch.hw : hwFor(o.hw);
      let state = '';
      if (ch && !ch.checked) state = '<div class="car-warn">Unchecked in Export: not in the update and not in the preview.</div>';
      else if (ch && ch.excluded) state = `<div class="car-warn">Left out of the plan: ${esc(ch.excluded)}</div>`;
      else if (ch && S.vuState !== 'ready') state = '<div class="hint">Preview: the 3D car updates when the virtual unit with this change is ready.</div>';
      const why = rs7 ? '' : 'Only for the RS 7 Sportback: made for its body mesh and its drive-select scene\'s wheel nodes (the body also restyles two A6 Avant-only parts). Your car shows another 3D car, so it would not show / would change the wrong car.';
      return `<div class="car-g${rs7 ? '' : ' car-off'}" data-o="${o.name}">
        <div class="car-gh"><label><input type="checkbox" class="car-opt"${ch ? ' checked' : ''}${rs7 || ch ? '' : ' disabled'}> <b>${esc(o.label)}</b></label> ${ctx.hwBadge(h)}</div>
        <div class="hint">${esc(why || o.note)}</div>${state}</div>`;
    }).join('');
    el.querySelectorAll('.car-g').forEach((g) => {
      const o = OPTIONS.find((x) => x.name === g.dataset.o);
      const cb = g.querySelector('.car-opt');
      if (cb) cb.onchange = () => setOption(o, cb.checked);
    });
  }

  // ---------------------------------------------------------------- steering wheel button picture (kzb_png, same size)
  const picChange = () => myChanges().find((c) => c.inputs.key === 'carlook:wheel_button');
  function drawPics() {
    const el = $('car-pics'), T = D().wheel_button;
    if (!el || !T || !S.profile) { if (el) el.innerHTML = ''; return; }
    const ch = picChange(), cur = ch ? ch.inputs.name : '';
    const vid = String((S.profile.variant || S.profile.model || '')).toLowerCase().replace(/\s/g, '');
    const mine = T.pictures.filter((p) => vid && p.name.toLowerCase().includes(vid));
    const list = (mine.length ? mine : T.pictures);
    el.innerHTML = `<div class="car-g" data-p="1"><div class="car-gh"><b>Steering wheel button picture</b> ${ctx.hwBadge(ch && ch.hw ? ch.hw : hwFor('mod.paint_caliper_livery'))}</div>
      <div class="car-row"><select class="car-pic">${list.map((p) => `<option value="${esc(p.name)}"${p.name === cur ? ' selected' : ''}>${esc(p.name.split('/').pop())}</option>`).join('')}</select>
        <input type="file" accept="image/*" class="car-picf"> ${ch ? '<button class="car-picx">Stock</button>' : ''}</div>
      <div class="hint">${esc(T.note)} Your picture is fitted to ${list[0] ? `${list[0].w}x${list[0].h}` : 'the stock size'}.${ch ? ' In the plan: ' + esc(ch.inputs.file_name || '') : ''}</div></div>`;
    const f = el.querySelector('.car-picf'), x = el.querySelector('.car-picx'), sel = el.querySelector('.car-pic');
    f.onchange = async () => {
      const file = f.files[0]; if (!file) return;
      const pic = T.pictures.find((p) => p.name === sel.value) || list[0];
      try {
        const url = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(file); });
        const img = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = url; });
        const c = document.createElement('canvas'); c.width = pic.w; c.height = pic.h;
        const g = c.getContext('2d'), k = Math.min(pic.w / img.width, pic.h / img.height);
        g.drawImage(img, (pic.w - img.width * k) / 2, (pic.h - img.height * k) / 2, img.width * k, img.height * k);
        const asset = await ctx.uploadAsset(c.toDataURL('image/png'));
        await ctx.upsertChange({ kind: 'carlook', mod: 'customize_car', title: `Car: steering wheel button picture (${file.name})`,
          inputs: { key: 'carlook:wheel_button', recipe: 'kzb_png', hw_key: 'mod.paint_caliper_livery', name: pic.name, asset, file_name: file.name } });
        ctx.toast('Steering wheel button picture added to the plan');
      } catch (e) { ctx.toast('Picture failed: ' + e.message); }
    };
    if (x) x.onclick = async () => { const c = picChange(); if (c) await ctx.removeChange(c.id); };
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
    if (R.setSource(carBase(S))) {
      $('car-status').textContent = 'loading car...';
      R.load().then(() => { fillViews(); R.requestRender(); }).catch((e) => { $('car-status').textContent = 'Car preview failed: ' + e.message; });
    }
    $('car-model').innerHTML = `Your car: <b>${esc(S.profile.model || '?')} ${esc(S.profile.body_style && !String(S.profile.model || '').toLowerCase().includes(S.profile.body_style.toLowerCase()) ? S.profile.body_style : '')} ${esc(S.profile.year || '')} ${esc(S.profile.body || '')}</b> <span id="car-src"></span>`;
    fetch(carBase(S) + 'info.json').then((r) => (r.ok ? r.json() : null)).then((i) => {
      const el = host.querySelector('#car-src'); if (!el || !i) return;
      el.innerHTML = `&middot; 3D car from this firmware's content.kzb: <code>${esc(i.variant)}_CharismaView_Leftsided</code>${i.virtual_unit ? ' (virtual unit)' : ''}` +
        (i.model && !i.model.own_3d ? ` <span class="car-approx">(${esc(i.model.note)})</span>` : '');
    }).catch(() => {});
    $('car-groups').innerHTML = GROUPS.map((g) => {
      const ch = changeOf(g), cur = ch ? ch.inputs.value : stockOf(g);
      const block = g.only ? g.only() : '';
      // before a change exists the registry's overall status is about the OLD on-car menu; never show that as verified
      const h = ch && ch.hw ? ch.hw : hwFor(g.hw);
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
    drawOptions();
    drawPics();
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
