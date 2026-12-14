// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Emulator of the Audi C7 / C7.5 MIB2 High MMI (800x480) for the open car profile.
// Everything on the screen comes from the VIRTUAL UNIT (/vu/<car>/fw|hmi|cfg, made from the build plan): firmware
// state machines, screens, texts and pictures (fw_mmi.js), the MENU wizard layouts (menu_layouts.js), and the config
// files OUR runtime reads (config.js, unit/CONFIG_FORMATS.md v1). No hand-made screens: what needs live data says so.
// Every modded element carries the hardware status of its change; broken ones behave as on the car or are flagged red.
import { createFw, W, H, txt, FONT } from './fw_mmi.js';
import { loadLayouts, loadWizardLayouts, buildMenu, codingFromProfile } from './menu_layouts.js';
import { loadConfig, effectiveAction, actionName, ACTION_IDS, MARK } from './config.js';
import { mountEdit } from './edit.js';
import { mountInstallCheck } from './install_check.js';

const HERE = new URL('.', import.meta.url).href;
// Named firmware entry states. The System key dispatcher's own transitions run through "Initializing <app>..." states
// whose guards need live data (no app is ready in the emulator), so the keys open the apps' named entry states
// (as the old sandbox did; same state machines and screens).
const ENTRY = { MENU: 'MAIN_APPLICATION_WIZARD', NAV: 'NAV_MAP_MENU', TEL: 'TEL_MENU_MAIN', RADIO: 'TUN_SELECT',
  MEDIA: 'DATA_CENTER_NOWPLAYING_COM', CAR_MAIN: 'CAR_MAIN', SETUP: 'SETUP_MMI_COMP' };
const TILE_ENTRY = { car: 'CAR_MAIN', tel: 'TEL_MENU_MAIN', online: 'ONLINE', nav: 'NAV_MAP_MENU', media: 'DATA_CENTER_NOWPLAYING_COM',
  tuner: 'TUN_SELECT', tone: 'TONE_HOME_MAIN', smartphone: 'TerminalModeJump', info: 'INFO_MAIN_MENU' };
const DRIVE_SELECT_BAG = 'charismaMain3D';          // car screen of Audi drive select (CAR key on the C7)
const POP_BOX = [0, 369, 400, 76];                 // the runtime's popup box (Ds1Popup.BOX in the Java; audit D28), 2 s
const MODES = ['efficiency', 'comfort', 'auto', 'dynamic', 'individual'];
const DS1_LAUNCH = 'DS1';                          // Ds1Menu.LAUNCH_LABEL (the launch corner key's label on the car)
// the MENU wizard's ellipse = picture 8242 (684x224) in the WizardWidget3D rect 58,132 (System screen 1)
const MENU_RING = { cx: 400, cy: 243.5, rx: 340, ry: 110, thin: 1.2, thick: 4 };
// the drive select ring of the 3D car scene in screen space (fitted to the car photo, old sandbox hmi.js RING)
const DS_RING = { cx: 400, cy: 300, rx: 388, ry: 75, thin: 1.5, thick: 2.5 };
const BAD = new Set(['BROKEN_ON_CAR', 'NOT_POSSIBLE']);
const SVGNS = 'http://www.w3.org/2000/svg';

