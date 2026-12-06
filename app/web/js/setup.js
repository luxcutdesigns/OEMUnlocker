// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Setup: first-run check of this PC and "Add my firmware" (your own MMI update -> firmware/<TRAIN>/ on this PC).

export function mount(host, ctx) {
  const esc = ctx.esc;
  let pollT = null;

  async function draw() {
    const c = await ctx.api('/api/setup').catch((e) => ({ ok: false, items: [], error: e.message }));
    const row = (x) => `<tr><td>${x.ok ? '<b class="ok">OK</b>' : (x.required ? '<b class="bad">MISSING</b>' : '<span class="hint">optional, not found</span>')}</td>
      <td>${esc(x.label)}${x.detail ? `<br><span class="hint">${esc(x.detail)}</span>` : ''}${!x.ok && x.fix ? `<br><span class="hint">${esc(x.fix)}</span>` : ''}</td></tr>`;
    host.innerHTML = `<div class="setup">
      <h2>Setup</h2>
      <p>${c.ok ? 'Everything OEMUnlocker needs is on this PC.' : '<b>Something OEMUnlocker needs is missing.</b> Fix the lines marked MISSING.'}</p>
      <table class="setup-table">${(c.items || []).map(row).join('')}</table>
      <h3>Add my firmware</h3>
      <p class="hint">OEMUnlocker never ships Audi files. It reads the stock MMI files from <b>your own</b> MMI firmware update
      (the unpacked Audi SWDL update folder of your MMI version, the folder that has <code>metainfo2.txt</code> and <code>MMX2</code> in it,
      for example <code>MHI2_US_AU57x_K3341_MU1426</code>). Paste the full folder path and press Add. It takes about a minute;
      the first emulator start with that MMI version then reads the screens (about 7 minutes, once).</p>
      <div class="fw-add"><input id="fw-src" style="width:60%" placeholder="D:\\MMI\\MHI2_US_AU57x_K3341_MU1426">
        <input id="fw-train" style="width:220px" placeholder="train (only if asked)"> <button id="fw-go" class="primary">Add</button></div>
      <pre id="fw-log" class="fw-log" hidden></pre>
      <p class="hint">Firmware added: ${Object.keys(c.firmware || {}).map(esc).join(', ') || 'none yet'}</p>
    </div>`;
    host.querySelector('#fw-go').onclick = async () => {
      const source = host.querySelector('#fw-src').value.trim(), train = host.querySelector('#fw-train').value.trim();
      if (!source) return ctx.toast('Paste the folder path of your MMI update first');
      try { await ctx.api('/api/firmware/add', { source, train }); poll(); } catch (e) { ctx.toast('Add firmware: ' + e.message); }
    };
    poll(true);
  }

  async function poll(once) {
    clearTimeout(pollT);
    const j = await ctx.api('/api/firmware/job').catch(() => null);
    const log = host.querySelector('#fw-log');
    if (!j || !log) return;
    if (j.state !== 'idle') { log.hidden = false; log.textContent = `[${j.state}]\n${j.log || ''}`; log.scrollTop = log.scrollHeight; }
    if (j.state === 'running') pollT = setTimeout(() => poll(), 1500);
    else if (!once && (j.state === 'done' || j.state === 'failed')) {
      ctx.toast(j.state === 'done' ? 'Firmware added' : 'Adding the firmware failed: see the log');
      ctx.S.info = await ctx.api('/api/info');
      if (j.state === 'done') draw();
    }
  }

  ctx.on('tab', (tab) => { if (tab === 'setup') draw(); });
  draw();
}
