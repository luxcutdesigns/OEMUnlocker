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
      </ul>
      <h3>What's new (v109)</h3>
      <ul class="hint">
        <li><b>Units switch</b> (US / metric) everywhere on the DS1 page, including the timers: 0-60 mph / 1/4 mile in US,
          0-100 km/h, 100-200 km/h, 80-120 km/h, 201 m / 402 m in metric.</li>
        <li><b>Cockpit screen switching</b> (Gauges, Timers, Dyno) and the mib-cluster-map 1.2.19 CarPlay / Android Auto map on the cockpit.</li>
        <li><b>Cockpit launch timer</b> with automatic launch detection, <b>Timers</b> and <b>Dyno</b> cockpit screens, and a shift light.</li>
        <li><b>Green-menu Feature enables</b> for CarPlay / Android Auto / MirrorLink with backup and restore (FEC codes still need M.I.B.).</li>
        <li><b>New 8-cylinder knock gauge</b> (per-cylinder knock retard) with a layout per theme (being redesigned).</li>
        <li>The emulator shows the latest DS1 page (v109) with simulated data, including units, timers, dyno, cockpit screens and the knock gauge.</li>
      </ul>
      <h3>US / ER install fixes</h3>
      <ul class="hint">
        <li><b>Train check:</b> units report their train with a revision (a 2017 ER RS7 reports MHI2_ER_AU57x_K3663_1, the card says
          MHI2_ER_AU57x_K3663). The installer now compares case-insensitively and accepts the card train + "_&lt;revision&gt;"
          (K3663_1 OK; K36630 and K3664 still refused).</li>
        <li><b>Tools check:</b> QNX MIB units have no rmdir, so the old check refused with "missing tools: rmdir". rmdir is not
          required any more; empty folders are removed with rm -r.</li>
        <li><b>Green-menu package train:</b> every generic package said MHI2_US_AU57x_K3341_MU1426, so other cars got
          "Nothing was changed. Use a package made for this MMI version." Packages are now made per train (ER card =
          MHI2_ER_AU57x_K3663, no MU: the train decides). Installed and working on an ER K3663 car (2026-12-09); the US K3341
          owner car runs v109 from the green menu.</li>
        <li><b>Known gap:</b> the per-car plan card (Export) installs (OEMU_INSTALL_OK) but has no launch hook (libgal_hook.so),
          so nothing runs; the green-menu package route works on US and ER. See Emulator &gt; Install check.</li>
      </ul></div>`;
  };
  ctx.on('tab', (tab) => { if (tab === 'about') draw(); });
  draw();
}
