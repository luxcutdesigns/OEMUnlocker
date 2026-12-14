// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// The config files the plan installs, read with EXACTLY the unit runtime's rules (unit/CONFIG_FORMATS.md v1):
// magic first line, KV / JSON format, defaults, action vocabulary and availability, pages.json tree build and limits.
// Where the runtime ignores something, so does the emulator (and says why in `notes`).

export const MARK = '7.wolslaeR';
const MAX = 256 * 1024;

// ---------------------------------------------------------------- 1. common: magic line
/** -> {ok, body, why}. A file whose first line is not the magic line is ignored entirely (as if missing). */
export function stripMagic(raw) {
  if (raw == null) return { ok: false, missing: true, why: 'not installed' };
  if (raw.length > MAX) return { ok: false, why: 'file ignored: bigger than 256 KiB' };
  let s = raw.charCodeAt(0) === 0xfeff ? raw.slice(1) : raw;
  const nl = s.indexOf('\n');
  const first = (nl < 0 ? s : s.slice(0, nl)).replace(/\r$/, '').trim();
  if (first !== MARK) return { ok: false, why: 'file ignored: no magic line' };
  return { ok: true, body: nl < 0 ? '' : s.slice(nl + 1) };
}
// 1.1 KV format
export function parseKV(body) {
  const kv = {};
  for (let line of body.split('\n')) {
    line = line.replace(/\r$/, '');
    const t = line.trim();
    if (!t || t[0] === '#') continue;
    const i = line.indexOf('='); if (i < 0) continue;
    const k = line.slice(0, i).trim(); if (!/^[A-Z0-9_]+$/.test(k)) continue;
    kv[k] = line.slice(i + 1).trim();
  }
  return kv;
}
const flag = (v, d) => (v == null ? d : /^(1|on|yes|true)$/i.test(v));
const num = (v, d) => (v != null && /^-?\d+$/.test(v.trim()) ? parseInt(v, 10) : d);
const list = (v, d) => (v == null ? d : v.split(/[\s,]+/).filter(Boolean));

// ---------------------------------------------------------------- 3.1 action vocabulary
export const ACTION_IDS = ['stock', 'none', 'efficiency', 'comfort', 'auto', 'dynamic', 'individual', 'nextmode', 'rsfocus',
  'ds1page', 'cockpit', 'cockpitscreen', 'logging', 'btmedia', 'usbmedia'];   // v109: cockpitscreen
const NAMES = { stock: 'Stock', none: 'Nothing', efficiency: 'Efficiency', comfort: 'Comfort', auto: 'Auto', dynamic: 'Dynamic',
  individual: 'Individual', nextmode: 'Next drive mode', rsfocus: 'RS Focus', ds1page: 'Dyno Spectrum', cockpit: 'Cockpit gauges',
  logging: 'DS1 logging', btmedia: 'Bluetooth media', usbmedia: 'USB media', cockpitscreen: 'Cockpit screen' };
const NEEDS = { ds1page: 'DS1_APP', logging: 'DS1_APP', cockpit: 'DS1_COCKPIT', cockpitscreen: 'DS1_COCKPIT' };

