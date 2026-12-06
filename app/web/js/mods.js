// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// "Available mods": what this car / firmware / options can take, each with its hardware status. Enabling a mod
// adds its change(s) to the car's change list (= the plan); Export shows them with checkboxes.

let host, ctx, data = null;
const RSMODE_TEXTS = [60227, 61085];      // Car texts 227 / 1085 = Drive select 'Individual' (stock K3341 lang_data)
const RSMODE_SET = 60011;                  // Car text 11 = 'Set individual' soft key

export function mount(h, c) {
  host = h; ctx = c;
  host.innerHTML = '<h2>Available mods</h2><p class="hint">Open a car first.</p>';
  ctx.on('profile', load);
  ctx.on('changes', () => { if (data) render(); });
}

async function load() {
  host.innerHTML = '<h2>Available mods</h2><p class="hint">Loading...</p>';
  data = await ctx.api(`/api/mods?vin=${encodeURIComponent(ctx.S.profile.vin)}`);
  render();
}

const inPlan = (mod) => ctx.S.changes.filter((c) => c.mod === mod);
const find = (key) => ctx.S.changes.find((c) => c.inputs && c.inputs.key === key);
const actOpts = (sel, extraNone) => data.actions.map((a) => `<option value="${a.id}" ${a.id === sel ? 'selected' : ''}>${ctx.esc(a.label)}${a.needs_mod && !inPlan(a.needs_mod).length ? ' (needs ' + a.needs_mod.replace('_', ' ') + ')' : ''}</option>`).join('');

function render() {
  const { esc, hwBadge, S } = ctx;
  const p = S.profile;
  host.innerHTML = `<h2>Available mods</h2>
    <p class="hint">For your ${esc(p.model)} ${esc(p.year)} (${esc(p.body)}, ${esc(p.train)}). Hardware status source: ${esc(data.hw_source)}.
    Enabling a mod adds its changes to Export, where each one can be unchecked again.</p>
    ${data.mods.map(card).join('')}`;
  wire();
}

function card(m) {
  const { esc, hwBadge } = ctx;
  const chs = inPlan(m.id);
  const on = chs.length > 0;
  let body = '';
  if (m.available) {
    if (m.how === 'edit') body = `<button data-goto="edit">Open Edit mode</button>`;
    else if (m.how === 'edit_car') body = `<button data-goto="car">Edit the car</button>`;
    else if (m.how === 'form') body = form(m);
    else if (m.how === 'fec') body = fecList();
  }
  return `<div class="card ${m.available ? '' : 'off'}" data-mod="${m.id}">
    <div class="row"><b class="grow">${esc(m.title)}</b>${on ? `<span class="pill">${chs.length} in plan</span>` : ''} ${hwBadge(m.hw)}</div>
    <p class="desc">${esc(m.desc)}</p>
    ${m.note_car ? `<div class="hint">${esc(m.note_car)}</div>` : ''}
    ${m.available ? '' : `<div class="why">${esc(m.why)}</div>`}
    ${m.hw && m.hw.status === 'BROKEN_ON_CAR' ? `<div class="badbox">Broken on the car: ${esc(m.hw.what_the_car_does || m.hw.note || '')}${m.hw.per_car ? ' (' + esc(m.hw.per_car) + ')' : ''}</div>` : ''}
    ${ctx.hwIssues(find(m.id) ? find(m.id).hw : m.hw)}
    ${body}</div>`;
}

function form(m) {
  const p = ctx.S.profile, esc = ctx.esc;
  if (m.id === 'touchpad') {
    const c = find('touchpad'), v = (c && c.inputs) || {};
    return `<div class="form-grid">${[1, 2, 3, 4, 5, 6].map((n) => `<span>Field ${n}</span><select data-f="field${n}">${actOpts(v['field' + n] || 'stock')}</select>`).join('')}</div>
      <p><button class="primary" data-save="touchpad">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="touchpad">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'star_button') {
    const c = find('star_button'), v = (c && c.inputs) || {};
    return `<div class="form-grid">
      ${p.heated_wheel ? '<span>Press</span><span class="hint">stays stock (heated steering wheel)</span>' : `<span>Press</span><select data-f="press">${actOpts(v.press || 'stock')}</select>`}
      <span>Hold</span><select data-f="hold">${actOpts(v.hold || 'rsfocus')}</select></div>
      <p><button class="primary" data-save="star_button">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="star_button">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'ds1_app') {
    const c = find('ds1_app'), v = (c && c.inputs) || {};
    return `<div class="form-grid"><span>Launch from</span><select data-f="launch">
      <option value="app" ${v.launch !== 'button' ? 'selected' : ''}>MENU tile with the DS logo (default)</option>
      <option value="button" ${v.launch === 'button' ? 'selected' : ''}>Bottom-left button (broken on car)</option></select>
      <span>DS1 Wi-Fi name</span><input data-f="ssid" value="${esc(v.ssid || '')}" placeholder="the DS1's own hotspot (SSID)">
      <span>DS1 Wi-Fi password</span><input data-f="password" type="password" value="${esc(v.password || '')}"></div>
      <p class="hint">The DS1 needs its hotspot name and password on the card to join (joining from the MMI makes the DS1 restart).
      They go ONLY onto the card you export for your own car.</p>
      <p class="hint">MENU tile: takes the Audi connect place and puts the DS logo on it (System pictures 8702-8704 are shared
      with Audi connect, so its globe shows the DS logo too).${p.audi_connect ? '' : ' Your car has no Audi connect: OEMUnlocker adds the MENU label-position fix (8-place .wlc layouts over the 7-place ones) to the card automatically. The DS1 app works; the label fix is built, not yet tested on a car.'}</p>
      <p><button class="primary" data-save="ds1_app">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="ds1_app">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'startup') {
    const c = find('startup');
    return `<div class="form-grid"><span>Picture</span><input type="file" accept="image/*" data-file="startup"></div>
      ${c ? `<p><img src="${ctx.assetUrl(c.inputs.asset)}" style="max-width:260px;border:1px solid #333"> <button data-del="startup">Remove</button></p>` : ''}
      <p class="hint">The picture is fitted to 800x480. The startup screen is not drawn by the emulator (it shows before the MMI starts).</p>`;
  }
  if (m.id === 'rsmode_name') {
    const c = find('rsmode_name');
    return `<div class="form-grid"><span>New name</span><input data-f="name" maxlength="20" value="${esc(c ? c.inputs.name : 'RS Mode')}"></div>
      <p><button class="primary" data-save="rsmode_name">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="rsmode_name">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'cockpit') {
    const c = find('cockpit');
    return `<p><button class="primary" data-save="cockpit">${c ? 'In plan' : 'Add to plan'}</button> ${c ? '<button data-del="cockpit">Remove</button>' : ''}</p>`;
  }
  return '';
}

