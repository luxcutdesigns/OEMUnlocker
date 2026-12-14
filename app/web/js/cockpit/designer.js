// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Cockpit tab: the website's gauge + virtual cockpit designer (website/oemunlocker-gauges.liquid), built into the app
// by tools/build_cockpit_designer.py as /cockpit_designer/designer.html (community gallery / submit removed) and shown
// in a same-origin iframe. Its app hook (window.OEMG_APP) gives the design and the SD-card files.
// "Save to this car" stores ONE change (kind "gauge_design", inputs.key "gauge-design") with the profile:
//   inputs.design  = the designer's design JSON (designer_backup.json, v2)   inputs.options = preset slots, cockpit name
//   inputs.files   = [{path, text}] exactly the files the designer's "Download for SD card (.zip)" writes
//   inputs.cockpit = the cockpit layout text ('' when the design has no cockpit)
// The planner turns it into plan kind card_file: the export card carries the files at the paths the DS1 page reads
// (installer PLAN_OPS.md section 14; needs the DS1 app in the same update); the emulator's
// cockpit preview (cockpit/preview.js) draws inputs.cockpit, or the designer's unsaved state while it is open.
const KEY = 'gauge-design';
let host, ctx, frame = null, A = null, loadedFor = null, savedSig = '', pollT = null, lastCk = null;

const CSS = `
#pane-cockpit.on { display: flex; flex-direction: column; height: 100%; box-sizing: border-box; padding: 10px 14px; }
.ckd-bar { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 6px; }
.ckd-bar h2 { margin: 0; }
.ckd-state { font-size: 12.5px; padding: 2px 8px; border-radius: 10px; border: 1px solid var(--line); color: var(--dim); }
.ckd-state.ok { color: #6fdc8c; border-color: #2f6b45; } .ckd-state.dirty { color: #f3c056; border-color: #7a6326; }
.ckd-bar .sp { flex: 1; }
.ckd-frame { flex: 1; min-height: 400px; width: 100%; border: 1px solid var(--line); border-radius: 8px; background: #0b0c0e; }
`;

export function mount(h, c) {
  host = h; ctx = c;
  if (!document.getElementById('ckd-css')) document.head.insertAdjacentHTML('beforeend', `<style id="ckd-css">${CSS}</style>`);
  host.innerHTML = `<div class="ckd-bar">
      <h2>Gauges &amp; virtual cockpit designer</h2>
      <span class="ckd-state" id="ckd-state">Open a car first</span>
      <span class="sp"></span>
      <button id="ckd-save" class="primary" disabled title="Store this design with the car profile (Export lists it)">Save to this car</button>
      <button id="ckd-revert" disabled title="Load the design saved with this car again">Reload saved</button>
      <button id="ckd-remove" disabled title="Remove the saved design from this car">Remove from car</button>
    </div>
    <p class="hint" style="margin:0 0 8px">The same designer as the website gauge page (gauge styles, the two Dyno Spectrum screens, and the
      virtual cockpit = the DS1 picture in the cluster's NAV window). A design saved with the car goes onto the exported update card
      (with the DS1 app) as the files the DS1 page reads from the card in either SD slot (<code>DS1_presets/</code>,
      <code>OEMUnlocker/gauge_styles/</code>); leave that card in the car, or copy them to your logging card
      (<b>Download for SD card (.zip)</b> in the designer). The Emulator tab previews the cockpit layout.</p>
    <iframe class="ckd-frame" id="ckd-frame" title="Gauge and cockpit designer"></iframe>`;
  frame = host.querySelector('#ckd-frame');
  frame.addEventListener('load', () => {
    try { A = frame.contentWindow.OEMG_APP || null; } catch (e) { A = null; }
    if (!A) { setState('Designer failed to load (rebuild: py -3 tools/build_cockpit_designer.py)', ''); return; }
    loadedFor = null; syncFromProfile();
  });
  host.querySelector('#ckd-save').onclick = save;
  host.querySelector('#ckd-revert').onclick = () => { loadedFor = null; syncFromProfile(true); };
  host.querySelector('#ckd-remove').onclick = remove;
  ctx.on('tab', (t) => {
    if (t === 'cockpit' && !frame.src) frame.src = '/cockpit_designer/designer.html';   // loaded on first visit
    clearTimeout(pollT); if (t === 'cockpit') poll();
  });
  ctx.on('profile', () => { loadedFor = null; syncFromProfile(); });
  ctx.on('changes', () => { if (A) { refreshSig(); syncButtons(); } });
}

const saved = () => (ctx.S.changes || []).find((x) => x.kind === 'gauge_design' && x.inputs && x.inputs.key === KEY) || null;
const sigOf = (design, options) => JSON.stringify([design || null, options || null]);
function refreshSig() { const s = saved(); savedSig = s ? sigOf(s.inputs.design, s.inputs.options) : ''; }

function setState(t, cls) { const e = host.querySelector('#ckd-state'); e.textContent = t; e.className = 'ckd-state' + (cls ? ' ' + cls : ''); }
function syncButtons() {
  const p = !!ctx.S.profile, s = saved();
  host.querySelector('#ckd-save').disabled = !(p && A);
  host.querySelector('#ckd-revert').disabled = !(p && A && s);
  host.querySelector('#ckd-remove').disabled = !(p && s);
}

// put the car's saved design into the designer (once per profile, or on "Reload saved")
function syncFromProfile(force) {
  syncButtons();
  if (!A || !ctx.S.profile) return;
  const vin = ctx.S.profile.vin;
  if (loadedFor === vin && !force) return;
  loadedFor = vin;
  const s = saved();
  if (s && s.inputs && s.inputs.design) {
    if (!A.load(s.inputs.design)) ctx.toast('The saved design could not be opened');
    A.setOptions(s.inputs.options);
  } else A.reset();
  refreshSig(); check();
}

function check() {
  if (!A) return;
  let sig = '';
  try { sig = sigOf(A.design(), A.options()); } catch (e) { return; }
  if (!ctx.S.profile) setState('Open a car first', '');
  else if (!savedSig) setState('Not saved with this car', '');
  else setState(sig === savedSig ? 'Saved with this car' : 'Unsaved changes', sig === savedSig ? 'ok' : 'dirty');
  const ck = A.cockpitText(), key = (sig === savedSig ? 'S' : 'U') + ck;   // live cockpit -> the emulator preview
  if (key !== lastCk) { lastCk = key; ctx.emit('cockpit-design', { text: ck, saved: sig === savedSig }); }
}
function poll() { check(); pollT = setTimeout(poll, 1200); }

async function save() {
  if (!A || !ctx.S.profile) return;
  const design = A.design(), options = A.options(), ck = A.cockpitText();
  const files = A.files().map((f) => ({ path: f.name, text: f.data }));
  const title = `Gauge screens${ck ? ' + virtual cockpit' : ''} (style "${A.lookName()}"${ck ? `, cockpit "${options.ckName || 'My cockpit'}"` : ''})`;
  try {
    await ctx.upsertChange({ kind: 'gauge_design', mod: 'gauge_design', title,
      inputs: { key: KEY, design, options, files, cockpit: ck, source: 'website/oemunlocker-gauges.liquid' } });
    refreshSig(); check(); syncButtons();
    ctx.toast('Design saved with this car: the next Export puts its files on the update card');
  } catch (e) { ctx.toast('Not saved: ' + e.message); }
}
async function remove() {
  const s = saved(); if (!s) return;
  if (!confirm('Remove the saved gauge / cockpit design from this car? (The designer keeps what is on screen.)')) return;
  await ctx.removeChange(s.id);
  refreshSig(); check(); syncButtons();
}
