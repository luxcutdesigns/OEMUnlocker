// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// App shell: splash, setup wizard, tabs, and the mount points of the parts.
//   Emulator  web/js/emu/emulator.js   export async function mount(host, ctx)   (+ edit mode: web/js/emu/edit.js)
//   Car       web/js/car/car_panel.js  export async function mount(host, ctx)
//   Pages     mods.js, startup/editor.js, export.js, patchers.js, about.js  (each: export function mount(host, ctx))
//   Cockpit   cockpit/designer.js (Cockpit tab: the website gauge + cockpit designer) + cockpit/preview.js (emulator cockpit)
// ctx = the state module (S, on, emit, api, addChange, upsertChange, vuUrl, hwBadge, ...).
import * as ctx from './state.js';
import { S, api, emit, on } from './state.js';
import { openWizard } from './wizard.js';

const $ = (id) => document.getElementById(id);
const PANES = { emulator: '', edit: '', mods: 'side-wide', startup: 'side-full', cockpit: 'side-full', export: 'side-wide', patchers: 'side-full', setup: 'side-full', about: 'side-full' };

function setTab(tab) {
  S.tab = tab;
  document.querySelectorAll('#tabs button').forEach((b) => b.classList.toggle('on', b.dataset.tab === tab));
  document.querySelectorAll('.pane').forEach((p) => p.classList.toggle('on', p.dataset.pane === tab));
  document.body.classList.remove('side-wide', 'side-full');
  if (PANES[tab]) document.body.classList.add(PANES[tab]);
  const edit = tab === 'edit';
  if (edit !== S.editMode) { S.editMode = edit; document.body.classList.toggle('edit-mode', edit); emit('editmode', edit); }
  emit('tab', tab);
}

async function mountPart(path, host, label) {
  try {
    const m = await import(path);
    await m.mount(host, ctx);
  } catch (e) {
    console.error(label, e);
    host.innerHTML = `<div class="placeholder">${label} failed to load: ${ctx.esc(e.message)}</div>`;
  }
}

let toastT = null;
on('toast', (t) => { const el = $('toast'); el.textContent = t; el.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('on'), 2600); });
on('goto', (g) => setTab(g.tab));
on('profile', (p) => {
  const style = p.body_style && p.body_style !== 'allroad' ? ` ${p.body_style}` : '';
  $('car-btn').textContent = `${p.model || '?'}${style} ${p.year || ''}${p.body ? ` (${p.body})` : ''} · ${p.train.replace('MHI2_', '')}`;
  $('car-btn').title = `${p.vin} - click to switch car or edit its setup`;
});
on('changes', ({ changes }) => {
  const n = changes.filter((c) => c.checked && !c.excluded).length;
  $('export-count').textContent = n ? String(n) : '';
  drawCarPane();
  clearTimeout(extractT); extractT = setTimeout(watchExtract, 400);   // a new plan = a new virtual unit
});
// Emulator tab side pane: this car and what the preview contains right now
function drawCarPane() {
  const p = S.profile; if (!p) return;
  const yes = (b) => (b ? 'yes' : 'no'), esc = ctx.esc;
  const active = S.changes.filter((c) => c.checked && !c.excluded);
  $('pane-emulator').innerHTML = `<h2>${esc(p.model)} ${esc(p.body_style && p.body_style !== 'allroad' ? p.body_style : '')} ${esc(p.year || '')} <span class="hint">${esc(p.body || '')}</span></h2>
    <div class="form-grid"><span>MMI version</span><span>${esc(p.train)}</span>
      <span>Audi connect</span><span>${yes(p.audi_connect)}</span><span>Smartphone interface</span><span>${yes(p.smartphone_interface)}</span>
      <span>Head-up display</span><span>${yes(p.hud)}</span><span>Heated wheel</span><span>${yes(p.heated_wheel)}</span>
      <span>Air suspension</span><span>${yes(p.air_suspension)}</span><span>Auxiliary heating</span><span>${yes(p.aux_heating)}</span></div>
    <p><button id="pe-edit">Change car setup</button></p>
    <h3>In the preview (${active.length})</h3>
    ${active.length ? active.map((c) => `<div class="chg" style="grid-template-columns:1fr auto"><span class="t">${esc(c.title)}</span>${ctx.hwBadge(c.hw)}</div>`).join('')
      : '<p class="hint">Stock unit: no changes checked. Use "Edit this page" or Available mods.</p>'}
    <h3>Keys</h3><p class="hint">Arrows = turn the knob, Enter = press, Backspace = back, M = MENU, C = CAR.</p>`;
  $('pe-edit').onclick = () => editSetup();
}
// stock-screen extraction progress (firmware extraction ~7 min per train, then the car's coding): footer line;
// when it finishes the emulator reloads from the new data
let extractT = null;
async function watchExtract() {
  clearTimeout(extractT);
  if (!S.profile) return;
  const v = await api(`/api/vu?vin=${encodeURIComponent(S.profile.vin)}`).catch(() => null);
  if (!v) return;
  const el = $('foot-status');
  if (v.busy) {
    el.textContent = `${v.substitute_note || 'Working'}: ${v.progress || 'starting'}`;
    el.dataset.busy = '1';
    extractT = setTimeout(watchExtract, 5000);
  } else {
    const was = el.dataset.busy; delete el.dataset.busy;
    el.textContent = v.state === 'ready' ? `Emulator = this plan installed on a virtual ${v.train} unit` : (v.substitute_note || '');
    if (was || S.vuState !== v.state) { S.vuState = v.state; await ctx.loadChanges(true); }   // emulator reloads
  }
}
on('profile', () => watchExtract());
// preview build progress: every second while a build runs (step n of 5, time left), then the emulator reloads
let progT = null, progBusy = false;
async function pollProgress() {
  clearTimeout(progT);
  if (!S.profile) return;
  const vin = S.profile.vin;
  const p = await api(`/api/vu/progress?vin=${encodeURIComponent(vin)}`).catch((e) => ({ state: 'failed', error: e.message }));
  if (!S.profile || S.profile.vin !== vin) return;
  emit('vuprogress', p);
  const ind = $('vu-ind');
  const running = p.state === 'running';
  if (running) {
    ind.hidden = false; ind.classList.remove('err');
    ind.querySelector('i').style.width = `${p.percent ?? 5}%`;
    ind.querySelector('span').textContent = p.n ? `Preview ${p.n}/${p.of} · ${p.remaining_text || ''} left` : 'Preview: working…';
    ind.title = `${p.name || ''} (${p.percent ?? '?'}%)`;
    progBusy = true;
    progT = setTimeout(pollProgress, 1000);
  } else if (p.state === 'failed') {
    ind.hidden = false; ind.classList.add('err');
    ind.querySelector('span').textContent = 'Preview build failed';
    ind.title = `${p.error || ''} ${p.detail || ''}`;
    if (progBusy) { progBusy = false; watchExtract(); }
  } else {
    ind.hidden = true;
    if (progBusy) { progBusy = false; watchExtract(); }   // done: reload the emulator from the new unit now
  }
}
on('profile', () => { clearTimeout(progT); progT = setTimeout(pollProgress, 300); });
on('changes', () => { clearTimeout(progT); progT = setTimeout(pollProgress, 700); });
async function editSetup() {
  const { openWizard: _ow } = await import('./wizard.js');
  _ow({ allowClose: true, edit: S.profile });
}