// ---------------------------------------------------------------- load all files of the virtual unit
/** fetchText(name) -> string | null (404). Returns the runtime's view of the installed config. */
export async function loadConfig(fetchText) {
  const [fRaw, tRaw, dRaw, pRaw, cRaw] = await Promise.all(['features.conf', 'touchpad.conf', 'ds1.conf', 'pages.json', 'carlook_menu.conf'].map(fetchText));
  const C = { files: {}, notes: [] };
  const file = (name, raw) => { const r = stripMagic(raw); C.files[name] = r.ok ? 'installed' : r.why; if (!r.ok && !r.missing) C.notes.push(`${name}: ${r.why}`); return r; };

  // 2. features.conf: no file = every feature off
  const fr = file('features.conf', fRaw);
  const fk = fr.ok ? parseKV(fr.body) : {};
  const F = {};
  for (const k of ['DS1_APP', 'DS1_COCKPIT', 'TOUCHPAD', 'BUTTONS', 'CUSTOMIZE_CAR', 'CARLOOK_IN_SETUP', 'RS_MODE', 'PAGES', 'AIR_RIDE', 'HEATED_WHEEL']) F[k] = flag(fk[k], false);
  if (F.DS1_COCKPIT && !F.DS1_APP) { F.DS1_COCKPIT = false; C.notes.push('features.conf: DS1_COCKPIT needs DS1_APP (off)'); }
  C.features = F;

  // 3. touchpad.conf
  const tr = file('touchpad.conf', tRaw);
  const tk = tr.ok ? parseKV(tr.body) : {};
  const T = {
    ENABLED: flag(tk.ENABLED, true), SWIPES: flag(tk.SWIPES, true), STEP: num(tk.STEP, 16), POPUP: flag(tk.POPUP, true),
    NO_PRESET_POPUP: flag(tk.NO_PRESET_POPUP, true), HIDE_POPUPS: list(tk.HIDE_POPUPS, ['230000']).map(Number),
    BACK_KEY: num(tk.BACK_KEY, 15), STAR_HOLD_MS: Math.max(300, num(tk.STAR_HOLD_MS, 1000)), BTN_STAR_CODES: list(tk.BTN_STAR_CODES, ['50', '51']).map(Number),
    RS_FOCUS_PROFILE: num(tk.RS_FOCUS_PROFILE, 7), RS_FOCUS_ESC: (tk.RS_FOCUS_ESC || 'sport').toLowerCase(),
  };
  for (let n = 1; n <= 6; n++) T['FIELD' + n] = (tk['FIELD' + n] || 'stock').trim().toLowerCase();
  T.BTN_STAR_PRESS = (tk.BTN_STAR_PRESS || 'stock').trim().toLowerCase();
  T.BTN_STAR_HOLD = (tk.BTN_STAR_HOLD || 'rsfocus').trim().toLowerCase();
  C.touchpad = T;

  // 4. ds1.conf
  const dr = file('ds1.conf', dRaw);
  const dk = dr.ok ? parseKV(dr.body) : {};
  C.ds1 = { LAUNCH_MODE: (dk.LAUNCH_MODE || 'button').toLowerCase() === 'app' ? 'app' : 'button', SSID: dk.SSID || '', HOST: dk.HOST || '192.168.4.1' };

  C.ds1.UNITS = (dk.UNITS || 'us').toLowerCase() === 'metric' ? 'metric' : 'us';   // v109

  // 5b. carlook_menu.conf (v109: Setup MMI > Customize Car, needs CUSTOMIZE_CAR + CARLOOK_IN_SETUP): group + choice names
  C.carlook = [];
  if (cRaw != null) {
    const cr = file('carlook_menu.conf', cRaw);
    if (cr.ok) for (const ln of cr.body.split('\n')) {
      if (ln.startsWith('GROUP ')) C.carlook.push({ name: ln.slice(6).trim(), choices: [] });
      else if (ln.startsWith('CHOICE ') && C.carlook.length) C.carlook[C.carlook.length - 1].choices.push(ln.slice(7).trim());
    }
    if (cr.ok && !(F.CUSTOMIZE_CAR && F.CARLOOK_IN_SETUP)) C.notes.push('carlook_menu.conf installed but features.conf has no CUSTOMIZE_CAR=1 + CARLOOK_IN_SETUP=1: no Customize Car line');
  }

  // 6. pages.json (needs PAGES)
  const pr = file('pages.json', pRaw);
  C.pages = { entries: [], byId: {}, order: [] };
  if (pr.ok) {
    let j = null;
    try { j = JSON.parse(pr.body); } catch (e) { C.files['pages.json'] = 'file ignored: JSON parse error'; C.notes.push(`pages.json: parse error (${e.message})`); }
    if (j && !F.PAGES) C.notes.push('pages.json installed but features.conf has no PAGES=1: the runtime shows no pages');
    else if (j) C.pages = buildPages(j, C);
  }
  return C;
}

/** availability of an action on this car/package (3.1). page:<id> needs PAGES and the page. */
export function actionAvailable(C, a) {
  if (!a) return false;
  if (a.startsWith('page:')) return !!(C.features.PAGES && C.pages.byId[a.slice(5)]);
  if (!ACTION_IDS.includes(a)) return false;
  return !NEEDS[a] || !!C.features[NEEDS[a]];
}
/** on-screen name (popup, option lists) */
export function actionName(C, a) {
  if (!a) return 'Stock';
  if (a.startsWith('page:')) { const p = C.pages.byId[a.slice(5)]; return p ? p.title : a; }
  if (a === 'individual' && C.features.RS_MODE) return 'RS Mode';
  return NAMES[a] || a;
}
/** the action as the runtime will run it: unavailable / unknown = stock */
export function effectiveAction(C, a) {
  a = String(a || 'stock').trim().toLowerCase();
  return actionAvailable(C, a) ? { id: a, ok: true } : { id: 'stock', ok: a === 'stock', asked: a, why: a === 'stock' ? '' : 'stock (not in this package)' };
}

const cut = (s) => { s = String(s ?? ''); return s.length > 60 ? s.slice(0, 59) + '…' : s; };
const PAGE_ID = /^[a-z0-9_]{1,24}$/;

