// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// App state shared by every part of the UI: the open car profile, its change list, the plan checksum, events.
// One source of truth: changes live on the server (profiles/<VIN>.changes.json); the emulator reads the VIRTUAL
// unit (/vu/<VIN>/...) which the server makes from the checked changes, so every save re-renders the preview.
//
// Events (on/emit): 'profile' (profile opened), 'changes' ({changes, checksum}) after every save,
//   'tab' (tab id), 'editmode' (bool), 'edit-target' (what the user picked on the screen in edit mode),
//   'toast' (text), 'goto' ({tab}).

export const MARK = '7.wolslaeR';
const SEAL = [55, 46, 119, 111, 108, 115, 108, 97, 101, 82];        // MARK as char codes, checked at start
if (String.fromCharCode(...SEAL) !== MARK) throw new Error('bad build');

export const S = { info: null, profile: null, changes: [], checksum: '', vuState: '', editMode: false, tab: 'emulator' };

const handlers = {};
export function on(evt, fn) { (handlers[evt] = handlers[evt] || []).push(fn); return () => { handlers[evt] = handlers[evt].filter((f) => f !== fn); }; }
export function emit(evt, data) { for (const f of handlers[evt] || []) { try { f(data); } catch (e) { console.error(evt, e); } } }

export async function api(path, body) {
  const r = await fetch(path, body === undefined ? { cache: 'no-store' } : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  const j = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok || j.error) throw new Error(j.error || `HTTP ${r.status}`);
  return j;
}
const vq = () => `vin=${encodeURIComponent(S.profile.vin)}`;

export async function openProfile(vin) {
  S.profile = await api(`/api/profile?vin=${encodeURIComponent(vin)}`);
  localStorage.setItem('oemu_last_vin', S.profile.vin);
  await loadChanges(false);
  emit('profile', S.profile);
  emit('changes', { changes: S.changes, checksum: S.checksum });
}
export async function loadChanges(fire = true) {
  const j = await api(`/api/changes?${vq()}`);
  S.changes = j.changes; S.checksum = j.checksum;
  if (fire) emit('changes', { changes: S.changes, checksum: S.checksum });
}
async function saveChanges(list) {
  const strip = list.map(({ hw, excluded, ...c }) => c);           // hw / excluded are computed by the server
  await api(`/api/changes?${vq()}`, { changes: strip });
  await loadChanges(true);
}
const newId = () => 'c' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);

/** Add a change (checked). {kind, mod, title, inputs}. Returns the stored change. */
export async function addChange(c) {
  const ch = { id: newId(), checked: true, ...c };
  await saveChanges([...S.changes, ch]);
  return S.changes.find((x) => x.id === ch.id);
}
/** Add, or replace the change that has the same `key` (inputs.key) - e.g. one change per text id. */
export async function upsertChange(c) {
  const key = c.inputs && c.inputs.key;
  const old = key ? S.changes.find((x) => x.inputs && x.inputs.key === key) : null;
  if (!old) return addChange(c);
  await saveChanges(S.changes.map((x) => (x.id === old.id ? { ...x, ...c, id: old.id, checked: true } : x)));
  return S.changes.find((x) => x.id === old.id);
}
export async function updateChange(id, patch) { await saveChanges(S.changes.map((x) => (x.id === id ? { ...x, ...patch } : x))); }
export async function removeChange(id) { await saveChanges(S.changes.filter((x) => x.id !== id)); }
export async function setChecked(id, v) { await updateChange(id, { checked: !!v }); }
export async function setManyChecked(ids, v) { const s = new Set(ids); await saveChanges(S.changes.map((x) => (s.has(x.id) ? { ...x, checked: !!v } : x))); }

/** Store a picture (File or data URL) with the car; returns the asset name to put in a change's inputs. */
export async function uploadAsset(fileOrUrl) {
  const dataUrl = typeof fileOrUrl === 'string' ? fileOrUrl : await new Promise((ok, no) => {
    const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = no; r.readAsDataURL(fileOrUrl); });
  return (await api(`/api/asset?${vq()}`, { dataUrl })).asset;
}
export const assetUrl = (name) => `/api/asset?${vq()}&name=${encodeURIComponent(name)}`;

/** URL of a file of the VIRTUAL unit (area fw | hmi | cfg), cache-keyed by the plan checksum. */
export function vuUrl(area, rel) { return `/vu/${encodeURIComponent(S.profile.vin)}/${area}/${rel}?v=${S.checksum.slice(0, 12)}${S.vuState || ''}`; }

export const HW = {
  VERIFIED_ON_CAR: ['Verified on car', 'ok'], BUILT_UNTESTED: ['Untested on car', 'warn'],
  BROKEN_ON_CAR: ['Broken on car', 'bad'], NOT_POSSIBLE: ['Not possible', 'no'], SANDBOX_ONLY: ['Preview only', 'no'],
};
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
/** Badge HTML for a hardware status object {status, note} or a status string. */
export function hwBadge(h) {
  const st = typeof h === 'string' ? h : (h && h.status) || 'BUILT_UNTESTED';
  const [lab, cls] = HW[st] || [st, 'warn'];
  const tip = h && typeof h === 'object' ? [h.title, h.note, h.what_the_car_does && `On the car: ${h.what_the_car_does}`, h.per_car,
    h.general_status && `general status: ${h.general_status}`, h.key && `id: ${h.key}`, h.source && `source: ${h.source}`].filter(Boolean).join('\n') : '';
  return `<span class="hw hw-${cls}" title="${esc(tip)}">${esc(lab)}</span>`;
}
/** Known issues attached to a resolved status (per car / per profile option), as HTML lines. */
export function hwIssues(h) {
  if (!h || !h.issues || !h.issues.length) return '';
  return h.issues.map((i) => `<div class="${i.status === 'BROKEN_ON_CAR' ? 'badbox' : 'warnbox'}" style="padding:4px 8px;margin:4px 0">
    ${hwBadge(i)} <b>${esc(i.title || i.id)}</b>${i.fix ? ` <span class="hint">fix:</span> ${hwBadge(i.fix)}` : ''}${i.what ? ': ' + esc(i.what) : ''}${i.per_car ? ` <span class="hint">(${esc(i.per_car)})</span>` : ''}</div>`).join('');
}
export function toast(t) { emit('toast', t); }
