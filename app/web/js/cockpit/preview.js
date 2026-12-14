// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Emulator tab: virtual cockpit preview = the C7 / C7.5 cluster's wide display with the DS1 cockpit gauges (on the car
// they show on the cluster's NAV / map tab). Drawn by the website designer's own renderer (port of Ds1CockpitArt.java,
// generated into /cockpit_designer/cockpit_render.js by tools/build_cockpit_designer.py) with SIMULATED values from the
// app server (/data = lib/ds1sim.py), 5 pictures per second like the car's cockpit.conf FPS=5.
// Layout: the designer's unsaved state while the Cockpit tab has it open, else the design saved with the car (change
// kind gauge_design), else the built-in default layout. Live only when the car's plan has the DS1 app + cockpit gauges.
import { CockpitView, cockpitFrom, freshCockpit } from '../../cockpit_designer/cockpit_render.js';

let host, ctx, view = null, timer = null, live = null, cockpitOn = true, lastCkPoll = 0, ckScreen = 'gauges';
const W = 800, H = 480;
const CSS = `
#ck-host { flex: 0 0 auto; margin-top: 8px; }
#emu-col:has(#ck-host:not([hidden])) #emu-host { flex: 0 0 auto; }   /* the MMI keeps its size; the column scrolls */
#ck-host[hidden] { display: none; }
.ckp { background: #11141b; border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; }
.ckp > summary { display: flex; gap: 10px; align-items: center; padding: 0; font-weight: 600; }
.ckp .sim { color: #f3c056; font-size: 11.5px; font-weight: 400; border: 1px solid #7a6326; border-radius: 9px; padding: 0 7px; }
.ckp .why { font-weight: 400; }
.ckp-body { display: flex; gap: 14px; align-items: flex-start; margin-top: 8px; flex-wrap: wrap; }
.ckp-scr { position: relative; overflow: hidden; border-radius: 10px; background: #000; box-shadow: 0 0 0 6px #1b1e24, 0 0 0 7px #2c313b; }
.ckp-scr canvas { position: absolute; left: 0; top: 0; transform-origin: 0 0; }
.ckp-scr .off { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; text-align: center;
  background: rgba(0,0,0,.72); color: #cfd3da; font-size: 13px; padding: 10px; }
.ckp-info { flex: 1; min-width: 180px; font-size: 12.5px; }
.ckp-info p { margin: 0 0 6px; }
`;

export function mount(h, c) {
  host = h; ctx = c;
  if (!document.getElementById('ckp-css')) document.head.insertAdjacentHTML('beforeend', `<style id="ckp-css">${CSS}</style>`);
  ctx.on('tab', draw); ctx.on('profile', draw); ctx.on('changes', draw);
  ctx.on('cockpit-design', (d) => { live = d; draw(); });
  draw();
}

const active = () => (ctx.S.changes || []).filter((x) => x.checked && !x.excluded);
const hasKind = (list, k) => list.some((x) => x.kind === k);
function savedDesign() {
  const s = (ctx.S.changes || []).find((x) => x.kind === 'gauge_design' && x.inputs && x.inputs.key === 'gauge-design');
  return s && s.checked ? s : null;
}
function source() {
  const s = savedDesign();
  if (live && !live.saved) return { text: live.text, what: live.text ? 'the Cockpit tab\'s unsaved design' : 'default layout (the Cockpit tab\'s unsaved design has no cockpit)' };
  if (s && s.inputs.cockpit) return { text: s.inputs.cockpit, what: 'the design saved with this car' };
  return { text: '', what: s ? 'default layout (the saved design has no cockpit)' : 'default layout (no design saved: Cockpit tab)' };
}