// 6.x: build the page tree exactly as the runtime does
function buildPages(j, C) {
  const out = { entries: [], byId: {}, order: [] };
  if (!j || typeof j !== 'object' || j.schema !== 'oemu.pages/1') { C.files['pages.json'] = 'file ignored: schema is not oemu.pages/1'; C.notes.push('pages.json: schema is not oemu.pages/1'); return out; }
  if (!Array.isArray(j.entries) || !Array.isArray(j.pages)) { C.files['pages.json'] = 'file ignored: entries/pages missing'; return out; }
  const defs = {};
  for (const p of j.pages.slice(0, 32)) {
    if (!p || typeof p !== 'object' || typeof p.id !== 'string' || !PAGE_ID.test(p.id)) { C.notes.push(`pages.json: page ${JSON.stringify(p && p.id)} ignored (bad id)`); continue; }
    if (defs[p.id]) { C.notes.push(`pages.json: duplicate page id ${p.id} ignored`); continue; }
    defs[p.id] = p;
  }
  const used = new Set();
  const build = (id) => {          // depth-first pre-order; the first reference keeps the page
    const d = defs[id]; if (!d || used.has(id)) return null;
    used.add(id);
    const page = { id, title: cut(d.title != null && d.title !== '' ? d.title : id), items: [] };
    out.byId[id] = page; out.order.push(id);
    const raw = Array.isArray(d.items) ? d.items.slice(0, 40) : [];
    for (const it of raw) {
      const item = checkItem(it, C, build);
      if (item) page.items.push(item);
    }
    if (!page.items.length) page.items.push({ kind: 'info', label: '(empty)', synthetic: true });
    return page;
  };
  for (const e of j.entries.slice(0, 8)) {
    if (!e || e.where !== 'setup') { if (e && e.where) C.notes.push(`pages.json: entry where="${e.where}" ignored (only "setup" in v1)`); continue; }
    if (typeof e.label !== 'string' || typeof e.page !== 'string') continue;
    const pg = build(e.page);
    if (!pg) { C.notes.push(`pages.json: entry "${e.label}" not shown (page ${e.page} missing or already used)`); continue; }
    out.entries.push({ label: cut(e.label), page: e.page });
  }
  return out;
}
function checkItem(it, C, build) {
  if (!it || typeof it !== 'object' || typeof it.label !== 'string') return null;
  const label = cut(it.label);
  const F = C.features;
  switch (it.kind) {
    case 'page': {
      if (typeof it.page !== 'string') return null;
      const pg = build(it.page);
      return pg ? { kind: 'page', label, page: it.page, src: it } : null;
    }
    case 'action': {
      const a = String(it.action || '').trim().toLowerCase();
      if (!a || a.startsWith('page:') || !actionAvailable(C, a)) return null;
      return { kind: 'action', label, action: a, src: it };
    }
    case 'toggle': {
      if (it.action != null) {
        const a = String(it.action).trim().toLowerCase();
        if (!['cockpit', 'logging'].includes(a) || !actionAvailable(C, a)) return null;
        return { kind: 'toggle', label, action: a, src: it };
      }
      if (typeof it.key === 'string' && /^user\.[A-Z0-9_]{1,24}$/.test(it.key) && F.PAGES) return { kind: 'toggle', label, key: it.key, src: it };
      return null;
    }
    case 'choice': {
      const key = typeof it.key === 'string' ? it.key : '';
      if (!Array.isArray(it.options)) return null;
      let opts = [];
      const tp = /^touchpad\.(FIELD[1-6]|BTN_STAR_PRESS|BTN_STAR_HOLD)$/.exec(key);
      if (tp) {
        const k = tp[1];
        if (/^FIELD/.test(k) && !F.TOUCHPAD) return null;
        if (k === 'BTN_STAR_PRESS' && (!F.BUTTONS || F.HEATED_WHEEL)) return null;
        if (k === 'BTN_STAR_HOLD' && !F.BUTTONS) return null;
        for (const o of it.options) {
          const v = String(typeof o === 'object' && o ? o.value : o).trim().toLowerCase();
          if (v.startsWith('page:') || !(v === 'stock' || v === 'none' || actionAvailable(C, v))) continue;
          if (opts.some((x) => x.value === v)) continue;
          opts.push({ value: v, label: typeof o === 'object' && o && o.label ? cut(o.label) : actionName(C, v) });
        }
      } else if (/^user\.[A-Z0-9_]{1,24}$/.test(key) && F.PAGES) {
        for (const o of it.options) {
          const v = String(typeof o === 'object' && o ? o.value : o);
          if (opts.some((x) => x.value === v)) continue;
          opts.push({ value: v, label: typeof o === 'object' && o && o.label ? cut(o.label) : cut(v) });
        }
      } else return null;
      opts = opts.slice(0, 40);
      return opts.length ? { kind: 'choice', label, key, options: opts, src: it } : null;
    }
    case 'info': return { kind: 'info', label, src: it };
    default: return null;
  }
}