async function start() {
  S.info = await api('/api/info');
  const t = S.info.teams, missing = [];
  if (!t.hardware_status) missing.push('hardware status (fallback)');
  if (!t.builder) missing.push('card builder');
  if (!t.virtual_installer) missing.push('virtual installer (preview shows the stock unit)');
  if (!t.config_formats) missing.push('unit config formats (provisional)');
  $('foot-status').textContent = `v${S.info.version} · ` + (missing.length ? `stubbed: ${missing.join(', ')}` : 'all parts present');
  $('foot-status').title = JSON.stringify(t, null, 1);

  document.querySelectorAll('#tabs button').forEach((b) => { b.onclick = () => setTab(b.dataset.tab); });
  $('edit-this').onclick = () => setTab('edit');
  $('car-btn').onclick = () => openWizard({ allowClose: !!S.profile });

  // the parts mount once; they react to 'profile' / 'changes' / 'editmode'
  await Promise.all([
    mountPart('./mods.js', $('pane-mods'), 'Available mods'),
    mountPart('./startup/editor.js', $('pane-startup'), 'Startup editor'),
    mountPart('./cockpit/designer.js', $('pane-cockpit'), 'Cockpit designer'),
    mountPart('./export.js', $('pane-export'), 'Export'),
    mountPart('./patchers.js', $('pane-patchers'), 'Patchers'),
    mountPart('./about.js', $('pane-about'), 'About'),
    mountPart('./setup.js', $('pane-setup'), 'Setup'),
  ]);
  mountPart('./emu/emulator.js', $('emu-host'), 'Emulator');
  mountPart('./car/car_panel.js', $('car-host'), 'Car editor');
  mountPart('./cockpit/preview.js', $('ck-host'), 'Cockpit preview');
  setTab('emulator');

  if (new URLSearchParams(location.search).has('nosplash')) $('splash').remove();   // headless preview shots
  else setTimeout(() => $('splash').classList.add('gone'), 1400);
  const last = new URLSearchParams(location.search).get('vin') || localStorage.getItem('oemu_last_vin');   // ?vin= opens that profile
  const profiles = await api('/api/profiles');
  // first run on this PC: no firmware of the user's own yet -> the Setup tab (check + "Add my firmware") first
  if (!S.info.trains.some((t) => t.firmware)) {
    setTab('setup');
    $('foot-status').textContent = 'First start: add your own MMI firmware in Setup, then set up your car (car button, top left).';
    return;
  }
  if (last && profiles.some((p) => p.vin === last)) await ctx.openProfile(last);
  else setTimeout(() => openWizard({ allowClose: false }), 1500);
}
start().catch((e) => { document.body.insertAdjacentHTML('beforeend', `<div class="badbox" style="position:fixed;top:70px;left:20px">Start failed: ${ctx.esc(e.message)}</div>`); });