function fecList() {
  const f = data.fec, esc = ctx.esc;
  if (!f.ready) return `<div class="warnbox">${esc(f.note)}</div>`;
  if (!f.codes.length) return '<p class="hint">No FEC codes listed for this firmware.</p>';
  return `<div class="warnbox"><b>Needs a patched unit.</b> ${esc(f.prerequisite || '')}</div>
    ${f.note ? `<p class="hint">${esc(f.note)}</p>` : ''}
    ${f.codes.map((c) => {
    const key = 'fec:' + c.code, ch = find(key);
    return `<div class="chg"><input type="checkbox" data-fec="${esc(c.code)}" ${ch ? 'checked' : ''}>
      <span class="t">${esc(c.code)} &middot; ${esc(c.name || c.title || '')}<small>Patcher: M.I.B. (not bundled: download link on the Patchers page)${c.audi_c7 ? ' &middot; ' + esc(c.audi_c7) : ''}</small></span>
      <span></span><span></span></div>`;
  }).join('')}`;
}

const TITLES = { touchpad: 'Touch pad 1-6 remap', star_button: 'Steering wheel star button', ds1_app: 'DS1 app', cockpit: 'Cockpit gauges', rsmode_name: 'RS Mode name', startup: 'Startup screen' };

function wire() {
  host.querySelectorAll('[data-goto]').forEach((b) => { b.onclick = () => {
    ctx.emit('goto', { tab: 'edit' });
    if (b.dataset.goto === 'car') { const d = document.getElementById('car-details'); if (d) { d.open = true; d.scrollIntoView(); } }
  }; });
  host.querySelectorAll('[data-del]').forEach((b) => { b.onclick = async () => { const c = find(b.dataset.del); if (c) await ctx.removeChange(c.id); ctx.toast('Removed from the plan'); }; });
  host.querySelectorAll('[data-save]').forEach((b) => { b.onclick = async () => {
    const id = b.dataset.save, cardEl = b.closest('.card'), inputs = { key: id };
    cardEl.querySelectorAll('[data-f]').forEach((el) => { inputs[el.dataset.f] = el.value; });
    let title = TITLES[id];
    if (id === 'rsmode_name') {
      const name = (inputs.name || '').trim(); if (!name) return;
      inputs.texts = Object.fromEntries([...RSMODE_TEXTS.map((t) => [t, name]), [RSMODE_SET, `Set ${name}`]]);
      title = `Drive select 'Individual' -> '${name}'`;
    }
    if (id === 'touchpad') title += ': ' + [1, 2, 3, 4, 5, 6].map((n) => `${n}=${inputs['field' + n]}`).join(' ');
    if (id === 'star_button') title += `: ${inputs.press ? 'press=' + inputs.press + ', ' : ''}hold=${inputs.hold}`;
    if (id === 'ds1_app') title += ` (${inputs.launch === 'button' ? 'bottom-left button' : 'MENU tile'})`;
    await ctx.upsertChange({ kind: id, mod: id, title, inputs });
    ctx.toast('Added to the plan - see Export');
  }; });
  host.querySelectorAll('[data-file]').forEach((inp) => { inp.onchange = async () => {
    const f = inp.files[0]; if (!f) return;
    const url = await fitImage(f, 800, 480);
    const asset = await ctx.uploadAsset(url);
    await ctx.upsertChange({ kind: 'startup', mod: 'startup', title: `Startup screen: ${f.name}`, inputs: { key: 'startup', asset, w: 800, h: 480 } });
    ctx.toast('Startup screen added to the plan');
  }; });
  host.querySelectorAll('[data-fec]').forEach((cb) => { cb.onchange = async () => {
    const code = cb.dataset.fec, key = 'fec:' + code, ch = find(key);
    const info = data.fec.codes.find((c) => c.code === code) || {};
    if (cb.checked && !ch) await ctx.addChange({ kind: 'fec', mod: 'fec', title: `FEC ${code} ${info.name || ''}`.trim(), inputs: { key, code, patcher: data.fec.patcher, hw_key: data.fec.hw_key } });
    if (!cb.checked && ch) await ctx.removeChange(ch.id);
  }; });
}

// fit a picture into w x h (cover, centred) and return a PNG data URL
async function fitImage(file, w, h) {
  const url = URL.createObjectURL(file);
  const img = await new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = url; });
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'), k = Math.max(w / img.width, h / img.height);
  g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
  g.drawImage(img, (w - img.width * k) / 2, (h - img.height * k) / 2, img.width * k, img.height * k);
  URL.revokeObjectURL(url);
  return c.toDataURL('image/png');
}
