// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// About: credit, version, what is real and what is still stubbed.

export function mount(host, ctx) {
  const draw = () => {
    const i = ctx.S.info || {}, t = i.teams || {}, esc = ctx.esc;
    const row = (ok, lab) => `<li>${ok ? 'Delivered' : '<b>Stubbed</b>'}: ${esc(lab)}</li>`;
    host.innerHTML = `<div class="about"><img src="img/logo_metallic.png" alt="">
      <h2>OEMUnlocker ${esc(i.version || '')}</h2>
      <p><b>OEMUnlocker by Realslow.7</b> &middot; Instagram <b>@realslow.7</b></p>
      <p>Free. Emulates your Audi C7 / C7.5 MMI (MIB2 High), lets you edit it, and exports one SD-card update that matches the preview.</p>
      <p class="hint">Copyright (c) Realslow.7. Source-available under the PolyForm Noncommercial License 1.0.0 (see LICENSE in the program folder). Commercial use needs written permission from Realslow.7. Third-party patchers keep their own licences (see Patchers).</p>
      <h3>How true is the preview?</h3>
      <p class="hint">The emulator reads only the virtual unit: the stock firmware files of your MMI version plus the plan of your checked
      changes. Every mod carries its hardware status: Verified on car, Untested on car, Broken on car, Not possible, Preview only.</p>
      <ul class="hint">
        ${row(t.firmware_profiles && t.firmware_profiles.length, 'firmware profiles (' + ((t.firmware_profiles || []).join(', ') || 'none yet: add your own firmware in the Setup tab') + ')')}
        ${row(t.virtual_installer, 'virtual installer (until then the server applies the plan as an overlay with the same meaning)')}
        ${row(t.builder, 'card builder (until then Export saves a plan-only folder, not installable)')}
        ${row(t.hardware_status, 'hardware status table (until then a conservative app fallback)')}
        ${row(t.config_formats, 'unit config formats (until then provisional formats)')}
        ${row(t.fec, 'FEC catalogue')} ${row(t.patchers, 'patchers catalogue')} ${row(t.cockpit, 'own cockpit player')}
      </ul></div>`;
  };
  ctx.on('tab', (tab) => { if (tab === 'about') draw(); });
  draw();
}
