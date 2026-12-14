// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Firmware-driven MMI, ported from the old sandbox (sandbox/web/fw_mmi.js). Every screen, line, key, text and picture
// comes from the VIRTUAL UNIT's emulator data (never a hand-made screen):
//   fw/states_<app>.json   state machines (states, screens, events -> transitions, named entry states)
//   fw/screens_<app>.json  screen widget trees (type, position, texts, pictures, events)
//   fw/texts_en.json       texts per module (text id = module * 10000 + index)
//   fw/img/<id>.png        pictures (id // 10000 = module)
//   fw/hardkeys.json       hard key / soft key event ids (HK_MENU, HK_CAR, ...)
// createFw(url) loads them through url(area, rel) (= ctx.vuUrl) and can reload() them after every save.
// Rendering records hit rectangles (texts with their text id, pictures with id/size, lines, keys) for edit mode.

export const W = 800, H = 480;
export const FONT = '"Audi Type", "Arial Narrow", Arial, sans-serif';
export const APPS = { 0: 'system', 1: 'tuner', 2: 'media', 3: 'phone', 4: 'navi', 5: 'info', 6: 'car', 7: 'addressbook',
  10: 'tone', 11: 'settings', 12: 'picturenav', 17: 'swdl', 18: 'bluetooth', 21: 'earlyapps', 22: 'messaging',
  23: 'online', 24: 'terminalmode', 25: 'emergencycall' };
export const MODULE = Object.fromEntries(Object.entries(APPS).map(([m, a]) => [a, +m]));
// fallback event ids (checked against fw/hardkeys.json at load)
const HK0 = { HK_RETURN: 121, HK_MENU: 1400, HK_CAR: 106, HK_NAV: 104, HK_TEL: 103, HK_TUNER: 101, HK_MEDIA: 102, HK_INFO: 105,
  SK_NW: 131, SK_NE: 132, SK_SW: 133, SK_SE: 134 };
// Widgets whose content is live data at run time (not in the firmware data): shown as such, never editable
export const LIVE_RE = /Clock|Timer|PlayBar|Battery|Diagram|Chart|Energyflow|RDK|DriveMode|Charisma|Mecca|Truffle|Diagnosis|ParkingHose|PitchRoll|Temperature|TMC|FolderList|OSD|TouchPad|Speller|Textfield|TextEditor|KeyPanel|GeoCoordinate|TimeZone/;
const INTERACTIVE = /Submenu|CheckBox|ComboBox|RotaryAction|ActionWidget|ButtonWidget|ChoiceLabel|ActionChoice|ActionDouble|RadioButton|Toggle/;
const P = (n, k) => (n && n.p ? n.p[k] : undefined);
export const textIdOf = (n) => (n.text != null ? null : (P(n, 'setLabelId') ?? P(n, 'setTextId') ?? P(n, 'setTextID') ?? P(n, 'setLabelId0') ?? null));
const ready = (i) => i && i.complete && i.naturalWidth > 1;

// ---------------------------------------------------------------- drawing helpers (shared with emulator.js)
export function txt(g, s, x, y, size, color, align = 'left', weight = 'normal', maxW = 0) {
  if (!s) return null;
  g.font = `${weight} ${size}px ${FONT}`; g.fillStyle = color; g.textAlign = align; g.textBaseline = 'middle';
  let t = String(s);
  if (maxW) while (t.length > 3 && g.measureText(t).width > maxW) t = t.slice(0, -2);
  if (t !== String(s)) t = t.slice(0, -1) + '…';
  g.fillText(t, x, y);
  const w = g.measureText(t).width, x0 = align === 'center' ? x - w / 2 : align === 'right' ? x - w : x;
  return [Math.round(x0) - 3, Math.round(y - size / 2) - 4, Math.round(w) + 6, size + 8];
}