export async function mount(host, ctx) {
  const { S, on, esc, hwBadge } = ctx;
  if (!document.querySelector('link[data-emu-css]')) {
    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = HERE + 'emu.css'; l.dataset.emuCss = MARK; document.head.appendChild(l);
  }
  host.innerHTML = `
  <div class="emu">
    <div class="emu-warn" hidden></div>
    <div class="emu-prog" hidden><div class="emu-prog-head"><b class="emu-prog-step"></b><span class="emu-prog-time"></span></div>
      <div class="emu-prog-bar"><i></i></div><div class="emu-prog-detail hint"></div></div>
    <div class="emu-frame"><canvas width="${W}" height="${H}"></canvas><div class="emu-ds1" hidden><iframe title="Dyno Spectrum (latest DS1 page v109, simulated live data)"></iframe><div class="emu-ds1-tag"></div></div><div class="emu-pop"></div></div>
    <div class="emu-hint"></div>
    <div class="emu-strip"></div>
    <details class="emu-inst" hidden></details>
    <div class="emu-controls">${panelSvg()}
      <div class="emu-side">
        <button class="emu-star" title="Steering wheel star key (★, joker). Press = short press; hold = hold. Key: J">★<small>wheel</small></button>
        <div class="emu-keys hint">Keys: arrows turn · Enter press · Backspace BACK · M menu · C car · N nav · T tel · R radio · E media ·
          Q/W/A/S corner buttons · 1-6 touch pad · J star (hold J = hold)</div>
      </div>
    </div>
  </div>`;
  const $ = (s) => host.querySelector(s);
  const ds1El = $('.emu-ds1'), ds1Frame = ds1El.querySelector('iframe'), ds1Tag = ds1El.querySelector('.emu-ds1-tag');
  // preview build progress (main.js polls /api/vu/progress every second and emits 'vuprogress')
  const progEl = $('.emu-prog');
  on('vuprogress', (p) => {
    if (!p || p.state === 'ready' || p.state === 'idle') { progEl.hidden = true; return; }
    progEl.hidden = false;
    progEl.classList.toggle('err', p.state === 'failed');
    const what = p.kind === 'vu' ? 'Updating the preview' : p.kind === 'stock' ? 'Preparing this MMI version' : 'Applying the car coding';
    if (p.state === 'failed') {
      progEl.querySelector('.emu-prog-step').textContent = `Preview build FAILED${p.n ? ` at step ${p.n} of ${p.of}: ${p.name}` : ''}`;
      progEl.querySelector('.emu-prog-time').textContent = '';
      progEl.querySelector('.emu-prog-bar i').style.width = '100%';
      progEl.querySelector('.emu-prog-detail').textContent = `${p.error || ''}${p.detail ? ' | ' + p.detail : ''}. The emulator shows the STOCK unit; uncheck the last change or check the log in the app cache.`;
      return;
    }
    progEl.querySelector('.emu-prog-step').textContent = p.n ? `${what}: step ${p.n} of ${p.of} - ${p.name}` : `${what}: ${p.name || 'starting'}`;
    progEl.querySelector('.emu-prog-time').textContent = p.remaining != null
      ? `${p.elapsed_text} elapsed · about ${p.remaining_text} left · ${p.percent}%` : 'working…';
    progEl.querySelector('.emu-prog-bar i').style.width = `${p.percent ?? 5}%`;
    progEl.querySelector('.emu-prog-detail').textContent = (p.detail ? `${p.detail} · ` : '') + `estimate: ${p.estimate_from || ''}`;
  });
  const cv = $('canvas'), g = cv.getContext('2d'), popEl = $('.emu-pop'), hintEl = $('.emu-hint'), stripEl = $('.emu-strip'), warnEl = $('.emu-warn');
  const E = { fw: null, layouts: null, cfg: null, stack: [], screen: null, hits: [], hover: null, selected: null, vin: '', seq: 0,
    state: { touchpad: {}, user: {}, toggles: { cockpit: false, logging: false }, mode: null }, renderers: [], pendingPage: null, reg: {} };
  // hardware registry items by id (shared/hardware_status.json via /api/hw): the car-level facts that are not one change
  const regItem = (id) => E.reg[id] || null;
  const regBad = (id) => { const r = regItem(id); return r && BAD.has(r.status) ? r : null; };
  const regWhy = (r) => (r && (r.what_the_car_does || r.note || r.title)) || 'known broken on the car';

  // ------------------------------------------------------------ changes and their hardware status
  const active = () => (S.changes || []).filter((c) => c.checked && !c.excluded && (!c.hw || c.hw.status !== 'SANDBOX_ONLY'));
  const isBad = (c) => !!(c && c.hw && BAD.has(c.hw.status));
  const badWhy = (c) => (c && c.hw && (c.hw.what_happens || c.hw.note || c.hw.why)) || 'known broken on the car';
  function textChange(id) { return active().find((c) => (c.kind === 'text' || c.kind === 'rsmode_name') && c.inputs && c.inputs.text_id === id) || null; }
  function picChange(src, pic) { return active().find((c) => c.kind === 'picture' && c.inputs && (c.inputs.target || 'fw') === src && String(c.inputs.pic) === String(pic)) || null; }
  function pageChange(id) { return active().find((c) => c.kind === 'page_add' && c.inputs && c.inputs.page && c.inputs.page.id === id) || null; }
  function itemChange(pageId, item) {
    return active().find((c) => c.kind === 'button_add' && c.inputs && c.inputs.page === pageId && c.inputs.item &&
      c.inputs.item.label === (item.src ? item.src.label : item.label) && (c.inputs.item.kind || 'action') === item.kind) || null;
  }
  const kindChange = (k) => active().find((c) => c.kind === k) || null;

  // ------------------------------------------------------------ popup / hint
  let popT = null, hintT = null;
  // Our runtime's popup (Ds1Popup: the borrowed Car popup in the small box BOX). mod.touchpad_popup is VERIFIED_ON_CAR
  // (user 2026-12-06 "the pop up is all good"), so it is drawn as the car draws it. bad = our own red error box.
  function popup(t, bad = false) {
    popEl.textContent = t; popEl.classList.toggle('bad', bad); popEl.classList.add('on');
    popEl.title = bad ? '' : 'OEMUnlocker pop-up (touch pad / star key): verified on the car';
    clearTimeout(popT); popT = setTimeout(() => popEl.classList.remove('on'), bad ? 4000 : 2000);
  }
  function hint(t) { hintEl.textContent = t; clearTimeout(hintT); hintT = setTimeout(() => { hintEl.textContent = ''; }, 5000); }
  Object.assign(popEl.style, { left: `${POP_BOX[0] / W * 100}%`, top: `${POP_BOX[1] / H * 100}%`, width: `${POP_BOX[2] / W * 100}%`, height: `${POP_BOX[3] / H * 100}%` });
  new ResizeObserver(() => { const k = cv.clientWidth / W; ds1El.style.transform = `scale(${k})`; popEl.style.fontSize = `${Math.max(9, k * 19)}px`; popEl.style.paddingLeft = `${16 * k}px`; }).observe(cv);

  // ------------------------------------------------------------ navigation
  function go(s) { if (E.screen) E.stack.push(E.screen); setScreen(s); }
  function home(s) { E.stack = []; setScreen(s); }
  function back() {
    if (E.screen && E.screen.back && E.screen.back()) return;
    popScreen();
  }
  function popScreen() { if (E.stack.length) setScreen(E.stack.pop()); }
  async function setScreen(s) {
    if (E.screen && E.screen !== s && E.screen.stop) E.screen.stop();
    E.screen = s; E.hover = null; E.selected = null;
    if (s && s.start) await s.start();
    carView();
    emitEdit();
  }
  function carView() {
    const car = window.__oemuCar, s = E.screen;
    if (car && typeof car.setView === 'function' && s && s.transparent) { try { car.setView(s.view || s.bag || s.kind); } catch (e) { /* car view's own error */ } }
  }

  // ------------------------------------------------------------ screens
  function fwScreen(target, extra = {}) {
    // the Setup MMI family sits in the MENU's frame: its tab is under the "Setup MMI" key (top right)
    if (target === ENTRY.SETUP && !extra.tab) extra = { tab: 'tr', ...extra };
    const s = E.fw.fwApp(target, { onExit: () => popScreen(), inject: setupInject, onScreen: () => { carView(); emitEdit(); }, ...extra });
    return s;
  }
  // Setup MMI main list: OEMUnlocker's own lines, then the pages.json entries, just above the stock version line
  function setupInject(s) {
    if (s.bag !== 'mainSKSetupMain') return [];
    const C = E.cfg, F = C.features, out = [];
    const ds1 = kindChange('ds1_app'), tp = kindChange('touchpad') || kindChange('star_button');
    // Ds1Setup.addLines (unit/.../ds1/Ds1Setup.java): "Dyno Spectrum" (opens the app page) and "Wi-Fi", above the version line
    if (F.DS1_APP) out.push({ text: 'Dyno Spectrum', beforeLast: true, change: ds1, runtime: true, action: () => openDs1() });
    if (F.DS1_APP) out.push({ text: 'Wi-Fi', beforeLast: true, change: ds1, runtime: true, action: () => go(noteScreen('Wi-Fi', ['Joins the DS1 hotspot with the name and password on the card.', 'Networks found and the connection are live data: not emulated.'], ds1, 'Setup MMI')) });
    if (F.TOUCHPAD || F.BUTTONS) out.push({ text: 'Touch pad & buttons', beforeLast: true, change: tp, runtime: true, action: () => go(pageScreen(touchSetupPage(), 'Setup MMI')) });
    // v109 public: car/CarLookSetup.java "Customize Car" (CUSTOMIZE_CAR + CARLOOK_IN_SETUP), groups from carlook_menu.conf
    if (F.CUSTOMIZE_CAR && F.CARLOOK_IN_SETUP) out.push({ text: 'Customize Car', beforeLast: true, change: kindChange('carlook_setup'), runtime: true, action: () => go(pageScreen(carlookSetupPage(), 'Setup MMI')) });
    for (const en of C.pages.entries) {
      const ch = pageChange(en.page);
      out.push({ text: en.label, beforeLast: true, change: ch, entry: en, pageId: en.page, flag: isBad(ch) ? '#e0402a' : null,
        action: () => { if (isBad(ch)) { popup(`Broken on car: ${badWhy(ch)}`, true); return; } go(pageScreen(en.page, 'Setup MMI')); } });
    }
    return out;
  }
  function driveSelectTarget() {
    const t = E.fw.SM.car; if (!t) return null;
    // the car state that shows the drive select screen (found in the firmware data by its screen bag name)
    return E.fw.screens('car').then((sc) => {
      const sid = Object.values(sc).find((x) => (x.bag || '').endsWith(DRIVE_SELECT_BAG));
      if (!sid) return null;
      const i = (t.StateDHSList || []).indexOf(sid.id);
      return i >= 0 ? { app: 'car', id: i + E.fw.MODULE.car * 10000 } : null;
    });
  }

  // MENU: System screen 1 (WizardWidget3D) with the coding's wizard layout
  function menuScreen() {
    let base = null, tiles = [], sel = 0, wizard = {}, title = '', titleId = null, tabHint = null;
    const s = {
      kind: 'menu', bag: 'mainGroupsWizard', transparent: false, softkeys: {}, corner: {},
      get sel() { return sel; },
      async start() {
        base = E.fw.fwApp(ENTRY.MENU, { onLeave: (next) => { go(fwScreen(next, tabHint ? { tab: tabHint } : {})); tabHint = null; return true; }, onExit: () => {} });
        await base.start();
        await s.reload();
      },
      async reload() {
        if (base && base.reload) await base.reload();
        const sc = (await E.fw.screens('system'))[String(base && base.screenId != null ? base.screenId : 1)];
        wizard = {}; title = ''; titleId = null;
        const walk = (n) => {
          if (!n) return;
          const p = n.p || {};
          if (n.t === 'ButtonWidget3D' && p.setWidgetName) wizard[p.setWidgetName] = { textId: p.setTextID ?? p.setTextId ?? null, event: p.setEvent ?? null };
          if (p.setWidgetName === 'title') titleId = p.setTextId ?? p.setLabelId ?? null;
          (n.c || []).forEach(walk);
        };
        if (sc) walk(sc.root);
        title = E.fw.text(titleId);
        // DS1 launch: launch_mode "app" (default since 2026-12-06) = the tile in the Audi connect place, on cars with and
        // without Audi connect; "button" = the bottom-left button (mod.launch_button, broken on car)
        const ds1Tile = E.cfg.features.DS1_APP && E.cfg.ds1.LAUNCH_MODE !== 'button';
        s.noConnect = !(S.profile && S.profile.audi_connect);
        const m = E.layouts ? buildMenu(E.layouts, codingFromProfile(S.profile, ds1Tile), wizard) : { items: [], notes: ['menu_layouts.json missing'] };
        tiles = m.items; s.notes = m.notes; s.layoutFile = m.layout ? m.layout.file : '';
        sel = Math.min(sel, Math.max(0, tiles.length - 1));
        s.softkeys = {}; s.corner = {};
        for (const k of (base && base.keyInfo) || []) if (k.lab) { s.softkeys[k.corner] = k.lab; const f = base.corner[k.corner]; if (f) s.corner[k.corner] = () => { tabHint = k.corner; f(); }; }
        // DS1 app, launch_mode button (default): bottom-left key on the MENU (no tile)
        if (E.cfg.features.DS1_APP && !ds1Tile) {
          s.softkeys.bl = DS1_LAUNCH;
          s.corner.bl = () => { const r = regBad('mod.launch_button'); if (r) hint(`Launch button: BROKEN ON CAR - ${regWhy(r)}`); openDs1(); };
        }
      },
      turn(d) { if (tiles.length) sel = (sel + d + tiles.length) % tiles.length; },
      press() {
        const t = tiles[sel]; if (!t) return;
        if (t.ours) { openDs1(); return; }
        const e = TILE_ENTRY[t.child];
        if (e && E.fw.EXPORTS[e]) go(fwScreen(e)); else hint(`${E.fw.text(t.textId) || t.child}: no entry state in the firmware data`);
      },
      back() { return true; },
      draw(gg, hits) {
        // black screen, the wizard's ring picture (DecoratorWidget "background" 8243) and its focus segment (8242's ellipse)
        gg.fillStyle = '#000'; gg.fillRect(0, 0, W, H);
        if (E.fw.drawImg(gg, hits, 8243, 0, 0, W, H, true, -1)) { gg.save(); gg.globalCompositeOperation = 'lighter'; gg.globalAlpha = 0.5; gg.drawImage(E.fw.pic(8243), 0, 0, W, H); gg.restore(); }
        E.fw.drawText(gg, hits, title, titleId, 400, 33, 26, '#f2f2f2', 'center', 'bold', 0, 'title');
        const ft = tiles[sel];
        // lit segment of the ring at the focused tile (the wlc's highlight angles do not line up with the child order of
        // the extracted arrays, so the angle is taken from the tile's place on the ring; the width is the wlc's)
        if (ft) E.fw.drawRingHighlight(gg, MENU_RING, Math.atan2((ft.iy - MENU_RING.cy) / MENU_RING.ry, (ft.ix - MENU_RING.cx) / MENU_RING.rx) * 180 / Math.PI, ft.hlWidth || 300);
        const labs = [];
        tiles.forEach((t, i) => {
          const f = i === sel, lab = t.ours ? 'Dyno Spectrum' : E.fw.text(t.textId);
          if (t.ours) {                               // the unit's System picture 8702 (normal) / 8704 (selected): our DS mark when the plan puts it there
            if (!E.fw.drawImg(gg, hits, f ? 8704 : 8702, t.ix - 40, t.iy - 33, 80, 66, false, 1)) E.fw.drawImg(gg, hits, `wiz_online_${f ? 'rollover' : 'enabled'}`, t.ix - 40, t.iy - 40, 80, 80, true, 1);
          } else if (t.icon) E.fw.drawImg(gg, hits, `wiz_${t.icon}_${f ? 'rollover' : 'enabled'}`, t.ix - 40, t.iy - 40, 80, 80, true, 1);
          else { gg.strokeStyle = f ? '#fff' : '#9aa3b2'; gg.lineWidth = 2; gg.beginPath(); gg.arc(t.ix, t.iy, 26, 0, Math.PI * 2); gg.stroke(); }
          const extra = { tile: i, index: i, ours: t.ours, why: t.ours ? 'This label is set by the OEMUnlocker runtime (DS1 app, launch mode "app"); it is not a firmware text. The DS logo is System pictures 8702-8704 (shared with Audi connect: BUILT_UNTESTED).' + ' The DS1 app itself works on the car (VERIFIED_ON_CAR).' + (s.noConnect ? ' No Audi connect: on these cars ALL MENU label positions were shifted on the car (BROKEN_ON_CAR); the label fix the card installs (8-place .wlc layout files, added automatically) is BUILT_UNTESTED. The emulator shows the labels where that fix puts them.' : '') : undefined, change: t.ours ? kindChange('ds1_app') : undefined, reg: t.ours ? regItem(s.noConnect ? 'issue.menu_labels_shifted_no_connect' : 'mod.menu_tile_logo') : undefined };
          if (f) labs.push([t, lab, extra]);
          else E.fw.drawText(gg, hits, lab, t.textId, t.lx, t.ly, 21, '#f0f0f0', 'center', 'bold', 0, 'tile', extra);
        });
        for (const [t, lab, extra] of labs) {        // the focused label on top: the wizard's focus box (8229-8231, 8235)
          gg.font = `24px ${FONT}`; const tw = gg.measureText(lab).width;
          E.fw.drawWizardFocus(gg, t.lx, t.ly, tw);
          E.fw.drawText(gg, hits, lab, t.textId, t.lx, t.ly, 24, '#ffffff', 'center', 'normal', 0, 'tile', extra);
        }
        const ours = tiles.find((t) => t.ours);
        if (ours) {                                    // built, not car-tested: amber, never shown as verified
          gg.save(); gg.strokeStyle = '#f3c056'; gg.lineWidth = 2; gg.setLineDash([6, 3]);
          gg.strokeRect(ours.ix - 44, ours.iy - 37, 88, 74);
          txt(gg, 'DS logo: built, untested', ours.ix, ours.iy + 52, 12, '#f3c056', 'center');
          // no Audi connect: the card's label fix (twin .wlc files) moves every label onto the 8-place layout
          // the DS1 app works (verified); what is flagged is only the label POSITIONS of every tile on these cars
          if (s.noConnect) {
            txt(gg, 'No Audi connect: MENU label positions were shifted on the car (all tiles, broken on car).', W / 2, 394, 12, '#ff8a73', 'center');
            txt(gg, 'Label fix on this card (.wlc layouts, added automatically): built, untested. DS1 app: works.', W / 2, 410, 12, '#f3c056', 'center');
          }
          gg.restore();
        }
        for (const k of (base && base.keyInfo) || []) if (k.lab && !(k.corner === 'bl' && s.softkeys.bl === DS1_LAUNCH)) E.fw.drawSoftkey(gg, hits, k.corner, k.lab, k.id);
        if (s.softkeys.bl === DS1_LAUNCH) {
          // Ds1Menu launch button: SoftKeyWidgetD4(16, 373, 208, 44) with 8119 (a stock-looking corner key), label "DS1"
          const ch = kindChange('ds1_app'), r = regBad('mod.launch_button');
          E.fw.drawSoftkey(gg, hits, 'bl', DS1_LAUNCH, null, { why: 'Corner key added by the OEMUnlocker runtime (Ds1Menu, LAUNCH_MODE=button, label "DS1"); not a firmware text.' + (r ? ` BROKEN ON CAR: ${regWhy(r)}` : ''), change: ch, reg: r });
          if (r) { gg.save(); gg.strokeStyle = '#e0402a'; gg.lineWidth = 2; gg.setLineDash([6, 3]); gg.strokeRect(8, 382, 200, 44); gg.restore(); txt(gg, 'Broken on car', 110, 372, 12, '#ff8a73', 'center'); }
        }
      },
    };
    return s;
  }
  // DS1 app: the LATEST DS1 page (v109 ds1ui.html from work/customize/page_v109, served by the app at /ds1/; the jar's
  // older copy only when it is missing) full screen, as the car's browser window shows it; its live data (incl. units,
  // timers, dyno, cockpit screens, 8-cylinder knock) are SIMULATED by the app server (lib/ds1sim.py) and labelled so.
  // Corner keys = the page's four screens (ds1Key tl/tr/bl/br), BACK = one level up inside the page, MENU leaves.
  function openDs1() {
    const ch = kindChange('ds1_app');
    if (!E.cfg.features.DS1_APP) { hint('No DS1 app in this package.'); return; }
    go(ds1Screen(ch));
  }
  function ds1Call(fn, ...a) { try { const w = ds1Frame.contentWindow; if (w && typeof w[fn] === 'function') w[fn](...a); } catch (e) { /* page not loaded */ } }
  function ds1Screen(ch) {
    const cur = { x: 400, y: 240, c: 0, s: 0 };
    const move = (dx, dy) => { cur.x = Math.max(0, Math.min(799, cur.x + dx)); cur.y = Math.max(0, Math.min(479, cur.y + dy)); cur.s++; ds1Call('ds1Cursor', cur.x, cur.y, cur.c, cur.s); };
    return { kind: 'ds1', title: 'Dyno Spectrum', transparent: false, softkeys: {}, corner: { tl: () => ds1Call('ds1Key', 'tl'), tr: () => ds1Call('ds1Key', 'tr'), bl: () => ds1Call('ds1Key', 'bl'), br: () => ds1Call('ds1Key', 'br') },
      change: ch, overlay: true, noStatus: true, sel: 0, cursor: move,
      start() {
        if (!ds1Frame.src || !/\/ds1\//.test(ds1Frame.src)) ds1Frame.src = '/ds1/?r=' + Date.now();
        ds1El.hidden = false;
        // which page /ds1/ serves: the LATEST DS1 page (v109, work/customize/page_v109, read fresh per load) or the jar copy
        const tag = (pg) => {
          const what = pg && pg.latest ? `Latest DS1 page (${pg.version}) · simulated data` : 'DS1 page (jar copy, older) · simulated data';
          ds1Tag.textContent = what + (isBad(ch) ? ' · broken on car' : '');
          ds1Tag.title = `${pg && pg.path ? 'Page: ' + pg.path + '. ' : ''}Live values (gauges, units, timers, dyno, cockpit screens, 8-cylinder knock) are SIMULATED by the app (lib/ds1sim.py; no DS1 on a PC).` + (isBad(ch) ? ` Broken on car: ${badWhy(ch)}` : '');
        };
        tag({ latest: true, version: 'v109' });
        fetch('/ds1/info', { cache: 'no-store' }).then((r) => (r.ok ? r.json() : null)).then(tag).catch(() => {});
        ds1Tag.classList.toggle('bad', isBad(ch));
        if (isBad(ch)) hint(`DS1 app on this car: BROKEN ON CAR - ${badWhy(ch)}`);
      },
      stop() { ds1El.hidden = true; },
      turn(d) { move(d * 24, 0); }, press() { cur.c++; cur.s++; ds1Call('ds1Cursor', cur.x, cur.y, cur.c, cur.s); },
      back() { ds1Call('ds1Key', 'back'); return true; },
      draw(gg, hits) {
        gg.fillStyle = '#000'; gg.fillRect(0, 0, W, H); txt(gg, 'Starting DS1', 400, 240, 26, '#e8e8e8', 'center');
        hits.push({ type: 'live', rect: [0, 0, W, H], prio: -1, change: ch, why: 'The DS1 page (ds1ui.html, run by the OEMUnlocker runtime): its values are live data from the DS1. Here they are SIMULATED.' });
      } };
  }

  async function carDriveModes() {
    try {
      const r = await fetch(`/car/${encodeURIComponent(S.profile.vin)}/info.json`, { cache: 'no-store' });
      const i = r.ok ? await r.json() : null;
      return i && i.model && Array.isArray(i.model.drive_modes) && i.model.drive_modes.length ? i.model.drive_modes : null;
    } catch (e) { return null; }
  }
  // Audi drive select (CAR key; CarScreenBag9.charismaMain3D) over the 3D car: the modes on the ring at the positions
  // of the unit's charisma<N>_MIBHigh3D.wlc, the active mode's segment of the ring lit (its highlight angle), the
  // knob focus in the wizard focus box, red theme (title, soft key lines) as on the car.
  async function driveSelectScreen() {
    const sc = (await E.fw.screens('car'))['60138'];
    const modes = [], keyIds = {};
    // which modes: the car's own 3D scene's drive select layouter in content.kzb (lib/carmodels.py drive_modes; A6 allroad =
    // LayouterCharisma6Allroad: allroad + the 5 standard modes); fallback: allroad models get offroad/allroad
    const fwModes = await carDriveModes();
    const allroad = /allroad/i.test(`${(S.profile && S.profile.model) || ''} ${(S.profile && S.profile.body_style) || ''}`);
    const wantMode = (nm) => (fwModes ? fwModes.includes(nm) : (allroad || !/^(offroad|allroad)$/.test(nm)));
    const walk = (n) => { if (!n) return; const p = n.p || {};
      if (n.t === 'ButtonWidget3D' && p.setWidgetName && wantMode(p.setWidgetName)) modes.push({ name: p.setWidgetName, textId: p.setTextID ?? p.setTextId ?? null });
      if (/^sk(NE|SW|SE|NW)Label$/.test(p.setWidgetName || '')) keyIds[p.setWidgetName.slice(2, 4).toLowerCase()] = p.setTextId ?? null;
      if (p.setWidgetName === 'titleDriveSelect') keyIds.title = p.setTextId ?? null;
      (n.c || []).forEach(walk); };
    if (sc) walk(sc.root);
    const wl = E.wlayouts && E.wlayouts.layouts ? E.wlayouts.layouts[`charisma${modes.length}_MIBHigh3D.wlc`] : null;
    const RED = '#ff3a1a';
    let sel = Math.max(0, modes.findIndex((m) => m.name === (E.state.mode || 'auto')));
    const corner = (k) => async () => {            // the corner keys run the firmware's own drive select screen events
      const t = await driveSelectTarget(); if (!t) return;
      const f = fwScreen(t); await f.start();
      if (k === 'bl') { go(fwScreen(ENTRY.CAR_MAIN)); return; }
      if (f.corner[k]) { f.corner[k](); go(f); } else hint('This key opens a live / not emulated screen.');
    };
    const s = { kind: 'driveselect', bag: 'charismaMain3D', transparent: true, view: 'driveselect', title: E.fw.text(keyIds.title),
      softkeys: {}, corner: { tr: corner('tr'), bl: corner('bl'), br: corner('br') }, get sel() { return sel; },
      turn(d) { sel = Math.max(0, Math.min(modes.length - 1, sel + d)); },
      press() { const m = modes[sel]; if (m) E.state.mode = m.name; },
      back() { return false; },
      draw(gg, hits) {
        const shade = gg.createLinearGradient(0, 0, 0, H); shade.addColorStop(0, 'rgba(0,0,0,0.55)'); shade.addColorStop(0.3, 'rgba(0,0,0,0)'); shade.addColorStop(0.8, 'rgba(0,0,0,0)'); shade.addColorStop(1, 'rgba(0,0,0,0.6)');
        gg.fillStyle = shade; gg.fillRect(0, 0, W, H);
        E.fw.drawText(gg, hits, E.fw.text(keyIds.title), keyIds.title, 400, 33, 27, RED, 'center', 'bold', 0, 'title');
        const ai = modes.findIndex((m) => m.name === (E.state.mode || 'auto'));
        if (wl && ai >= 0) E.fw.drawRingHighlight(gg, DS_RING, wl.hlAngle[ai], wl.hlWidth[ai], '#f4f4f4');
        modes.forEach((m, i) => {
          const [x, y] = wl ? wl.pos[i] : [100 + i * 600 / Math.max(1, modes.length - 1), 340];
          const lab = E.fw.text(m.textId), ly = y - 26, f = i === sel;
          if (f) { gg.font = `24px ${FONT}`; E.fw.drawWizardFocus(gg, x, ly, gg.measureText(lab).width, RED); }
          E.fw.drawText(gg, hits, lab, m.textId, x, ly, 24, '#f2f2f2', 'center', 'normal', 0, 'tile', { index: i });
          if (!f) { gg.fillStyle = '#e8e8e8'; gg.beginPath(); gg.moveTo(x - 6, y - 4); gg.lineTo(x + 6, y - 4); gg.lineTo(x, y + 2); gg.fill(); }
        });
        E.fw.drawPic(gg, hits, 8000, 8, 52, 196, 15, { color: RED });                // top left: line only (stock)
        for (const [k, id] of [['tr', keyIds.ne], ['bl', keyIds.sw], ['br', keyIds.se]]) if (id != null) E.fw.drawSoftkey(gg, hits, k, E.fw.text(id), id, { color: RED });
        if (!wl) txt(gg, `charisma${modes.length}_MIBHigh3D.wlc not found: positions approximate`, 400, 420, 12, '#8a93a3', 'center');
      } };
    return s;
  }

  // a stock-look list page that only says what is not emulated (live data)
  function noteScreen(title, lines, change = null, crumb = '') {
    return { kind: 'note', title, transparent: false, softkeys: {}, corner: {}, sel: 0, change,
      turn() {}, press() {}, back() { return false; },
      draw(gg, hits) {
        E.fw.drawBackground(gg);
        E.fw.drawListPage(gg, hits, { title, crumb, lines: lines.map((l) => ({ label: l, disabled: true })), sel: -1, top: 0,
          titleHit: { why: 'Screen of the OEMUnlocker runtime: its texts are not firmware texts.', change } });
        for (const h of hits) if (h.type === 'line') { h.type = 'live'; h.why = 'Live data / runtime screen: not emulated, not editable.'; }
      } };
  }

  // our runtime's list page (pages.json or the built-in Touch pad & buttons page), in the stock Setup MMI look
  function touchSetupPage() {
    const C = E.cfg, F = C.features, items = [];
    const opts = ['stock', 'none', ...ACTION_IDS.filter((a) => a !== 'stock' && a !== 'none' && effectiveAction(C, a).ok)].map((v) => ({ value: v, label: actionName(C, v) }));
    if (F.TOUCHPAD) for (let n = 1; n <= 6; n++) items.push({ kind: 'choice', label: `Touch pad field ${n}`, key: `touchpad.FIELD${n}`, options: opts, runtime: true });
    if (F.BUTTONS && !F.HEATED_WHEEL) items.push({ kind: 'choice', label: 'Star key (press)', key: 'touchpad.BTN_STAR_PRESS', options: opts, runtime: true });
    if (F.BUTTONS) items.push({ kind: 'choice', label: 'Star key (hold)', key: 'touchpad.BTN_STAR_HOLD', options: opts, runtime: true });
    return { id: '__touch', title: 'Touch pad & buttons', items, builtin: true };
  }
  // v109 public: Customize Car page (car/CarLookSetup.java): one choice line per group, then Restart MMI
  function carlookSetupPage() {
    const items = (E.cfg.carlook || []).map((g, i) => {
      const k = 'carlook_g' + i;
      if (E.state.user[k] === undefined) E.state.user[k] = g.choices.includes('As exported') ? 'As exported' : g.choices[0];
      return { kind: 'choice', label: g.name, key: 'carlook.' + k, options: g.choices.map((c) => ({ value: c, label: c })), synthetic: true };
    });
    items.push({ kind: 'info', label: items.length ? 'Restart MMI (press twice; the new look shows after it)' : 'Nothing to customize (no menu on this unit)', synthetic: true });
    return { id: '__carlook', title: 'Customize Car', items, builtin: true };
  }
  function keyValue(key) {
    const [ns, k] = key.split('.');
    if (ns === 'touchpad') return E.state.touchpad[k] ?? E.cfg.touchpad[k];
    return E.state.user[k];
  }
  function pageScreen(pageOrId, crumb = '') {
    let sel = 0, top = 0;
    const s = {
      kind: 'custom', transparent: false, softkeys: {}, corner: {}, crumb,
      get page() { return typeof pageOrId === 'string' ? E.cfg.pages.byId[pageOrId] || null : pageOrId; },
      get pageId() { return typeof pageOrId === 'string' ? pageOrId : null; },
      get sel() { return sel; },
      lines() {
        const p = s.page; if (!p) return [];
        return p.items.map((it) => {
          const ch = it.runtime ? (/STAR/.test(it.key || '') ? kindChange('star_button') : kindChange('touchpad')) : (it.synthetic ? null : itemChange(p.id, it));
          const l = { label: it.label, item: it, change: ch, disabled: it.kind === 'info', flag: isBad(ch) ? '#e0402a' : null };
          if (it.kind === 'page') l.arrow = true;
          if (it.kind === 'toggle') l.check = it.action ? !!E.state.toggles[it.action] : keyValue(it.key) === '1';
          if (it.kind === 'choice') { const v = keyValue(it.key); const o = it.options.find((x) => x.value === v) || it.options[0]; l.value = o ? o.label : ''; }
          return l;
        });
      },
      turn(d) { const n = s.lines().length; if (!n) return; sel = Math.max(0, Math.min(n - 1, sel + d)); if (sel < top) top = sel; if (sel >= top + 5) top = sel - 4; },
      press() {
        const l = s.lines()[sel]; if (!l || l.disabled) return;
        if (isBad(l.change)) { popup(`Broken on car: ${badWhy(l.change)}`, true); return; }
        const it = l.item;
        if (it.kind === 'page') go(pageScreen(it.page, s.page.title));
        else if (it.kind === 'action') { runAction(it.action); if (it.action !== 'stock' && it.action !== 'none') popup(it.label); }
        else if (it.kind === 'toggle') {
          if (it.action) { E.state.toggles[it.action] = !E.state.toggles[it.action]; popup(`${actionName(E.cfg, it.action)} ${E.state.toggles[it.action] ? 'on' : 'off'}`); }
          else E.state.user[it.key.slice(5)] = keyValue(it.key) === '1' ? '0' : '1';
        } else if (it.kind === 'choice') go(choiceScreen(it, s.page.title));
      },
      back() { return false; },
      draw(gg, hits) {
        E.fw.drawBackground(gg);
        const p = s.page;
        if (!p) {
          E.fw.drawListPage(gg, hits, { title: '(page not installed)', lines: [{ label: 'This page is not in the build plan any more (change unchecked or removed).', disabled: true }], sel: -1, top: 0 });
          return;
        }
        const pch = p.builtin ? null : pageChange(p.id);
        const lines = s.lines();
        E.fw.drawListPage(gg, hits, { title: p.title, crumb: s.crumb, lines, sel: Math.min(sel, lines.length - 1), top,
          titleHit: p.builtin ? { why: 'Built into the OEMUnlocker runtime (Touch pad & buttons): not a firmware text.' } : { custom: { pageId: p.id, page: true }, change: pch } });
        for (const h of hits) if (h.type === 'line' && h.line) {
          const l = h.line; h.custom = p.builtin ? null : { pageId: p.id, item: l.item }; h.change = l.change;
          if (p.builtin) { h.type = 'live'; h.why = 'Line of the OEMUnlocker runtime\'s Touch pad & buttons page; set its actions in Available mods.'; }
        }
      },
    };
    return s;
  }
  function choiceScreen(it, crumb) {
    let sel = Math.max(0, it.options.findIndex((o) => o.value === keyValue(it.key)));
    return { kind: 'choice', transparent: false, softkeys: {}, corner: {}, get sel() { return sel; },
      turn(d) { sel = Math.max(0, Math.min(it.options.length - 1, sel + d)); },
      press() {
        const o = it.options[sel]; const [ns, k] = it.key.split('.');
        if (ns === 'touchpad') E.state.touchpad[k] = o.value; else E.state.user[k] = o.value;
        popScreen();
      },
      back() { return false; },
      draw(gg, hits) {
        E.fw.drawBackground(gg);
        const cur = keyValue(it.key);
        const top = Math.max(0, Math.min(sel - 4, it.options.length - 5));
        E.fw.drawListPage(gg, hits, { title: it.label, crumb, sel, top, lines: it.options.map((o) => ({ label: o.label, check: o.value === cur })) });
        for (const h of hits) if (h.type === 'line' || h.type === 'title') { h.type = 'live'; h.why = 'Option list of the OEMUnlocker runtime (made from the action vocabulary); choices made here are kept on the car, not in the package.'; }
      } };
  }

  // ------------------------------------------------------------ actions (CONFIG_FORMATS 3.1); the emulator cannot drive the car
  function runAction(a) {
    const C = E.cfg;
    if (a.startsWith('page:')) { go(pageScreen(a.slice(5))); return actionName(C, a); }
    if (MODES.includes(a)) { E.state.mode = a; return actionName(C, a); }
    switch (a) {
      case 'nextmode': { const i = MODES.indexOf(E.state.mode); E.state.mode = i < 0 ? 'comfort' : MODES[(i + 1) % MODES.length]; return actionName(C, E.state.mode); }
      case 'rsfocus': E.state.mode = 'individual'; if (C.features.DS1_APP) openDs1(); return 'RS Focus';
      case 'ds1page': openDs1(); return 'Dyno Spectrum';
      case 'cockpit': case 'logging': E.state.toggles[a] = !E.state.toggles[a]; return `${actionName(C, a)} ${E.state.toggles[a] ? 'on' : 'off'}`;
      case 'cockpitscreen': { const L = ['Gauges', 'Timers', 'Dyno']; E.state.cockpitScreen = ((E.state.cockpitScreen || 0) + 1) % 3; return 'Cockpit: ' + L[E.state.cockpitScreen]; }   // v109
      case 'btmedia': case 'usbmedia': home(fwScreen(ENTRY.MEDIA)); return actionName(C, a);
      default: return '';
    }
  }
  function touchField(n) {
    flashPad(n);
    const C = E.cfg, F = C.features, T = C.touchpad;
    if (!F.TOUCHPAD || !T.ENABLED) { hint(`Touch pad ${n}: stock (radio presets: live data, not emulated). No touch pad remap in this package.`); return; }
    const ch = kindChange('touchpad');
    const raw = E.state.touchpad['FIELD' + n] ?? T['FIELD' + n];
    const ea = effectiveAction(C, raw);
    if (ea.id === 'stock') { hint(`Touch pad ${n}: ${ea.why || 'stock'} (radio presets: live data, not emulated)`); return; }
    if (ea.id === 'none') { hint(`Touch pad ${n}: nothing`); return; }
    if (isBad(ch)) { popup(`Broken on car: ${badWhy(ch)}`, true); return; }
    const said = runAction(ea.id);
    if (T.POPUP) popup(`${n}. ${said}`);
  }
  function starKey(hold) {
    const C = E.cfg, F = C.features, T = C.touchpad;
    const heated = F.HEATED_WHEEL || !!(S.profile && S.profile.heated_wheel);
    if (!hold && heated) { hint('Star key press: steering wheel heating (stock, heated wheel). Only the hold is customizable.'); return; }
    if (!F.BUTTONS) { hint(`Star key ${hold ? 'hold' : 'press'}: stock function (set in the car's own menu; not emulated). No star key mod in this package.`); return; }
    // heated wheel: the heating button's hold acts as the star hold (mod.heated_wheel_button, BUILT_UNTESTED: not tried
    // on a car yet, nor the "Teach the steering wheel button" line, mod.button_teach)
    const hw = hold && heated ? (regItem('mod.heated_wheel_button') || regItem('issue.star_heated_wheel')) : null;
    if (hw && BAD.has(hw.status)) { popup(`Broken on car (heated wheel): ${regWhy(hw)}`, true); return; }
    if (hw) hint(`Heated-wheel button hold: ${String(hw.status).replace(/_/g, ' ').toLowerCase()} (not tried on a car yet; Teach the button is untested too)`);
    const ch = kindChange('star_button');
    const raw = hold ? (E.state.touchpad.BTN_STAR_HOLD ?? T.BTN_STAR_HOLD) : (E.state.touchpad.BTN_STAR_PRESS ?? T.BTN_STAR_PRESS);
    const ea = effectiveAction(C, raw);
    if (ea.id === 'stock') { hint(`Star key ${hold ? 'hold' : 'press'}: ${ea.why || 'stock'}`); return; }
    if (ea.id === 'none') { hint(`Star key ${hold ? 'hold' : 'press'}: nothing`); return; }
    if (isBad(ch)) { popup(`Broken on car: ${badWhy(ch)}`, true); return; }
    const said = runAction(ea.id); if (said) popup(said);
  }
  function swipe(dir, dx = 0, dy = 0) {
    const C = E.cfg;
    if (E.screen && E.screen.cursor) { E.screen.cursor(dx, dy); return true; }
    if (!(C.features.TOUCHPAD && C.touchpad.ENABLED && C.touchpad.SWIPES)) { hint('Stock touch pad: swipes are handwriting / map input (not emulated). Swipe = knob needs the touch pad mod.'); return false; }
    turnKnob(dir); return true;
  }

  // ------------------------------------------------------------ controls
  const ctl = $('.emu-controls'), svg = ctl.querySelector('svg'), knob = svg.querySelector('.knob');
  let knobAngle = 0, wheelAcc = 0, drag = null;
  function turnKnob(d) { knobAngle += d * 15; knob.style.transform = `rotate(${knobAngle}deg)`; if (E.screen && E.screen.turn) E.screen.turn(d); emitEdit(); }
  function press() { knob.classList.add('pressed'); setTimeout(() => knob.classList.remove('pressed'), 120); if (E.screen && E.screen.press) E.screen.press(); emitEdit(); }
  function corner(k) { if (E.screen && E.screen.corner && E.screen.corner[k]) { E.screen.corner[k](); emitEdit(); } else hint('This control button has no function on this screen.'); }
  const KEYS = {
    MENU: () => home(menuScreen()),
    CAR: async () => { home(await driveSelectScreen()); },
    NAV: () => home(fwScreen(ENTRY.NAV)), TEL: () => home(fwScreen(ENTRY.TEL)), RADIO: () => home(fwScreen(ENTRY.RADIO)),
    MEDIA: () => home(fwScreen(ENTRY.MEDIA)), BACK: () => back(),
  };
  const ready = () => !!(E.fw && E.cfg);
  svg.querySelectorAll('.fk').forEach((b) => (b.onclick = () => { if (ready()) KEYS[b.dataset.f](); }));
  svg.querySelectorAll('.ck').forEach((b) => (b.onclick = () => ready() && corner(b.dataset.c)));
  svg.querySelectorAll('.joy').forEach((b) => (b.onclick = (e) => { e.stopPropagation(); if (ready()) turnKnob(b.dataset.j === 'up' || b.dataset.j === 'left' ? -1 : 1); }));
  knob.addEventListener('wheel', (e) => { e.preventDefault(); wheelAcc += e.deltaY; while (Math.abs(wheelAcc) >= 60) { const d = Math.sign(wheelAcc); wheelAcc -= d * 60; if (ready()) turnKnob(d); } }, { passive: false });
  knob.addEventListener('pointerdown', (e) => { drag = { x: e.clientX, moved: 0 }; knob.setPointerCapture(e.pointerId); });
  knob.addEventListener('pointermove', (e) => { if (!drag) return; const dx = e.clientX - drag.x; if (Math.abs(dx) >= 28) { if (ready()) turnKnob(Math.sign(dx)); drag.x = e.clientX; drag.moved++; } });
  knob.addEventListener('pointerup', () => { if (drag && !drag.moved && ready()) press(); drag = null; });
  // touch pad: tap = field 1-6 (2 x 3 grid), swipe = knob (with the touch pad mod)
  const tpad = svg.querySelector('.mc-touch');
  const toSvg = (e) => { const pt = svg.createSVGPoint(); pt.x = e.clientX; pt.y = e.clientY; return pt.matrixTransform(svg.getScreenCTM().inverse()); };
  let tg = null;
  tpad.addEventListener('pointerdown', (e) => { e.preventDefault(); tpad.setPointerCapture(e.pointerId); const p = toSvg(e); tg = { x0: p.x, y0: p.y, x: p.x, y: p.y, moved: false }; });
  tpad.addEventListener('pointermove', (e) => {
    if (!tg || !ready()) return;
    const p = toSvg(e), dx = p.x - tg.x, dy = p.y - tg.y, step = Math.max(10, (E.cfg.touchpad.STEP || 16) * 1.4);
    if (E.screen && E.screen.cursor) { if (Math.abs(dx) + Math.abs(dy) >= 3) { tg.moved = true; tg.x = p.x; tg.y = p.y; swipe(0, dx * 4, dy * 4); } return; }
    if (Math.abs(dx) >= step && Math.abs(dx) >= Math.abs(dy)) { tg.moved = true; tg.x = p.x; tg.y = p.y; swipe(Math.sign(dx)); }
    else if (Math.abs(dy) >= step) { tg.moved = true; tg.x = p.x; tg.y = p.y; swipe(Math.sign(dy)); }
  });
  tpad.addEventListener('pointerup', (e) => {
    if (tg && !tg.moved && ready() && E.screen && E.screen.cursor) { E.screen.press(); tg = null; return; }
    if (tg && !tg.moved && ready()) { const p = toSvg(e); const col = Math.max(0, Math.min(2, Math.floor((p.x - 168) / (190 / 3)))); const row = p.y < 758 ? 0 : 1; touchField(row * 3 + col + 1); }
    tg = null;
  });
  function flashPad(n) { const t = svg.querySelector(`[data-tp="${n}"]`); if (t) { t.classList.add('lit'); setTimeout(() => t.classList.remove('lit'), 250); } }
  // steering wheel star key: hold = held for STAR_HOLD_MS (fires while held, as the runtime does)
  const star = $('.emu-star');
  let starT = null, starHeld = false;
  function starDown() { if (!ready() || starT) return; starHeld = false; star.classList.add('down'); starT = setTimeout(() => { starHeld = true; starKey(true); }, E.cfg.touchpad.STAR_HOLD_MS || 1000); }
  function starUp() { if (!starT) return; clearTimeout(starT); starT = null; star.classList.remove('down'); if (!starHeld) starKey(false); }
  star.addEventListener('pointerdown', (e) => { e.preventDefault(); star.setPointerCapture(e.pointerId); starDown(); });
  star.addEventListener('pointerup', starUp); star.addEventListener('pointercancel', starUp);

  document.addEventListener('keydown', (e) => {
    if (!ready() || !(S.tab === 'emulator' || S.tab === 'edit')) return;
    if (/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName) || document.querySelector('dialog[open]') || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    if (k === 'j') { e.preventDefault(); if (!e.repeat) starDown(); return; }
    const map = { ArrowRight: () => turnKnob(1), ArrowDown: () => turnKnob(1), ArrowLeft: () => turnKnob(-1), ArrowUp: () => turnKnob(-1), Enter: press, ' ': press,
      Backspace: KEYS.BACK, Escape: KEYS.BACK, m: KEYS.MENU, c: KEYS.CAR, n: KEYS.NAV, t: KEYS.TEL, r: KEYS.RADIO, e: KEYS.MEDIA,
      q: () => corner('tl'), w: () => corner('tr'), a: () => corner('bl'), s: () => corner('br') };
    if (/^[1-6]$/.test(k)) { e.preventDefault(); touchField(+k); return; }
    if (map[k]) { e.preventDefault(); map[k](); }
  });
  document.addEventListener('keyup', (e) => { if (e.key.toLowerCase() === 'j') starUp(); });

  // ------------------------------------------------------------ screen clicks: edit mode selects; otherwise a shortcut for the knob
  const toCanvas = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height]; };
  function hitAt(x, y) {
    let best = null;
    for (const h of E.hits) {
      const [hx, hy, hw, hh] = h.rect; if (x < hx || y < hy || x > hx + hw || y > hy + hh) continue;
      const area = hw * hh;
      if (!best || (h.prio ?? 1) > (best.prio ?? 1) || ((h.prio ?? 1) === (best.prio ?? 1) && area < best.rect[2] * best.rect[3])) best = h;
    }
    return best;
  }
  cv.addEventListener('mousemove', (e) => { if (S.editMode) { const [x, y] = toCanvas(e); E.hover = hitAt(x, y); cv.style.cursor = E.hover ? 'pointer' : 'default'; } });
  cv.addEventListener('mouseleave', () => { E.hover = null; });
  cv.addEventListener('click', (e) => {
    if (!ready()) return;
    const [x, y] = toCanvas(e), h = hitAt(x, y);
    if (S.editMode) { E.selected = h; ctx.emit('edit-target', h); editUi.select(h); return; }
    // not edit mode: the C7 screen is not a touch screen; a click on a line / tile = turn the knob there and press
    if (h && h.index != null && E.screen && typeof E.screen.sel === 'number' && E.screen.turn) {
      E.screen.turn(h.index - E.screen.sel); press();
    } else if (h && h.type === 'softkey' && h.corner) corner(h.corner);
  });

  // ------------------------------------------------------------ render
  function annotate(hits) {
    for (const h of hits) {
      if (h.change !== undefined) continue;
      if (h.textId != null) h.change = textChange(h.textId);
      else if (h.type === 'picture') h.change = picChange(h.src, h.pic);
      else if (h.line && h.line.change) h.change = h.line.change;
    }
  }
  function statusBar(gg, hits) {
    // the system's status bar (StatusBarStub 0,431,800,50): grey glass, clock in the middle, phone / signal at the right
    const gr = gg.createLinearGradient(0, 431, 0, 480); gr.addColorStop(0, '#9aa1aa'); gr.addColorStop(0.05, '#5d636c'); gr.addColorStop(0.5, '#3e434a'); gr.addColorStop(1, '#2c3036');
    gg.fillStyle = gr; gg.fillRect(0, 431, W, 49);
    const d = new Date(); let h = d.getHours(); const ap = h < 12 ? 'AM' : 'PM'; h = h % 12 || 12;
    const r = txt(gg, `${h}:${String(d.getMinutes()).padStart(2, '0')}`, 418, 456, 26, '#f6f6f6', 'right', 'bold');
    txt(gg, ap, 421, 462, 11, '#f6f6f6', 'left', 'bold');
    txt(gg, '✱', 688, 455, 15, '#e6e6e6', 'center');
    gg.save(); gg.strokeStyle = '#e6e6e6'; gg.lineWidth = 1.5; gg.strokeRect(700, 444, 30, 22);
    for (let i = 0; i < 4; i++) { gg.fillStyle = '#e6e6e6'; gg.fillRect(705 + i * 5, 461 - i * 4, 3, 3 + i * 4); }
    gg.strokeRect(737, 444, 46, 22); gg.restore(); txt(gg, 'SIM', 760, 456, 15, '#e6e6e6', 'center', 'bold');
    if (E.state.toggles.logging) { gg.fillStyle = '#1b1d20'; gg.fillRect(6, 445, 66, 22); txt(gg, '● REC', 39, 456, 14, '#f2f2f2', 'center', 'bold'); }
    hits.push({ type: 'live', rect: [0, 431, W, 49], prio: 0, why: 'Status bar: drawn by the system at run time (clock, phone, signal). Not part of the screen data; not editable.' });
  }
  let lastStrip = '';
  function frame() {
    requestAnimationFrame(frame);
    if (!E.screen || !E.fw) return;
    if (host.offsetParent === null) return;              // tab hidden
    const hits = [];
    g.save(); g.clearRect(0, 0, W, H);
    if (E.screen.transparent) {
      const car = window.__oemuCar;
      g.fillStyle = '#05070a'; g.fillRect(0, 0, W, H);
      if (car && car.canvas) { try { g.drawImage(car.canvas, 0, 0, W, H); } catch (e) { /* not drawable yet */ } }
      else txt(g, '3D car: drawn by the car view (not loaded)', 600, 360, 13, '#5d6675', 'center');
      hits.push({ type: 'car', rect: [400, 64, 400, 366], prio: -2, why: 'The 3D car (content.kzb) under the Car screens: edit it in "Edit the car".' });
    }
    try { E.screen.draw(g, hits); } catch (e) { console.error(e); txt(g, 'Screen failed to draw: ' + e.message, 400, 240, 16, '#f88', 'center'); }
    g.restore();
    if (!E.screen.noStatus) statusBar(g, hits);
    annotate(hits);
    E.hits = hits;
    // modded elements: red when broken on the car; outlined in edit mode
    for (const h of hits) {
      if (!h.change) continue;
      const [x, y, w, hh] = h.rect;
      if (isBad(h.change)) { g.save(); g.strokeStyle = '#e0402a'; g.lineWidth = 2; g.setLineDash([6, 3]); g.strokeRect(x, y, w, hh); g.restore(); }
      else if (S.editMode) { g.save(); g.strokeStyle = 'rgba(243,192,86,.7)'; g.lineWidth = 1; g.setLineDash([3, 3]); g.strokeRect(x + .5, y + .5, w - 1, hh - 1); g.restore(); }
    }
    if (S.editMode) {
      const mark = (h, col, lw) => { if (!h) return; g.save(); g.strokeStyle = col; g.lineWidth = lw; g.strokeRect(h.rect[0], h.rect[1], h.rect[2], h.rect[3]); g.restore(); };
      mark(E.hover, 'rgba(120,200,255,.9)', 2);
      mark(E.selected, '#ff3a5a', 3);
    }
    updateStrip(hits);
    for (const f of E.renderers) f(hits);
  }
  function screenChanges(hits) {
    const m = new Map();
    for (const h of hits) if (h.change) m.set(h.change.id, h.change);
    const s = E.screen;
    if (s && s.kind === 'custom' && s.pageId) {
      const pc = pageChange(s.pageId); if (pc) m.set(pc.id, pc);
      for (const c of active()) if (c.kind === 'button_add' && c.inputs && c.inputs.page === s.pageId) m.set(c.id, c);
    }
    if (s && s.change) m.set(s.change.id, s.change);
    return [...m.values()];
  }
  function updateStrip(hits) {
    const list = screenChanges(hits);
    const ctlCh = [kindChange('touchpad'), kindChange('star_button')].filter(Boolean);
    const key = list.map((c) => c.id + (c.hw && c.hw.status)).join() + '|' + ctlCh.map((c) => c.id + (c.hw && c.hw.status)).join() + '|' + E.cfg.notes.join() + '|' + hits.filter((h) => h.reg).length;
    if (key === lastStrip) return; lastStrip = key;
    const issues = (c) => ((c.hw && c.hw.issues) || []).filter((i) => BAD.has(i.status))
      .map((i) => `<span class="emu-chip bad" title="${esc(i.what || '')}">${hwBadge(i.status)} ${esc(i.title || i.id)}${i.fix ? ` · fix ${hwBadge(i.fix)}` : ''}</span>`).join(' ');
    const chip = (c, pre = '') => `<span class="emu-chip${isBad(c) ? ' bad' : ''}" title="${esc(isBad(c) ? 'Does not work on the car: ' + badWhy(c) : (c.hw && (c.hw.what_the_car_does || c.hw.note)) || '')}">${hwBadge(c.hw)} ${esc(pre + c.title)}</span>${issues(c)}`;
    const shown = [...list, ...ctlCh].flatMap((c) => (c.hw && c.hw.issues) || []).map((i) => i.title || '');
    const regs = [...new Map(hits.filter((h) => h.reg).map((h) => [h.reg.title, h.reg])).values()]
      .filter((r) => !shown.some((t) => r.title && t.startsWith(r.title)));   // already listed as a change's issue
    stripEl.innerHTML = (list.length ? `<b>On this screen:</b> ${list.map((c) => chip(c)).join(' ')}` : '<span class="hint">No modded element on this screen.</span>') +
      (ctlCh.length ? ` <span class="emu-sep">·</span> <b>Controls:</b> ${ctlCh.map((c) => chip(c)).join(' ')}` : '') +
      (regs.length ? ` <span class="emu-sep">·</span> ${regs.map((r) => `<span class="emu-chip${BAD.has(r.status) ? ' bad' : ''}" title="${esc(regWhy(r))}">${hwBadge(r)} ${esc(r.title || '')}</span>`).join(' ')}` : '') +
      (E.cfg.notes.length ? `<div class="warnbox">${E.cfg.notes.map(esc).join('<br>')}</div>` : '');
  }

  // ------------------------------------------------------------ data: profile / changes
  async function fetchCfg(name) {
    try { const r = await fetch(ctx.vuUrl('cfg', name), { cache: 'no-store' }); return r.ok ? await r.text() : null; } catch (e) { return null; }
  }
  async function sourceInfo() {
    const el = document.getElementById('emu-source');
    try {
      const v = await ctx.api(`/api/vu?vin=${encodeURIComponent(S.profile.vin)}`);
      if (el) { el.textContent = `Emulator data: ${v.source || '?'} · ${v.mode || ''}${v.train ? ' · ' + v.train : ''}`; el.title = JSON.stringify(v, null, 1); }
      warnEl.hidden = !v.substitute;
      warnEl.innerHTML = v.substitute ? `<b>${esc(v.substitute_title || 'Stock screens.')}</b> ${esc(v.substitute_note || '')}` : '';
    } catch (e) { if (el) el.textContent = `Emulator data: unknown (${e.message})`; }
  }
  async function init() {
    const seq = ++E.seq;
    E.vin = S.profile.vin; E.ready = false;
    if (E.screen && E.screen.stop) E.screen.stop();
    E.state = { touchpad: {}, user: {}, toggles: { cockpit: false, logging: false }, mode: null };
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H); txt(g, 'Loading the virtual unit…', 400, 240, 20, '#999', 'center');
    sourceInfo();
    const [fw, layouts, cfg, reg, wl] = await Promise.all([createFw(ctx.vuUrl), loadLayouts(ctx.vuUrl), loadConfig(fetchCfg), ctx.api('/api/hw').catch(() => null), loadWizardLayouts(ctx.vuUrl)]);
    if (seq !== E.seq) return;
    E.wlayouts = wl;
    E.fw = fw; E.layouts = layouts; E.cfg = cfg; E.reg = (reg && reg.items && !Array.isArray(reg.items)) ? reg.items : {};
    if (fw.missing.length) hint(`Missing in the virtual unit: ${fw.missing.join(', ')}`);
    await setScreen(menuScreen()); E.stack = [];
    E.ready = true;
  }
  let reloading = null;
  async function reload() {
    if (!E.fw || !S.profile || S.profile.vin !== E.vin) return;
    const seq = E.seq;
    const run = async () => {
      const [, layouts, cfg] = await Promise.all([E.fw.reload(), loadLayouts(ctx.vuUrl), loadConfig(fetchCfg)]);
      if (seq !== E.seq) return;
      E.layouts = layouts; E.cfg = cfg;
      // DS1 unchecked / removed: everything of it goes (page, launch key, tile, Setup MMI lines)
      if (!E.cfg.features.DS1_APP && [...E.stack, E.screen].some((x) => x && x.kind === 'ds1')) { home(menuScreen()); return; }
      for (const s of [...E.stack, E.screen]) if (s && s.reload) { try { await s.reload(); } catch (e) { console.error(e); } }
      sourceInfo();
      if (E.pendingPage && E.cfg.pages.byId[E.pendingPage]) { const id = E.pendingPage; E.pendingPage = null; openSetupThenPage(id); }
      lastStrip = '';
      emitEdit();
    };
    reloading = (reloading || Promise.resolve()).then(run, run);
    return reloading;
  }
  async function openSetupThenPage(id) {
    const st = fwScreen(ENTRY.SETUP); home(menuScreen()); go(st); await st.start(); go(pageScreen(id, 'Setup MMI'));
  }
  on('profile', () => init().catch((e) => { console.error(e); hint('Emulator failed to load: ' + e.message); }));
  on('changes', () => { if (S.profile && E.vin === S.profile.vin) reload(); });
  on('editmode', (v) => { if (!v) { E.hover = null; E.selected = null; } editUi.editMode(v); });

  // ------------------------------------------------------------ API for edit mode
  function emitEdit() { if (editUi) editUi.refresh(); }
  const emu = {
    get E() { return E; }, get hits() { return E.hits; }, get screen() { return E.screen; }, get cfg() { return E.cfg; }, get fw() { return E.fw; },
    screenChanges: () => screenChanges(E.hits), textChange, picChange, pageChange, itemChange, isBad, badWhy, active,
    onRender(f) { E.renderers.push(f); },
    select(h) { E.selected = h; },
    /** after a page_add save: open Setup MMI > the page once the reloaded pages.json has it */
    openPage(id) { if (E.cfg && E.cfg.pages.byId[id]) openSetupThenPage(id); else E.pendingPage = id; },
    info() {
      const s = E.screen; if (!s) return null;
      return { kind: s.kind, app: s.app || null, screenId: s.screenId ?? null, bag: s.bag || '', pageId: s.pageId || null, page: s.page || null,
        title: s.kind === 'custom' ? (s.page && s.page.title) : (s.titleInfo ? (s.titleInfo.subtitle || s.titleInfo.title) : s.title || (s.kind === 'menu' ? 'MENU' : '')),
        where: s.where || s.kind, layout: s.layoutFile || '' };
    },
  };
  const editUi = mountEdit(document.getElementById('edit-panel'), ctx, emu);
  // Install check (US / ER): the two install routes' gates for this car's train, as the unit scripts run them
  try { mountInstallCheck($('.emu-inst'), ctx); } catch (e) { console.error('install check', e); }

  requestAnimationFrame(frame);
  if (S.profile) await init();
  else { g.fillStyle = '#000'; g.fillRect(0, 0, W, H); txt(g, 'Open or set up a car to start the emulator', 400, 240, 20, '#999', 'center'); }
}