function draw() {
  const show = ctx.S.tab === 'emulator' && !!ctx.S.profile;
  host.hidden = !show;
  clearTimeout(timer);
  if (!show) return;
  const a = active(), ds1 = hasKind(a, 'ds1_app'), ck = hasKind(a, 'cockpit'), on = ds1 && ck;
  const src = source();
  const why = on ? '' : !ds1 && !ck ? 'not in this car\'s plan: add the DS1 app and Cockpit gauges (Available mods)'
    : !ds1 ? 'Cockpit gauges need the DS1 app in the same update (Available mods)' : 'Cockpit gauges are not in this car\'s plan (Available mods)';
  const open = host.querySelector('details') ? host.querySelector('details').open : true;
  host.innerHTML = `<details class="ckp" ${open ? 'open' : ''}><summary>Virtual cockpit (cluster)
      ${on ? '<span class="sim" title="Values from the app server (lib/ds1sim.py); no DS1 on a PC">simulated data</span>'
        : `<span class="why hint">${ctx.esc(why)}</span>`}</summary>
    <div class="ckp-body"><div class="ckp-scr" id="ckp-scr"></div>
      <div class="ckp-info">
        <p><b>DS1 cockpit gauges</b> on the cluster's NAV / map tab (needs the virtual cockpit with map coded in the cluster).</p>
        <p class="hint">Layout: ${ctx.esc(src.what)}. Drawn with the website designer's renderer (port of the car's Ds1CockpitArt);
          black = the usable part of the display between the rev counter and the speedometer.</p>
        ${on ? '<p class="hint" id="ckp-st"></p>' : '<p><button id="ckp-mods">Available mods</button></p>'}
        <p><button id="ckp-design">Design the cockpit</button></p>
      </div></div></details>`;
  const scr = host.querySelector('#ckp-scr');
  const w = Math.max(280, Math.min(560, (host.clientWidth || 600) - 260)), k = w / W;
  scr.style.width = `${w}px`; scr.style.height = `${Math.round(H * k)}px`;
  view = new CockpitView(scr);
  view.cv.style.transform = `scale(${k})`;
  let layout;
  try { layout = src.text ? cockpitFrom(src.text) : freshCockpit(); } catch (e) { layout = freshCockpit(); }
  host.querySelector('#ckp-design').onclick = () => ctx.emit('goto', { tab: 'cockpit' });
  const mods = host.querySelector('#ckp-mods'); if (mods) mods.onclick = () => ctx.emit('goto', { tab: 'mods' });
  if (!on) {                                                      // a still picture, clearly marked as not on this car
    view.draw(layout, still(), Date.now(), '', true, 0);
    scr.insertAdjacentHTML('beforeend', `<div class="off">Not on this car's update<br>${ctx.esc(why)}</div>`);
    return;
  }
  const tick = async () => {
    if (!host.isConnected || host.hidden || !scr.isConnected) return;
    let v = null;
    try {
      const d = await ctx.api('/data');
      v = toUs(d.v || {}, d.metric);
      if (Date.now() - lastCkPoll > 2000) {                       // the DS1 page's cockpit switch / screen (simulated)
        lastCkPoll = Date.now();
        const c = await ctx.api('/cockpit').catch(() => null);
        if (c) { cockpitOn = c.on !== false; ckScreen = c.screen || 'gauges'; }
      }
    } catch (e) { v = null; }
    if (!scr.isConnected) return;
    view.draw(layout, v || still(), Date.now(), '', true, 0);
    const st = host.querySelector('#ckp-st');
    if (st) st.textContent = !v ? 'No simulated data (server not answering /data).'
      : !cockpitOn ? 'Cockpit switched OFF on the DS1 page (simulated switch); the car would show the stock NAV map.'
      : ckScreen !== 'gauges' ? `DS1 page cockpit screen: ${ckScreen} (this preview draws the gauges screen).`
      : 'Cockpit on (simulated DS1 page switch), 5 pictures per second as on the car.';
    timer = setTimeout(tick, 200);
  };
  tick();
}

// fixed mid-pull values for the still picture
function still() {
  return { boost: 14, tgt: 16, hp: 420, tq: 470, rpm: 5200, spd: 72, lod: 140, thr: 80, ped: 80, lam: 0.86, iat: 96, cool: 194, oil: 228,
    gol: 180, eth: 31, ign: 9, wgd: 60, hpf: 15, lpf: 6, gs: 0.4, lat: 0.3, lon: 0.25, knk: 0, egt1: 1400, egt2: 1390, maf: 220 };
}
// the renderer's ranges are US units (as the designer): metric /data values back to psi / F / mph / hp / lb-ft / gal
function toUs(v, metric) {
  if (!metric) return v;
  const o = { ...v }, psi = (x) => x * 14.5038, f = (x) => x * 1.8 + 32;
  for (const k of ['boost', 'tgt', 'ptb']) if (typeof o[k] === 'number') o[k] = psi(o[k]);
  for (const k of ['iat', 'cool', 'oil', 'gol', 'egt1', 'egt2', 'ftmp', 'amb']) if (typeof o[k] === 'number') o[k] = f(o[k]);
  for (const k of ['spd', 'slip']) if (typeof o[k] === 'number') o[k] = o[k] / 1.609344;
  if (typeof o.hp === 'number') o.hp /= 0.7457;
  if (typeof o.tq === 'number') o.tq /= 1.3558;
  if (typeof o.fuel === 'number') o.fuel *= 0.264172;
  return o;
}