export async function createFw(url) {
  const getJson = async (area, rel) => {
    try { const r = await fetch(url(area, rel), { cache: 'no-store' }); return r.ok ? await r.json() : null; } catch (e) { return null; }
  };
  let TEXTS = {}, CODING = { channels: {} }, HK = { ...HK0 }, CAR_HIDE_TEXT = new Set();
  const SM = {}, EXPORTS = {}, IMG = {}, SCREENS = {}, loading = {};
  const missing = [];

  async function loadTexts() { TEXTS = (await getJson('fw', 'texts_en.json')) || {}; if (!Object.keys(TEXTS).length) missing.push('texts_en.json'); }
  async function loadStates() {
    for (const k of Object.keys(SM)) delete SM[k];
    for (const k of Object.keys(EXPORTS)) delete EXPORTS[k];
    await Promise.all(Object.values(APPS).map(async (app) => {
      const d = await getJson('fw', `states_${app}.json`); if (!d) return;
      SM[app] = Object.values(d)[0];
    }));
    for (const app of Object.values(APPS)) {       // first app (in module order) that exports a label owns it
      const t = SM[app]; if (!t) continue;
      (t.extStateLabelList || []).forEach((l, i) => { if (l && !EXPORTS[l]) EXPORTS[l] = { app, id: t.extStateIDList[i] }; });
    }
    if (!SM.system) missing.push('states_system.json');
  }
  async function loadMisc() {
    const hk = await getJson('fw', 'hardkeys.json');
    if (hk) for (const k of Object.keys(HK0)) if (Array.isArray(hk[k]) && hk[k].length) HK[k] = hk[k][hk[k].length - 1];
    // no car-specific coding dataset: the old sandbox's coding_rs7.json was the owner's RS7 (audit D38); every line the
    // firmware data shows stays shown until a per-car coding source exists
    // this car's coding file (firmware/tools/coding_from_profile.py from the car setup, served as /vu/<car>/fw/coding.json):
    // equipment lines the car lacks (aux heating, hybrid) are hidden by their channels' feeds.hideText (2026-12-11)
    const cod = await getJson('fw', 'coding.json');
    CODING = cod && cod.channels ? cod : { channels: {} };
    CAR_HIDE_TEXT = carHideText();
  }
  async function screens(app) {
    if (!(app in SCREENS)) {
      if (!loading[app]) loading[app] = getJson('fw', `screens_${app}.json`).then((d) => { SCREENS[app] = d ? d.screens : {}; delete loading[app]; });
      await loading[app];
    }
    return SCREENS[app] || {};
  }
  function rawText(id) {
    if (typeof id !== 'number' || id < 0) return null;
    const m = TEXTS[String(Math.floor(id / 10000))];
    const s = m ? m[id % 10000] : null;
    return s == null ? null : String(s);
  }
  // %s / %1$s placeholders are filled at run time: shown as "…"
  const text = (id) => { const s = rawText(id); return s == null ? '' : s.replace(/%[0-9]*\$?[sd]/g, '…'); };
  function pic(id) {
    if (!(typeof id === 'number' && id > 0) && !(typeof id === 'string' && id)) return null;
    const key = String(id);
    if (!IMG[key]) { const i = new Image(); i.src = typeof id === 'number' ? url('fw', `img/${id}.png`) : url('hmi', `img/${id}.png`); IMG[key] = i; }
    return IMG[key];
  }
  // Lines hidden because the car lacks the equipment (coding dataset: feeds.hideText of channels that are 0)
  function carHideText() {
    const s = new Set();
    for (const ch of Object.values(CODING.channels || {})) { const ht = ch.feeds && ch.feeds.hideText; if (ht && !ch.value) ht.forEach((t) => s.add(t)); }
    return s;
  }

  // -------------------------------------------------------------- state machine runtime
  const local = (app, id) => id - MODULE[app] * 10000;
  function stateInfo(app, id) {
    const t = SM[app]; const s = local(app, id);
    if (!t || s < 0 || s >= (t.StateDHSList || []).length) return null;
    return { s, dhs: t.StateDHSList[s], parent: t.StateSuperstateList[s], ev: t.StateTriggerEventList[s] || [], out: t.StateOutTransList[s] || [] };
  }
  function transInfo(app, tid) {
    const t = SM[app]; const k = local(app, tid);
    if (!t || k < 0 || k >= (t.TransFlagList || []).length) return null;
    return { tid, flag: t.TransFlagList[k], targets: t.TransTrgtStateList[k] || [], tflags: t.TransTrgtFlagList[k] || [], guard: t.guards ? t.guards[String(tid)] : null };
  }
  function resolve(app, target) {
    if (target >= 0) return { app, id: target };
    const t = SM[app]; const lab = t && t.reqExtStateLabelList ? t.reqExtStateLabelList[-target] : null;
    return lab && EXPORTS[lab] ? { ...EXPORTS[lab], label: lab } : null;
  }
  function pick(app, tr) {
    if (tr.guard) for (let i = 0; i < tr.targets.length; i++) {
      if (tr.guard[i] !== true) continue;
      const r = resolve(app, tr.targets[i]); if (r && stateInfo(r.app, r.id)) return r;
    }
    for (const t of tr.targets) { const r = resolve(app, t); if (r && stateInfo(r.app, r.id)) return r; }
    return null;
  }
  function settle(app, id) {
    let cur = { app, id }, screen = null, guard = 0;
    while (guard++ < 40) {
      const st = stateInfo(cur.app, cur.id); if (!st) break;
      if (st.dhs >= 0) screen = { app: APPS[Math.floor(st.dhs / 10000)] || cur.app, id: st.dhs };
      const k = st.ev.indexOf(1); if (k < 0) break;
      const tr = transInfo(cur.app, st.out[k]); if (!tr || !tr.targets.length) break;
      const next = pick(cur.app, tr); if (!next || (next.app === cur.app && next.id === cur.id)) break;
      cur = next;
    }
    return { at: cur, screen };
  }
  function findTransition(app, id, ev) {
    let cur = id, guard = 0;
    while (cur >= 0 && guard++ < 40) {
      const st = stateInfo(app, cur); if (!st) break;
      const k = st.ev.indexOf(ev);
      if (k >= 0) return { from: cur, tr: transInfo(app, st.out[k]) };
      if (st.parent === cur || st.parent < 0) break;
      cur = st.parent;
    }
    return null;
  }
  // Hard keys: the System state machine's key dispatcher state (the one that reacts to the most hard-key events)
  let dispatcher = null;
  function findDispatcher() {
    const t = SM.system; if (!t) return null;
    const keys = [HK.HK_MENU, HK.HK_CAR, HK.HK_NAV, HK.HK_TEL, HK.HK_TUNER, HK.HK_MEDIA];
    let best = null, bestN = 0;
    (t.StateTriggerEventList || []).forEach((evs, s) => {
      const n = keys.filter((k) => (evs || []).includes(k)).length;
      if (n > bestN) { bestN = n; best = s + MODULE.system * 10000; }
    });
    return best;
  }
  /** -> {app, id} entry state of a hard key (name like 'HK_CAR'), from the firmware's own dispatcher. */
  function hardkeyTarget(name) {
    const ev = HK[name]; if (ev == null) return null;
    if (dispatcher == null) dispatcher = findDispatcher();
    if (dispatcher == null) return null;
    const f = findTransition('system', dispatcher, ev);
    if (!f || !f.tr) return null;
    return pick('system', f.tr);
  }

  // -------------------------------------------------------------- widget helpers
  const APP_SHOW = { car: ['skNELabel'], phone: ['labelTelephone'], settings: ['skNWLabel'] };
  const APP_HIDE = { car: ['skSELabel'], phone: ['lblRolesExchanged', 'lblShowRolesOverviewAfterConnectingPhoneSecondary'] };
  const CONTEXTS = ['Car', 'Navi', 'nav', 'Tel', 'phone', 'Tuner', 'tuner', 'Media', 'media'];
  const TONE_CONTEXT = /Media|media/;
  let currentApp = '';
  const hidden = (n) => {
    if (/PartialPopup/.test(n.t)) return true;           // partial popups open at run time only
    const nm = P(n, 'setWidgetName');
    if (nm && (APP_SHOW[currentApp] || []).includes(nm)) return false;
    if (nm && (APP_HIDE[currentApp] || []).includes(nm)) return true;
    if (nm && currentApp === 'tone' && CONTEXTS.some((c) => nm.includes(c))) {
      if (!TONE_CONTEXT.test(nm)) return true;
      if (P(n, 'setVisible') == null || /Title/.test(nm)) return false;
    }
    if (n.p && CAR_HIDE_TEXT.has(text(textIdOf(n) ?? -1))) return true;
    return P(n, 'setVisible') === 0;
  };
  function walk(n, f, depth = 0) {
    if (!n || typeof n !== 'object' || depth > 30 || hidden(n)) return;
    f(n, depth);
    (n.c || []).forEach((c) => walk(c, f, depth + 1));
  }
  const label = (n) => (n.text != null ? n.text : text(textIdOf(n)));
  const rect = (n) => { const a = n.a || []; return a.length >= 4 && a.slice(0, 4).every((v) => typeof v === 'number') ? a.slice(0, 4) : null; };

  // draws a picture; records it as an editable picture hit
  function drawImg(g, hits, id, x, y, w, h, blend = true, prio = 1) {
    const i = pic(id); if (!ready(i)) return false;
    if (blend) g.globalCompositeOperation = 'screen';
    if (w && h) g.drawImage(i, x, y, w, h); else g.drawImage(i, x, y);
    g.globalCompositeOperation = 'source-over';
    if (hits) hits.push({ type: 'picture', src: typeof id === 'number' ? 'fw' : 'hmi', pic: id, w: i.naturalWidth, h: i.naturalHeight,
      rect: [x, y, w || i.naturalWidth, h || i.naturalHeight], prio });
    return true;
  }
  // draws a firmware text; records it with its text id (null id = composed / run-time text, not editable)
  function drawText(g, hits, s, id, x, y, size, color, align, weight, maxW, type = 'text', extra = {}) {
    const r = txt(g, s, x, y, size, color, align, weight, maxW);
    if (r && hits) hits.push({ type, textId: typeof id === 'number' ? id : null, label: s, rect: r, prio: 3, ...extra });
    return r;
  }

  // values of choice lines / check boxes (emulator session only: on the car they are the unit's settings)
  const VALUES = {};
  const US = /^(mph|miles?|°F|psi|mpg.*|gal.*|12 ?h.*|AM\/PM|English \(US\).*)$/i;
  function choiceIndex(n) {
    const opts = (P(n, 'setContent') || []).map(text), mid = P(n, 'setModelID');
    if (mid != null && VALUES[mid] != null && VALUES[mid] < opts.length) return VALUES[mid];
    const us = opts.findIndex((o) => US.test(o));
    return us >= 0 ? us : 0;
  }
  const checked = (n) => { const mid = P(n, 'setModelID'); return mid != null && VALUES[mid] != null ? !!VALUES[mid] : false; };

  // ------------------------------------------------------------------ the firmware's own chrome (C7 MIB2 High look)
  // Geometry = the widgets of the screen data (SettingsScreenBag2.mainSKSetupMain, SystemScreenBag1.mainGroupsWizard,
  // CarScreenBag9.charismaMain3D): BorderWidgetD4 0,0,800,396; title LabelWidget 250,8,300,50; soft keys 16|587,55|373,
  // 208x44; SubtitleWidgetD4 0,53,800,75; MenuWidgetD4 79,73|123, 50 px lines; ScrollBarWidgetD4 16,68,60,306.
  // Pictures = the unit's own: soft key lines 8000/8005/8119/8124, crumb arrow 8117, line 8118, list arrow 8110,
  // check 8211, scroll arcs 8094-8097, wizard focus box 8229-8231 + notch 8235, ring 8243 + highlight 8242.
  // The background of every 2D screen is black (no background picture is drawn by these screens).
  const TINT = {};
  /** a picture recoloured (white -> color, black stays black, alpha kept): the red Car / drive select theme */
  function tinted(id, color) {
    const k = `${id}|${color}`, i = pic(id);
    if (!ready(i)) return null;
    if (TINT[k] && TINT[k].src === i) return TINT[k].c;
    const c = document.createElement('canvas'); c.width = i.naturalWidth; c.height = i.naturalHeight;
    const x = c.getContext('2d'); x.drawImage(i, 0, 0);
    x.globalCompositeOperation = 'multiply'; x.fillStyle = color; x.fillRect(0, 0, c.width, c.height);
    x.globalCompositeOperation = 'destination-in'; x.drawImage(i, 0, 0);
    TINT[k] = { src: i, c };
    return c;
  }
  function drawPic(g, hits, id, x, y, w, h, o = {}) {
    if (!o.color) return drawImg(g, hits, id, x, y, w, h, o.blend !== false, o.prio ?? 0);
    const c = tinted(id, o.color); if (!c) return false;
    if (o.blend !== false) g.globalCompositeOperation = 'screen';
    g.drawImage(c, x, y, w || c.width, h || c.height); g.globalCompositeOperation = 'source-over';
    if (hits) hits.push({ type: 'picture', src: 'fw', pic: id, w: c.width, h: c.height, rect: [x, y, w || c.width, h || c.height], prio: o.prio ?? 0 });
    return true;
  }
  const LINE = '#d9dbde';
  /** BorderWidgetD4: the white frame round the page; the active top soft key sits in a tab of the frame */
  function drawFrame(g, tab = null, color = LINE) {
    const top = 58, bot = 394, l = 10, r = 790, rad = 12;
    const tx0 = tab === 'tl' ? -20 : 586, tx1 = tab === 'tl' ? 214 : 820, ty = 6;
    g.save(); g.strokeStyle = color; g.lineWidth = 2; g.lineJoin = 'round';
    g.beginPath();
    if (tab === 'tl') {
      g.moveTo(l, bot - rad); g.lineTo(l, ty + rad); g.quadraticCurveTo(l, ty, l + rad, ty);
      g.lineTo(tx1 - 26, ty); g.bezierCurveTo(tx1 - 10, ty, tx1 - 12, top, tx1 + 6, top);
      g.lineTo(r - rad, top); g.quadraticCurveTo(r, top, r, top + rad);
    } else if (tab === 'tr') {
      g.moveTo(l, bot - rad); g.lineTo(l, top + rad); g.quadraticCurveTo(l, top, l + rad, top);
      g.lineTo(tx0 - 6, top); g.bezierCurveTo(tx0 + 12, top, tx0 + 10, ty, tx0 + 26, ty);
      g.lineTo(r - rad, ty); g.quadraticCurveTo(r, ty, r, ty + rad);
    } else {
      g.moveTo(l, bot - rad); g.lineTo(l, top + rad); g.quadraticCurveTo(l, top, l + rad, top);
      g.lineTo(r - rad, top); g.quadraticCurveTo(r, top, r, top + rad);
    }
    g.lineTo(r, bot - rad); g.quadraticCurveTo(r, bot, r - rad, bot); g.lineTo(l + rad, bot); g.quadraticCurveTo(l, bot, l, bot - rad);
    g.stroke(); g.restore();
  }
  // the focus line of a list (CursorBarWidgetD4): white rounded box with a soft glow, dark inside
  function drawCursor(g, x, y, w, h, color = '#f4f4f4') {
    g.save();
    const gr = g.createLinearGradient(0, y, 0, y + h); gr.addColorStop(0, 'rgba(70,72,76,0.55)'); gr.addColorStop(1, 'rgba(20,21,23,0.55)');
    g.fillStyle = gr; g.beginPath(); g.roundRect(x, y, w, h, 6); g.fill();
    g.shadowColor = color; g.shadowBlur = 9; g.strokeStyle = color; g.lineWidth = 2;
    g.beginPath(); g.roundRect(x + 1, y + 1, w - 2, h - 2, 6); g.stroke();
    g.restore();
  }
  // ScrollBarWidgetD4: the curved line at the left of a list (8094-8097 by list height), the visible part brighter
  function drawScrollArc(g, hits, menuY, menuH, n, top, vis) {
    const id = menuH >= 300 ? 8097 : menuH >= 250 ? 8096 : menuH >= 200 ? 8095 : 8094;
    const i = pic(id); if (!ready(i)) return;
    const x = 18, y = menuY - 17;
    g.save(); g.globalCompositeOperation = 'screen'; g.globalAlpha = 0.55; g.drawImage(i, x, y); g.restore();
    if (n > vis) {
      const h = i.naturalHeight, th = Math.max(36, h * vis / n), ty = y + (h - th) * (top / Math.max(1, n - vis));
      g.save(); g.beginPath(); g.rect(x - 4, ty, i.naturalWidth + 8, th); g.clip();
      g.globalCompositeOperation = 'lighter'; g.drawImage(i, x, y); g.drawImage(i, x, y); g.restore();
    } else { g.save(); g.globalCompositeOperation = 'lighter'; g.globalAlpha = 0.6; g.drawImage(i, x, y); g.restore(); }
  }
  /** the page heading under the frame's top line: "<crumb> <8117> <title>" (SubtitleWidgetD4) and line 8118 */
  function drawSubtitle(g, hits, o) {
    let x = 30;
    if (o.crumb) {
      const r = drawText(g, hits, o.crumb, o.crumbId ?? null, x, 88, 22, '#e8e8e8', 'left', 'normal', 300, 'text', o.crumbHit || {});
      x = r ? r[0] + r[2] + 4 : x;
      drawImg(g, hits, 8117, x, 81, 0, 0, true, 0); x += 38;
    }
    drawText(g, hits, o.title, o.titleId ?? null, x, 88, 24, '#f2f2f2', 'left', 'bold', 740 - x, 'title', o.titleHit || {});
    if (!drawImg(g, hits, 8118, 20, 116, 760, 1, true, 0)) { g.fillStyle = '#555'; g.fillRect(20, 116, 760, 1); }
  }
  /** soft keys: on a framed page the top keys are plain labels (the tab holds the active one); bottom keys and
   *  the MENU's top keys have their line pictures */
  function drawSoftkey(g, hits, corner, lab, textId, extra = {}) {
    const tl = corner[0] === 't', left = corner[1] === 'l', framed = extra.framed, color = extra.color;
    if (!(tl && framed)) drawPic(g, hits, tl ? (left ? 8000 : 8005) : (left ? 8119 : 8124), left ? 8 : 596, tl ? 52 : 383, 196, 15, { color });
    const ex = { corner, ...extra }; delete ex.framed; delete ex.color;
    drawText(g, hits, lab, textId, left ? 16 : 784, tl ? 33 : 407, 24, '#ececec', left ? 'left' : 'right', 'normal', 0, 'softkey', ex);
  }
  /** wizard focus label (WizardWidget3D pictures 8229 | 8230 stretched | 8231, notch 8235 under it) */
  function drawWizardFocus(g, cx, cy, tw, color = null) {
    const w = Math.max(60, tw + 40), x = Math.round(cx - w / 2), y = Math.round(cy - 38);
    const pc = (id) => (color ? tinted(id, color) : (ready(pic(id)) ? pic(id) : null));
    const a = pc(8229), m = pc(8230), b = pc(8231), n = pc(8235);
    if (!a || !m || !b) {
      g.save(); g.fillStyle = 'rgba(0,0,0,0.8)'; g.strokeStyle = color || '#f2f2f2'; g.lineWidth = 2; g.shadowColor = color || '#fff'; g.shadowBlur = 10;
      g.beginPath(); g.roundRect(x + 12, cy - 20, w - 24, 40, 5); g.fill(); g.stroke(); g.restore(); return;
    }
    g.drawImage(a, x - 8, y); g.drawImage(m, x + 23, y, w - 46, 76); g.drawImage(b, x + w - 23, y);
    if (n) { g.save(); g.globalCompositeOperation = 'screen'; g.drawImage(n, Math.round(cx - 7), y + 58); g.restore(); }
  }
  /** the bright segment of a wizard ring at angle deg (the wlc's highlight angle) on ellipse e, fading to both ends */
  function drawRingHighlight(g, e, deg, width, color = '#ffffff') {
    const th = deg * Math.PI / 180, span = Math.max(0.25, width / e.rx) * 0.75, N = 28;
    g.save(); g.lineCap = 'round'; g.shadowColor = color; g.shadowBlur = 8; g.strokeStyle = color;
    for (let k = -N; k < N; k++) {
      const a0 = th + span * k / N / 2, a1 = th + span * (k + 1) / N / 2, s = Math.sin((a0 + a1) / 2);
      g.globalAlpha = Math.max(0, 1 - Math.abs(k + 0.5) / N) ** 0.7;
      g.lineWidth = (e.thin || 1.5) + (e.thick || 4) * Math.max(0, s);
      g.beginPath(); g.ellipse(e.cx, e.cy, e.rx, e.ry, 0, a0, a1); g.stroke();
    }
    g.restore();
  }

  // ------------------------------------------------------------------ list page in the stock Setup MMI look
  // (used by the firmware lists and by OEMUnlocker's own pages, which render with stock widgets: CONFIG_FORMATS 6.6)
  function drawListPage(g, hits, o) {
    const { title, titleId = null, crumb = '', lines, sel, top } = o;
    const head = o.head || { title: 'Menu', tl: 'Time', tr: 'Setup MMI', tab: 'tr' };
    drawFrame(g, head.tab);
    if (head.title) drawText(g, hits, head.title, head.titleId ?? null, 400, 33, 26, '#f2f2f2', 'center', 'bold', 0, 'text', { why: 'Title of the stock screen the page sits in.' });
    if (head.tl) drawSoftkey(g, hits, 'tl', head.tl, null, { framed: true, why: 'Stock soft key of the screen the page sits in.' });
    if (head.tr) drawSoftkey(g, hits, 'tr', head.tr, null, { framed: true, why: 'Stock soft key of the screen the page sits in.' });
    drawSubtitle(g, hits, { crumb, crumbId: o.crumbId, crumbHit: o.crumbHit, title, titleId, titleHit: o.titleHit });
    const y0 = 148;
    drawScrollArc(g, hits, 123, 250, lines.length, top, 5);
    for (let i = top; i < Math.min(lines.length, top + 5); i++) {
      const l = lines[i], y = y0 + (i - top) * 50, f = i === sel;
      if (f && !l.disabled) drawCursor(g, 41, y - 24, 739, 48);
      g.globalAlpha = l.disabled ? 0.45 : 1;
      let x = 79;
      if (l.check != null) {
        g.strokeStyle = '#eee'; g.lineWidth = 1.5; g.strokeRect(x, y - 11, 22, 22);
        if (l.check) drawImg(g, hits, 8211, x, y - 11, 22, 21, true, 0);
        x += 36;
      }
      const r = drawText(g, hits, l.label, l.textId ?? null, x, y, 24, f ? '#fff' : '#e8e8e8', 'left', 'normal', 560 - (x - 79), 'line', { line: l, index: i });
      if (r && hits) hits[hits.length - 1].rect = [41, y - 24, 739, 48];
      if (l.arrow) drawImg(g, hits, 8110, 740, y - 8, 17, 17, true, 0);
      if (l.value) drawText(g, hits, l.value, l.valueId ?? null, 760, y, 21, f ? '#fff' : '#b4b8be', 'right', 'normal', 260, 'text', l.valueHit || {});
      if (l.flag) { g.strokeStyle = l.flag; g.lineWidth = 2; g.strokeRect(43, y - 22, 735, 44); }
      g.globalAlpha = 1;
    }
  }
  function drawBackground(g) {
    g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
  }

  // ------------------------------------------------------------------ one firmware app screen (state machine runner)
  function fwApp(entry, opts = {}) {
    let pos = typeof entry === 'string' ? EXPORTS[entry] : entry;
    const history = [];
    let tree = null, lines = [], keys = [], sel = 0, top = 0, title = '', titleId = null, note = '', popup = null;
    let subtitle = '', subtitleId = null, crumb = '', crumbId = null, menus = [], extras = [], live = [], glass = 0, framed = false, menuRect = null, vis = 5;
    const self = {
      kind: 'fw', softkeys: {}, corner: {}, app: null, screenId: null, bag: '', transparent: false, entry,
      get where() { return pos ? `${pos.app} state ${pos.id}${self.screenId != null ? ` · screen ${self.screenId} ${self.bag}` : ''}` : 'no state'; },
      get lineLabels() { return lines.map(label); },
      async start() { if (!tree) await go(pos, false); },
      turn(d) {
        if (popup) { popup.sel = Math.max(0, Math.min(popup.opts.length - 1, popup.sel + d)); return; }
        if (!lines.length) return;
        sel = Math.max(0, Math.min(lines.length - 1, sel + d)); if (sel < top) top = sel; if (sel >= top + vis) top = sel - vis + 1;
      },
      press() {
        if (popup) { const p = popup; popup = null; p.pick(p.sel); return; }
        const l = lines[sel]; if (!l) return;
        if (l.action) { l.action(); return; }
        if (/ComboBox/.test(l.t) && (P(l, 'setContent') || []).length) {
          const mid = P(l, 'setModelID');
          popup = { opts: P(l, 'setContent'), sel: choiceIndex(l), pick: (k) => { if (mid != null) VALUES[mid] = k; } };
          return;
        }
        if (/CheckBox/.test(l.t)) { const mid = P(l, 'setModelID'); if (mid != null) VALUES[mid] = checked(l) ? 0 : 1; }
        const ev = P(l, 'setEvent');
        if (typeof ev === 'number') send(ev); else note = `${label(l)}: no action in the firmware data for this line`;
      },
      back() { if (popup) { popup = null; return true; } return send(HK.HK_RETURN, true); },
      sendEvent(ev) { return send(ev); },
      async pressLabel(t) {
        const want = String(t).toLowerCase().replace(/\s+/g, ' ').trim();
        const i = lines.findIndex((l) => label(l).toLowerCase().replace(/\s+/g, ' ').trim() === want);
        if (i < 0) return false;
        sel = i; const ev = P(lines[i], 'setEvent'); if (typeof ev !== 'number') return false;
        await sendAsync(ev); return true;
      },
      // re-read the current screen's widget tree (data reloaded after a save): the user stays where they are
      async reload() {
        if (self.app == null || self.screenId == null) return;
        const it = (await screens(self.app))[String(self.screenId)];
        const keepSel = sel, keepTop = top;
        tree = it ? it.root : null; build();
        sel = Math.min(keepSel, Math.max(0, lines.length - 1)); top = Math.min(keepTop, sel);
      },
      rebuild() { const s = sel, t = top; build(); sel = Math.min(s, Math.max(0, lines.length - 1)); top = Math.min(t, sel); },
      draw(g, hits) { render(g, hits); },
      get sel() { return sel; },
    };
    async function sendAsync(ev) {
      const f = findTransition(pos.app, pos.id, ev);
      if (f && f.tr && f.tr.targets.length) { const next = pick(pos.app, f.tr); if (next) await go(next); }
    }
    async function go(target, push = true) {
      if (!target) { note = 'entry state not found in the firmware data'; return; }
      const r = settle(target.app, target.id);
      if (push && pos) history.push({ pos, sel, top });
      pos = r.at; note = '';
      const scr = r.screen ? (await screens(r.screen.app))[String(r.screen.id)] : null;
      tree = scr ? scr.root : null;
      self.app = r.screen ? r.screen.app : null;
      self.screenId = r.screen ? r.screen.id : null;
      self.bag = scr ? (scr.bag || '').split('.').pop() : '';
      build();
      if (opts.onScreen) opts.onScreen(self);
    }
    function send(ev, isBack = false) {
      if (!pos) { if (isBack && opts.onExit) opts.onExit(); return true; }
      const f = findTransition(pos.app, pos.id, ev);
      if (f && f.tr && f.tr.targets.length) {
        const back = f.tr.tflags.some((x) => x & 32);
        if (back && history.length) { const h = history.pop(); go(h.pos, false).then(() => { sel = Math.min(h.sel, Math.max(0, lines.length - 1)); top = Math.min(h.top, sel); }); return true; }
        const next = pick(pos.app, f.tr);
        if (next) {
          // a hard key / MENU target outside this app: the emulator's own navigation takes it (opts.onLeave)
          if (opts.onLeave && opts.onLeave(next)) return true;
          go(next); return true;
        }
      }
      if (isBack) {
        if (history.length) { const h = history.pop(); go(h.pos, false).then(() => { sel = Math.min(h.sel, Math.max(0, lines.length - 1)); top = Math.min(h.top, sel); }); return true; }
        if (opts.onExit) opts.onExit();
        return true;
      }
      note = `event ${ev}: not handled by the firmware state machine here`;
      return false;
    }
    const firstText = (n) => { let s = null; walk(n, (c) => { if (!s && label(c)) s = c; }); return s; };
    const named = (n) => P(n, 'setWidgetName') || '';
    function toCorner(k) { k = k.toUpperCase(); return (k[0] === 'N' ? 't' : 'b') + (k[1] === 'W' ? 'l' : 'r'); }
    function build() {
      currentApp = self.app || '';
      lines = []; keys = []; title = ''; titleId = null; subtitle = ''; subtitleId = null; crumb = ''; crumbId = null;
      sel = 0; top = 0; menus = []; extras = []; live = []; glass = 0; framed = false; menuRect = null; vis = 5;
      self.softkeys = {}; self.corner = {}; self.transparent = false;
      if (!tree) return;
      const models = P(tree, 'setModelIDs'), evs = P(tree, 'setEventIDs');
      walk(tree, (n) => { if (/BorderWidget3D/.test(n.t)) glass = P(n, 'setGlassPlateWidth') || 504; if (/BorderWidget/.test(n.t)) framed = true; });
      walk(tree, (n) => {
        const nm = named(n);
        const km = /^sk(NW|NE|SW|SE)/i.exec(nm);
        if (km && /SoftKey|Container|Button/.test(n.t) && !keys.some((k) => k.corner === toCorner(km[1]))) {
          const ln = firstText(n);
          let ev = P(n, 'setEvent');
          if (typeof ev !== 'number') walk(n, (c) => { if (typeof ev !== 'number' && typeof P(c, 'setEvent') === 'number') ev = P(c, 'setEvent'); });
          const mi = Array.isArray(models) && Array.isArray(evs) ? models.indexOf(P(n, 'setModelID')) : -1;
          if (mi >= 0) ev = evs[mi];
          const corner = toCorner(km[1]);
          keys.push({ n, corner, lab: ln ? label(ln) : '', id: ln ? textIdOf(ln) : null, ev });
          if (ln) { self.softkeys[corner] = label(ln); if (typeof ev === 'number') self.corner[corner] = () => send(ev); }
        }
        if (/^(title|titleLine|titleChoice)$/.test(nm) && !title) { const t = firstText(n); if (t) { title = label(t); titleId = textIdOf(t); } }
        if (nm === 'subtitleText' && !subtitle) { subtitle = label(n); subtitleId = textIdOf(n); }
        if (nm === 'breadcrumbText' && !crumb) { crumb = label(n); crumbId = textIdOf(n); }
        if (/MenuWidget|ListWidget|MixedList|SideBarMenu/.test(n.t)) { menus.push(n); if (!menuRect && /MenuWidget/.test(n.t) && rect(n)) menuRect = rect(n); }
        const r = rect(n);
        if (r && LIVE_RE.test(n.t) && r[2] > 20 && r[3] > 10) live.push({ n, r });
      });
      for (const m of menus) for (const c of m.c || []) if (!hidden(c) && !/ScrollBar|CursorBar/.test(c.t) && label(c)) lines.push(c);
      if (!menus.length) walk(tree, (n) => { if (INTERACTIVE.test(n.t) && label(n)) lines.push(n); });
      // lines OEMUnlocker's runtime adds to this screen: [{text, action, before, hit}]
      if (opts.inject) for (const x of opts.inject(self) || []) {
        const at = x.beforeLast ? lines.length - 1 : x.before ? lines.findIndex((l) => label(l) === x.before) : -1;
        const n = { t: 'SubmenuWidget', text: x.text, action: x.action, injected: x };
        if (at >= 0) lines.splice(at, 0, n); else lines.push(n);
      }
      const inLine = new Set(); lines.forEach((l) => walk(l, (c) => inLine.add(c)));
      const inKey = new Set(); keys.forEach((k) => walk(k.n, (c) => inKey.add(c)));
      walk(tree, (n) => {
        if (inLine.has(n) || inKey.has(n)) return;
        const nm = named(n); if (/^(title|titleLine|subtitleText|breadcrumbText|statusBarStub)/.test(nm)) return;
        const r = rect(n);
        if (r && /Rotary|Range|Slider|Balance|Progress/.test(n.t) && !/Action/.test(n.t)) extras.push({ n, r, dial: true });
        else if (r && /Label|Text|Multiline/.test(n.t) && label(n)) extras.push({ n, r, s: label(n), id: textIdOf(n) });
      });
      // Car screens with a 3D (glass) panel are drawn see-through over the 3D car on the unit
      self.transparent = self.app === 'car' && !!glass;
      self.glass = glass; self.framed = framed;
      if (menuRect && !glass && menuRect[1] > 40 && menuRect[1] < 200) vis = Math.max(3, Math.min(6, Math.floor(menuRect[3] / 50)));
      self.keyInfo = keys.map((k) => ({ corner: k.corner, lab: k.lab, id: k.id, ev: k.ev }));
      self.titleInfo = { title, titleId, subtitle, subtitleId };
      self.wizard = false; walk(tree, (n) => { if (/WizardWidget/.test(n.t)) self.wizard = true; });
      if (opts.onBuild) opts.onBuild(self);
    }
    function render(g, hits) {
      currentApp = self.app || '';
      if (!self.transparent) drawBackground(g);
      if (!tree) {
        txt(g, 'No screen for this state in the firmware data', 400, 220, 20, '#bbb', 'center');
        txt(g, self.where, 400, 250, 14, '#777', 'center');
        if (note) txt(g, note, 400, 280, 14, '#aab', 'center');
        return;
      }
      if (self.app === 'navi') {        // the map is a separate live layer of the navigation, not screen data
        txt(g, 'Map: drawn live by the navigation (not emulated)', 400, 250, 16, '#5d6675', 'center');
        if (hits) hits.push({ type: 'live', rect: [0, 64, W, 366], prio: -1, why: 'The map is drawn live by the navigation system; it is not part of the screen data and cannot be edited.' });
      }
      const pageTitle = subtitle || title;
      if (glass) {
        g.save(); g.beginPath(); g.roundRect(6, 74, Math.min(glass, 520) - 114, 330, 10); g.clip();
        const gg = g.createLinearGradient(0, 74, 0, 404); gg.addColorStop(0, 'rgba(118,124,136,0.55)'); gg.addColorStop(1, 'rgba(38,42,50,0.72)');
        g.fillStyle = gg; g.fillRect(0, 0, W, H); g.restore();
      }
      walk(tree, (n) => {
        const r = rect(n);
        if (/ImageWidget|ChoiceImageWidget|DecoratorWidget/.test(n.t) && r) {
          const b = P(n, 'setBitmaps') || P(n, 'setBitmap'); const id = Array.isArray(b) ? b.find((x) => typeof x === 'number' && x > 8047) : b;
          if (id) drawImg(g, hits, id, r[0], r[1], r[2], r[3], true, 1);
        }
      });
      for (const L of live) {
        const [x, y, w, h] = L.r;
        g.save(); g.setLineDash([4, 4]); g.strokeStyle = '#3c4350'; g.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1); g.restore();
        if (hits) hits.push({ type: 'live', rect: L.r, prio: 0, why: `${L.n.t}: its content is live data at run time (not in the firmware data); not editable.` });
      }
      if (glass) {
        drawText(g, hits, title || pageTitle, title ? titleId : subtitleId, 400, 33, 27, '#ff3a1a', 'center', 'normal', 0, 'title');
        g.fillStyle = '#c9ccd2'; g.fillRect(0, 63, W, 1);
        if (subtitle && subtitle !== title) drawText(g, hits, subtitle, subtitleId, 26, 100, 22, '#f2f2f2', 'left', 'normal', 360, 'title');
      } else {
        if (framed) drawFrame(g, opts.tab || null);
        if (title) drawText(g, hits, title, titleId, 400, 33, 26, '#f2f2f2', 'center', 'bold', 0, 'title');
        if (subtitle || crumb) drawSubtitle(g, hits, { crumb, crumbId, title: subtitle, titleId: subtitleId });
      }
      const used = [];
      for (const e of extras) {
        const key = `${Math.round(e.r[0] / 20)},${Math.round(e.r[1] / 20)}`;
        if (!e.dial) { if (used.includes(key)) continue; used.push(key); }
        const [x, y, w, h] = e.r;
        if (e.dial) {
          const cx = x + w / 2, cy = y + h / 2, rr = Math.max(4, Math.min(w, h) / 2 - 20);
          g.strokeStyle = '#555'; g.lineWidth = 6; g.beginPath(); g.arc(cx, cy, rr, Math.PI * 0.75, Math.PI * 2.25); g.stroke();
          g.strokeStyle = '#e8e8e8'; g.beginPath(); g.arc(cx, cy, rr, Math.PI * 0.75, Math.PI * 1.5); g.stroke();
          if (hits) hits.push({ type: 'live', rect: e.r, prio: 0, why: `${e.n.t}: a control whose value is live data; not editable.` });
        } else if (lines.length === 0 || y > 380 || y < 120 || x > 420) {
          drawText(g, hits, e.s, e.id, x + 4, y + Math.min(h, 40) / 2, 20, '#e0e0e0', 'left', 'normal', Math.max(80, w));
        }
      }
      const x0 = glass ? 26 : (menuRect ? menuRect[0] : 79), wmax = glass ? 330 : 600;
      const y0 = glass ? 140 : (menuRect && menuRect[1] > 40 && menuRect[1] < 200 ? menuRect[1] + 25 : 148);
      if (!glass && lines.length) drawScrollArc(g, hits, y0 - 25, vis * 50, lines.length, top, vis);
      for (let i = top; i < Math.min(lines.length, top + vis); i++) {
        const n = lines[i], y = y0 + (i - top) * 50, f = i === sel;
        if (f) {
          if (glass) { g.save(); g.shadowColor = '#ff3a1a'; g.shadowBlur = 10; g.strokeStyle = '#ff3a1a'; g.lineWidth = 3; g.beginPath(); g.roundRect(4, y - 24, Math.min(glass, 520) - 110, 48, 5); g.stroke(); g.restore(); }
          else drawCursor(g, 41, y - 24, 739, 48);
        }
        const lab = label(n), id = textIdOf(n);
        const lineRect = glass ? [4, y - 24, Math.min(glass, 520) - 110, 48] : [41, y - 24, 739, 48];
        const hx = { line: n.injected || null, index: i, lineRect };
        let r;
        if (/CheckBox/.test(n.t)) {
          g.strokeStyle = '#eee'; g.lineWidth = 1.5; g.strokeRect(x0, y - 11, 22, 22);
          if (checked(n)) drawImg(g, hits, 8211, x0, y - 11, 22, 21, true, 0);
          r = drawText(g, hits, lab, id, x0 + 36, y, 24, f ? '#fff' : '#e8e8e8', 'left', 'normal', wmax - 40, 'line', hx);
        } else {
          r = drawText(g, hits, lab, id, x0, y, glass ? 24 : 24, f ? '#fff' : '#e8e8e8', 'left', 'normal', wmax - 40, 'line', hx);
          if (/Submenu/.test(n.t)) drawImg(g, hits, 8110, x0 + wmax + 4, y - 8, 17, 17, true, 0);
          if (/ComboBox|ChoiceLabel/.test(n.t)) {
            const cs = P(n, 'setContent') || [];
            const ci = choiceIndex(n);
            drawText(g, hits, cs.length ? text(cs[ci]) : '—', cs.length ? cs[ci] : null, x0 + wmax + 20, y, 20, f ? '#fff' : '#a9adb3', 'right', 'normal', 260);
          }
          if (/RotaryAction/.test(n.t)) { g.fillStyle = '#555'; g.fillRect(x0 + wmax - 140, y - 3, 140, 6); g.fillStyle = '#ddd'; g.fillRect(x0 + wmax - 140, y - 3, 70, 6); }
        }
        if (n.injected && n.injected.flag) { g.strokeStyle = n.injected.flag; g.lineWidth = 2; g.strokeRect(lineRect[0] + 2, lineRect[1] + 2, lineRect[2] - 4, lineRect[3] - 4); }
        if (r && hits && n.injected) hits[hits.length - 1].rect = lineRect;
      }
      if (glass && lines.length > 5) {
        const h = Math.max(30, 240 * 5 / lines.length), t = 132 + (240 - h) * (top / Math.max(1, lines.length - 5));
        g.fillStyle = '#222'; g.fillRect(386, 132, 3, 240); g.fillStyle = '#9a9a9a'; g.fillRect(386, t, 3, h);
      }
      if (!lines.length && menus.length) {
        txt(g, '(list filled at run time: no entries in the emulator)', 400, 230, 16, '#777', 'center');
        if (hits) hits.push({ type: 'live', rect: [41, 125, 739, 250], prio: 0, why: 'This list is filled at run time (stations, contacts, files...). Its entries are not in the firmware data.' });
      }
      for (const k of keys) if (k.lab) drawSoftkey(g, hits, k.corner, k.lab, k.id, { framed: framed && !glass, color: glass ? '#ff3a1a' : null });
      if (popup) {
        const n = popup.opts.length, vis = Math.min(n, 6), h = vis * 40 + 16, x = 360, y = Math.max(60, Math.min(H - 70 - h, 140));
        g.fillStyle = 'rgba(0,0,0,0.85)'; g.fillRect(x - 10, y - 8, 430, h + 16);
        if (!drawImg(g, hits, 8133, x, y, 410, h, false, 0)) { g.fillStyle = '#3c3c42'; g.fillRect(x, y, 410, h); }
        const t0 = Math.max(0, Math.min(n - vis, popup.sel - 2));
        for (let i = t0; i < t0 + vis; i++) {
          const yy = y + 8 + (i - t0) * 40 + 20;
          if (i === popup.sel) { g.fillStyle = '#d8d8d8'; g.fillRect(x + 4, yy - 18, 402, 36); }
          drawText(g, hits, text(popup.opts[i]), popup.opts[i], x + 16, yy, 21, i === popup.sel ? '#000' : '#e8e8e8', 'left', 'normal', 380);
        }
      }
      if (self.wizard && lines.length) txt(g, 'Wizard ring shown as a list; which entries the car offers is decided at run time', 400, 424, 13, '#8a93a3', 'center');
      if (note) txt(g, note, 400, 412, 14, '#aab', 'center');
    }
    return self;
  }

  async function loadAll() { missing.length = 0; await Promise.all([loadTexts(), loadStates(), loadMisc()]); dispatcher = null; }
  /** After a save: texts, screens and pictures again (cache-busted by the new plan checksum in url()). */
  async function reload() {
    await loadTexts();
    await loadMisc();
    for (const k of Object.keys(SCREENS)) delete SCREENS[k];
    for (const k of Object.keys(IMG)) delete IMG[k];
  }
  await loadAll();
  return { SM, EXPORTS, HK, APPS, MODULE, missing, screens, reload, text, rawText, pic, ready, settle, findTransition, hardkeyTarget,
    fwApp, drawListPage, drawSoftkey, drawBackground, drawImg, drawText, txt, choiceIndex, label, textIdOf, P,
    drawFrame, drawCursor, drawSubtitle, drawScrollArc, drawWizardFocus, drawRingHighlight, drawPic, tinted };
}
