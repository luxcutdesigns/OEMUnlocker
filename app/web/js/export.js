// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Export: every change with a checkbox and its hardware status. Checked changes = the plan = the preview = the
// package. Unchecking one saves at once, so the emulator (virtual unit) drops it too. ONE package per export.

let host, ctx, last = null;

export function mount(h, c) {
  host = h; ctx = c;
  host.innerHTML = '<h2>Export</h2><p class="hint">Open a car first.</p>';
  ctx.on('changes', render);
}

function render() {
  const { S, esc, hwBadge } = ctx;
  if (!S.profile) return;
  const all = S.changes, checked = all.filter((c) => c.checked && !c.excluded);
  const leftOut = all.filter((c) => c.checked && c.excluded);
  const risky = checked.filter((c) => c.hw && c.hw.status !== 'VERIFIED_ON_CAR');
  const broken = checked.filter((c) => c.hw && c.hw.status === 'BROKEN_ON_CAR');
  const blocked = all.filter((c) => c.hw && (c.hw.status === 'SANDBOX_ONLY' || c.hw.status === 'NOT_POSSIBLE'));
  const groups = {};
  for (const c of all) (groups[c.mod || c.kind] = groups[c.mod || c.kind] || []).push(c);
  host.innerHTML = `<h2>Export</h2>
    <p class="hint">Everything you changed for this car. Checked changes go into ONE SD-card update, and the emulator shows
    exactly the checked ones (uncheck to take a change out of both). Plan checksum <code>${esc(S.checksum.slice(0, 16))}</code></p>
    ${all.length ? `<p><button id="ex-all">Check all</button> <button id="ex-none">Uncheck all</button></p>` : '<div class="placeholder">No changes yet. Use Edit or Available mods.</div>'}
    ${Object.entries(groups).map(([g, list]) => `<h3>${esc(g.replace(/_/g, ' '))}</h3>${list.map(row).join('')}`).join('')}
    ${checked.some((c) => c.kind === 'ds1_app' && c.inputs && (c.inputs.password || c.inputs.ssid)) ? '<div class="warnbox">This card will hold your DS1 Wi-Fi name and password (unit file /mnt/app/eso/oemunlocker/conf/ds1.conf, written by the card builder for this card only; never in the plan or the logs). Do not share the exported card.</div>' : ''}
    ${broken.length ? `<div class="badbox"><b>${broken.length} checked change(s) are known BROKEN on the car.</b> They are exported as they are; read the notes.</div>` : ''}
    ${risky.length ? `<div class="warnbox">${risky.length} of ${checked.length} checked change(s) are not verified on a car yet. Hover a badge for details.</div>` : ''}
    ${leftOut.length ? `<div class="warnbox">${leftOut.length} checked change(s) cannot go into the update yet and are NOT in the preview either (reason under each).</div>` : ''}
    ${blocked.length ? `<div class="hint">${blocked.length} change(s) cannot be exported (preview only / not possible) and are left out.</div>` : ''}
    <p><button class="primary" id="ex-go" ${checked.length ? '' : 'disabled'}>Export ${checked.length} change${checked.length === 1 ? '' : 's'} as one package</button></p>
    <div id="ex-result">${last ? result(last) : ''}</div>`;
  host.querySelectorAll('[data-chk]').forEach((cb) => { cb.onchange = () => ctx.setChecked(cb.dataset.chk, cb.checked); });
  host.querySelectorAll('[data-rm]').forEach((b) => { b.onclick = () => { if (confirm('Delete this change?')) ctx.removeChange(b.dataset.rm); }; });
  const ids = all.map((c) => c.id);
  if (all.length) {
    host.querySelector('#ex-all').onclick = () => ctx.setManyChecked(ids, true);
    host.querySelector('#ex-none').onclick = () => ctx.setManyChecked(ids, false);
  }
  host.querySelector('#ex-go').onclick = doExport;
  host.querySelectorAll('[data-open]').forEach((b) => { b.onclick = () => ctx.api('/api/open-folder', { folder: b.dataset.open }); });

  function row(c) {
    const st = c.hw ? c.hw.status : '';
    const noexp = st === 'SANDBOX_ONLY' || st === 'NOT_POSSIBLE';
    return `<div class="chg ${c.checked ? '' : 'unchecked'}">
      <input type="checkbox" data-chk="${c.id}" ${c.checked ? 'checked' : ''} ${noexp ? 'disabled' : ''}>
      <span class="t">${esc(c.title)}<small>${esc(c.kind)} &middot; ${esc(c.created || '')}${c.hw && c.hw.note ? ' &middot; ' + esc(c.hw.note) : ''}</small>
        ${c.checked ? ctx.hwIssues(c.hw) : ''}
        ${c.checked && c.excluded ? `<small style="color:#f3c056">Left out of the update and the preview: ${esc(c.excluded)}</small>` : ''}</span>
      ${hwBadge(c.hw)}<button data-rm="${c.id}" title="Delete">&times;</button></div>`;
  }
}

function result(r) {
  const { esc } = ctx;
  if (r.error) return `<div class="badbox">Export failed: ${esc(r.error)}</div>`;
  const box = r.mode === 'card' ? 'okbox' : 'badbox';
  const msg = r.mode === 'card' ? 'Card built and checked (check_card.py: card OK).'
    : r.mode === 'check-failed' ? 'The card was built but check_card.py found problems: do NOT put it in a car.'
    : 'The card builder refused the plan: no card was made.';
  return `<div class="${box}">${msg}<br>${r.changes} change(s), checksum ${esc(r.checksum.slice(0, 16))} · preview: ${esc(r.preview || '')}<br>
    ${r.wifi_on_card ? 'This card holds your DS1 Wi-Fi name/password (conf/ds1.conf).<br>' : ''}<code>${esc(r.folder)}</code><br>
    <button data-open="${esc(r.folder)}">Show folder</button></div>
    ${(r.skipped || []).length ? `<div class="warnbox">Left out: ${r.skipped.map((x) => esc(x.title) + ' (' + esc(x.why) + ')').join('; ')}</div>` : ''}
    <h3>build_card.py (exit ${esc(String(r.build_exit))})</h3><pre class="lic">${esc(r.build_log || '')}</pre>
    ${r.check_log ? `<h3>check_card.py</h3><pre class="lic">${esc(r.check_log)}</pre>` : ''}`;
}

async function doExport() {
  const b = host.querySelector('#ex-go'); b.disabled = true; b.textContent = 'Building...';
  try { last = await ctx.api(`/api/export?vin=${encodeURIComponent(ctx.S.profile.vin)}`, {}); } catch (e) { last = { error: e.message }; }
  render();
}
