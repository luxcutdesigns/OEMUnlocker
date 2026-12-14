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
    // 2026-12-12 (user): A-series cars (A6, A7, A6 allroad, A6 L ...) get a warning, never a block: the DS1 app's
    // gauges, tunes and logging are made for the 4.0T (S6 / S7 / RS6 / RS7) running DS1 tunes.
    const aSeries = /^A\d/i.test(String(p.model || '').trim());
    return `${aSeries ? `<div class="warnbox"><b>Made for 4.0T cars.</b> The DS1 app (Dyno Spectrum) is made for 4.0T TFSI cars (S6, S7, RS6, RS7) running DS1 tunes. Your ${esc(p.model)} can install it, but its gauges, tunes and logging may not match your engine.</div>` : ''}
      <div class="form-grid"><span>Launch from</span><select data-f="launch">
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
    return `<p>The startup animation has its own editor: keep the original Audi animation and add to it, or start from black;
      photos, vectors (SVG), text in the MMI's fonts and video, each moved / resized / faded on a timeline.</p>
      <p><button class="primary" data-goto="startup">Open the Startup editor</button>
      ${c ? `<span class="hint"> Saved: ${ctx.esc(c.title)}</span>` : ''}</p>
      <p class="hint">The emulator does not draw it (it shows before the MMI starts); the editor plays it, including the exact file the card carries.</p>`;
  }

  if (m.id === 'rsmode_name') {
    const c = find('rsmode_name');
    return `<div class="form-grid"><span>New name</span><input data-f="name" maxlength="20" value="${esc(c ? c.inputs.name : 'RS Mode')}"></div>
      <p><button class="primary" data-save="rsmode_name">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="rsmode_name">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'ds1_units') {                                  // v109
    const c = find('ds1_units'), v = (c && c.inputs) || {};
    const metric = v.units ? v.units === 'metric' : !/^MHI2_US/.test(p.train || '');
    return `<div class="form-grid"><span>Units</span><select data-f="units">
      <option value="us" ${metric ? '' : 'selected'}>US (mph, psi, F, lb-ft)</option>
      <option value="metric" ${metric ? 'selected' : ''}>Metric (km/h, bar, C, Nm)</option></select></div>
      <p><button class="primary" data-save="ds1_units">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="ds1_units">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'cockpit_timers') {                             // v109
    const c = find('cockpit_timers'), v = (c && c.inputs) || {};
    const o = (val, sel, lbl) => `<option value="${val}" ${val === sel ? 'selected' : ''}>${lbl}</option>`;
    return `<div class="form-grid"><span>First screen</span><select data-f="screen">${o('gauges', v.screen || 'gauges', 'Gauges')}${o('timers', v.screen, 'Timers')}${o('dyno', v.screen, 'Dyno')}</select>
      <span>Launch timer takes over</span><select data-f="launch_hud">${o('1', v.launch_hud || '1', 'On')}${o('0', v.launch_hud, 'Off')}</select>
      <span>Shift light rpm</span><input data-f="shift_rpm" type="number" min="3000" max="9000" step="100" value="${esc(v.shift_rpm || '6500')}"></div>
      <p><button class="primary" data-save="cockpit_timers">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="cockpit_timers">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'carlook_setup') {                              // v109 public: the S6 Customize Car in Setup MMI
    const c = find('carlook_setup'), v = (c && c.inputs) || {};
    const o = (f, lbl) => `<span>${lbl}</span><select data-f="${f}"><option value="1" ${v[f] !== '0' ? 'selected' : ''}>In the menu</option><option value="0" ${v[f] === '0' ? 'selected' : ''}>Left out</option></select>`;
    return `<div class="form-grid">${o('model', 'Car model (the other 3D cars of the firmware)')}${o('paint', 'Paint (9 Audi colours)')}${o('rims', 'Rims (the other cars\' wheels, 20-spoke; SF10 with the RS 7 opt-in)')}${o('rim_finish', 'Rim finish (9 finishes; SF10 Grey with SF10)')}${o('caliper', 'Brake calipers (7 colours)')}${o('brake_disc', 'Brake discs (3 finishes)')}${o('grille', 'Grille (5 colours)')}${o('trim', 'Exterior trim, RS 7 body (7 finishes)')}${o('interior', 'Interior (7 colours)')}${o('angle', 'Car angle (-8..+45 deg, every car)')}</div>
      <p class="hint">Every group also has "Factory" (and "As exported" when Edit the car changed it). In Car model the
      Factory row names the model your car shows from the factory. A stock RS 7 shows the A7 model, so its menu reads
      "A7 Sportback (Factory)" with "RS 7 Sportback" as a choice (with the RealSlow.7 body opt-in, that choice is "RealSlow.7 RS 7 body"). A choice is written on the car;
      restart the MMI (the menu's last line, press twice) to see it. Car model is left out on the A6 allroad (its drive select
      scene has its own copy of the body, nothing to point at another car). The groups are the car panel's own choices, so a look
      exported from Edit the car shows by name. The RealSlow.7 body is not a menu line: its 141 KB of mesh bytes do not fit the
      menu file (256 KB limit); it stays an Edit the car option.</p>
      <p><button class="primary" data-save="carlook_setup">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="carlook_setup">Remove</button>' : ''}</p>`;
  }
  if (m.id === 'cluster_screen') {                             // 2026-12-12: one mod for everything on the cluster screen
    const c = find('cluster_screen'), v = (c && c.inputs) || {};
    const o = (val, sel, lbl) => `<option value="${val}" ${val === sel ? 'selected' : ''}>${lbl}</option>`;
    const cb = (f, lbl, dflt) => `<label><input type="checkbox" data-f="${f}" ${(v[f] ?? dflt) === '1' ? 'checked' : ''}> ${lbl}</label>`;
    return `<p class="hint">What the virtual cockpit's NAV/map window can show. Switch between them on the car from the DS1 page or a button action.</p>
      <div class="form-grid"><span>Shows</span><div>${cb('ds1', 'DS1 gauges (+ launch timer, Timers, Dyno)', '1')}<br>
        ${cb('phone', 'Apple CarPlay / Android Auto map', '0')}<br>${cb('camera', 'Rear camera', '0')}</div>
      <span>Starts with</span><select data-f="default">${o('auto', v.default || 'auto', 'Automatic (phone map when connected, else DS1)')}${o('phone', v.default, 'Phone map')}${o('ds1', v.default, 'DS1 gauges')}${o('stock', v.default, 'Stock (navigation map)')}</select>
      <span>DS1 first screen</span><select data-f="screen">${o('gauges', v.screen || 'gauges', 'Gauges')}${o('timers', v.screen, 'Timers')}${o('dyno', v.screen, 'Dyno')}</select>
      <span>Launch timer takes over</span><select data-f="launch_hud">${o('1', v.launch_hud || '1', 'On')}${o('0', v.launch_hud, 'Off')}</select>
      <span>Shift light rpm</span><input data-f="shift_rpm" type="number" min="3000" max="9000" step="100" value="${esc(v.shift_rpm || '6500')}"></div>
      <p class="hint">CarPlay / Android Auto map and rear camera are being built: they stay in your plan and go on the card once finished.</p>
      <p><button class="primary" data-save="cluster_screen">${c ? 'Update' : 'Add to plan'}</button> ${c ? '<button data-del="cluster_screen">Remove</button>' : ''}</p>`;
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

const TITLES = { touchpad: 'Touch pad 1-6 remap', star_button: 'Steering wheel star button', ds1_app: 'DS1 app', cockpit: 'Cockpit gauges', rsmode_name: 'RS Mode name', startup: 'Startup screen',
  ds1_units: 'DS1 units', cockpit_timers: 'Cockpit launch timer + Timers / Dyno screens', carlook_setup: 'Customize Car menu (Setup MMI)', cluster_screen: 'Cluster screen' };   // v109

function wire() {
  host.querySelectorAll('[data-goto]').forEach((b) => { b.onclick = () => {
    ctx.emit('goto', { tab: b.dataset.goto === 'startup' ? 'startup' : 'edit' });
    if (b.dataset.goto === 'car') { const d = document.getElementById('car-details'); if (d) { d.open = true; d.scrollIntoView(); } }
  }; });
  host.querySelectorAll('[data-del]').forEach((b) => { b.onclick = async () => { const c = find(b.dataset.del); if (c) await ctx.removeChange(c.id); ctx.toast('Removed from the plan'); }; });
  host.querySelectorAll('[data-save]').forEach((b) => { b.onclick = async () => {
    const id = b.dataset.save, cardEl = b.closest('.card'), inputs = { key: id };
    cardEl.querySelectorAll('[data-f]').forEach((el) => { inputs[el.dataset.f] = el.type === 'checkbox' ? (el.checked ? '1' : '0') : el.value; });
    let title = TITLES[id];
    if (id === 'rsmode_name') {
      const name = (inputs.name || '').trim(); if (!name) return;
      inputs.texts = Object.fromEntries([...RSMODE_TEXTS.map((t) => [t, name]), [RSMODE_SET, `Set ${name}`]]);
      title = `Drive select 'Individual' -> '${name}'`;
    }
    if (id === 'touchpad') title += ': ' + [1, 2, 3, 4, 5, 6].map((n) => `${n}=${inputs['field' + n]}`).join(' ');
    if (id === 'star_button') title += `: ${inputs.press ? 'press=' + inputs.press + ', ' : ''}hold=${inputs.hold}`;
    if (id === 'ds1_app') title += ` (${inputs.launch === 'button' ? 'bottom-left button' : 'MENU tile'})`;
    if (id === 'ds1_units') title += `: ${inputs.units === 'metric' ? 'metric' : 'US'}`;
    if (id === 'cockpit_timers') title += ` (first screen ${inputs.screen})`;
    if (id === 'cluster_screen') title += ': ' + ([['ds1', 'DS1 gauges'], ['phone', 'CarPlay/AA map'], ['camera', 'rear camera']].filter(([k]) => inputs[k] === '1').map(([, n]) => n).join(', ') || 'nothing') + `, starts with ${inputs.default}`;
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