// C7 MMI console (rotary push button + joystick, 4 corner control buttons, hard keys, touch pad 1-6)
function panelSvg() {
  const key = (f, x, y, w, h, label) => `<g class="fk mc-key" data-f="${f}"><title>${label}</title>
      <rect x="${x}" y="${y}" width="${w}" height="${h}" rx="7"/><text x="${x + w / 2}" y="${y + h / 2 + 1}">${label}</text></g>`;
  return `<svg class="mmi-console" viewBox="140 640 740 500" role="group" aria-label="MMI controls" xmlns="${SVGNS}">
    <defs>
      <linearGradient id="emu-black" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#16181c"/><stop offset=".5" stop-color="#07080a"/><stop offset="1" stop-color="#0c0d10"/></linearGradient>
      <linearGradient id="emu-key" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2a2d32"/><stop offset=".12" stop-color="#1c1e22"/><stop offset="1" stop-color="#111215"/></linearGradient>
      <linearGradient id="emu-silver" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e4e6e9"/><stop offset=".45" stop-color="#b9bdc2"/><stop offset=".7" stop-color="#d5d8dc"/><stop offset="1" stop-color="#8e9298"/></linearGradient>
      <linearGradient id="emu-cap" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#e2e4e7"/><stop offset=".5" stop-color="#c3c6ca"/><stop offset="1" stop-color="#a7abb0"/></linearGradient>
      <linearGradient id="emu-bevel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6f7f8"/><stop offset="1" stop-color="#6d7177"/></linearGradient>
      <pattern id="emu-knurl" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="#2b2d31"/><rect width="3" height="6" fill="#3d4046"/></pattern>
    </defs>
    <rect x="150" y="646" width="720" height="486" rx="26" fill="url(#emu-black)" stroke="#2c2f34"/>
    <g class="mc-touch"><title>MMI touch pad: tap 1-6 = fields; swipe left/right = turn, up/down = scroll (with the touch pad mod)</title>
      <rect x="168" y="662" width="190" height="192" rx="14" fill="#0d0e11" stroke="#2c2f34" stroke-width="2"/>
      <line x1="168" y1="758" x2="358" y2="758" stroke="#1b1d21"/><line x1="231" y1="662" x2="231" y2="854" stroke="#1b1d21"/><line x1="295" y1="662" x2="295" y2="854" stroke="#1b1d21"/>
      <g class="tp-num" font-size="17" font-weight="600" text-anchor="middle" dominant-baseline="middle">
        <text x="200" y="712" data-tp="1">1</text><text x="263" y="712" data-tp="2">2</text><text x="326" y="712" data-tp="3">3</text>
        <text x="200" y="806" data-tp="4">4</text><text x="263" y="806" data-tp="5">5</text><text x="326" y="806" data-tp="6">6</text>
      </g>
    </g>
    ${key('NAV', 168, 892, 132, 70, 'NAV')}${key('TEL', 168, 970, 132, 70, 'TEL')}
    ${key('RADIO', 720, 892, 132, 70, 'RADIO')}${key('MEDIA', 720, 970, 132, 70, 'MEDIA')}
    <path d="M348 886 L672 886 Q686 886 685 900 L668 1032 Q666 1046 652 1046 L368 1046 Q354 1046 352 1032 L335 900 Q334 886 348 886 Z" fill="url(#emu-silver)" stroke="#5f6369" stroke-width="2"/>
    <g class="ck mc-corner" data-c="tl"><title>Control button top left (Q)</title><path d="M336 886 L470 886 L470 966 L344 966 Z"/><path class="mc-mark" d="M342 916 L342 898 L364 898"/></g>
    <g class="ck mc-corner" data-c="tr"><title>Control button top right (W)</title><path d="M684 886 L550 886 L550 966 L676 966 Z"/><path class="mc-mark" d="M678 916 L678 898 L656 898"/></g>
    <g class="ck mc-corner" data-c="bl"><title>Control button bottom left (A)</title><path d="M344 966 L470 966 L470 1046 L358 1046 Z"/><path class="mc-mark" d="M352 1016 L352 1034 L374 1034"/></g>
    <g class="ck mc-corner" data-c="br"><title>Control button bottom right (S)</title><path d="M676 966 L550 966 L550 1046 L662 1046 Z"/><path class="mc-mark" d="M668 1016 L668 1034 L646 1034"/></g>
    <g class="knob"><title>Rotary push button: wheel or drag to turn, click to press</title>
      <circle cx="510" cy="955" r="80" fill="url(#emu-knurl)" stroke="#0a0b0d" stroke-width="4"/>
      <circle cx="510" cy="955" r="65" fill="url(#emu-bevel)"/><circle cx="510" cy="955" r="62" fill="url(#emu-cap)"/>
      <line x1="510" y1="878" x2="510" y2="889" stroke="#e9eaec" stroke-width="3" stroke-linecap="round"/>
    </g>
    <g class="mc-joy">
      <g class="joy" data-j="up" transform="translate(510 917)"><title>Joystick up</title><circle r="15" class="joy-hit"/><polygon points="0,-8 8,4 -8,4"/></g>
      <g class="joy" data-j="down" transform="translate(510 993)"><title>Joystick down</title><circle r="15" class="joy-hit"/><polygon points="0,8 8,-4 -8,-4"/></g>
      <g class="joy" data-j="left" transform="translate(472 955)"><title>Joystick left</title><circle r="15" class="joy-hit"/><polygon points="-8,0 4,-8 4,8"/></g>
      <g class="joy" data-j="right" transform="translate(548 955)"><title>Joystick right</title><circle r="15" class="joy-hit"/><polygon points="8,0 -4,-8 -4,8"/></g>
    </g>
    ${key('MENU', 290, 1070, 128, 54, 'MENU')}${key('BACK', 446, 1070, 128, 54, 'BACK')}${key('CAR', 602, 1070, 128, 54, 'CAR')}
  </svg>`;
}
