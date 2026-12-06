// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Patchers: the bundled third-party patchers with version, author, licence text and credits (patchers/ team data).

let host, ctx;

export async function mount(h, c) {
  host = h; ctx = c;
  ctx.on('tab', (t) => { if (t === 'patchers') load(); });
}

async function load() {
  const { esc } = ctx;
  const d = await ctx.api('/api/patchers').catch((e) => ({ ready: false, note: e.message, patchers: [] }));
  host.innerHTML = `<h2>Patchers</h2>
    <p class="hint">Third-party tools and assets OEMUnlocker works with. None of them is bundled: you download a patcher from its own page, and Audi assets come only from your own unit. Each keeps its own licence; credit goes to its authors.</p>
    ${d.ready ? '' : `<div class="warnbox">${esc(d.note)}</div>`}
    ${d.patchers.map((p) => `<div class="card"><div class="row"><b class="grow">${esc(p.name || p.id)}</b>
      <span class="hint">version ${esc(p.version_label || p.version || '?')}</span>${p.shipped === false || p.bundled === false ? ' <span class="hw hw-no">not bundled</span>' : ''}</div>
      <p class="desc">${esc(p.description || p.desc || (Array.isArray(p.what_it_does) ? p.what_it_does.join(' · ') : p.what_it_does || ''))}</p>
      <div class="hint">Author: ${esc([].concat(p.authors || p.author || '?').join(', '))} &middot; Licence: ${esc(p.licence_spdx || p.licence || p.license || '?')}${p.how ? ' &middot; ' + esc(p.how) : ''}</div>
      ${p.credits ? `<div class="hint">Credits: ${esc(Array.isArray(p.credits) ? p.credits.join(', ') : p.credits)}</div>` : ''}
      ${p.download_url || p.url || p.source_urls ? `<div class="hint">${p.download_url ? 'Download' : 'Source'}: <a href="${esc(p.download_url || p.url || [].concat(p.source_urls)[0])}" target="_blank" rel="noopener">${esc(p.download_url || p.url || [].concat(p.source_urls)[0])}</a></div>` : ''}${p.launch_detail ? `<div class="hint">${esc(p.launch_detail)}</div>` : ''}${p.licence_note ? `<div class="hint">${esc(p.licence_note)}</div>` : ''}
      <p><button data-lic="${esc(p.id || '')}">View licence and credits</button></p><div class="lic-host"></div></div>`).join('')}`;
  host.querySelectorAll('[data-lic]').forEach((b) => { b.onclick = async () => {
    const out = b.closest('.card').querySelector('.lic-host');
    const r = await ctx.api(`/api/licence?id=${encodeURIComponent(b.dataset.lic)}`);
    out.innerHTML = r.texts.length ? r.texts.map((t) => `<div class="hint">${esc(t.file)}</div><pre class="lic">${esc(t.text)}</pre>`).join('')
      : '<div class="warnbox">No licence file found in patchers/LICENSES for this patcher.</div>';
  }; });
}
