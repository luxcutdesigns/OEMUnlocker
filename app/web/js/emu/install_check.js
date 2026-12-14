// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Install check (US / ER): what the selected car's MMI would do with the two install routes, simulated with the SAME
// logic as the unit scripts (ported line by line; self-test: app/tools/check_install_gates.mjs):
//   1. per-car plan card    installer/unit/install.sh  check_tools() + preflight() train compare (awk rule)
//   2. green-menu package   OEMUnlocker/enable_hook.sh  package.conf CLUSTERMAP_PACKAGE_TRAINS gate (substring + _MU)
// plus which route starts the runtime: plan card = LSDJAR (lsd.sh boot class path); green-menu package = libgal_hook.so via LD_PRELOAD.
// Pure functions first (no DOM: node imports them), the panel below.

export const MARK = '7.wolslaeR';

// ------------------------------------------------------------------ version.txt "Current train" readers
/** install.sh read_train(): awk '/Current train/ { sub(/^[^=]*=/, ""); gsub(/[^A-Za-z0-9._-]/, ""); print; exit }' */
export function readTrainInstallSh(versionTxt) {
  for (const line of String(versionTxt ?? '').split('\n')) {
    if (!/Current train/.test(line)) continue;
    return line.replace(/^[^=]*=/, '').replace(/[^A-Za-z0-9._-]/g, '');
  }
  return '';
}
/** enable_hook.sh: grep "Current train" | sed 's/Current train = //' | sed -e 's|["']||g' | sed 's/\r//'  (all lines) */
export function readTrainEnableHook(versionTxt) {
  if (versionTxt == null) return 'unknown';                      // no readable version.txt: PKG_UNIT stays "unknown"
  return String(versionTxt).split('\n').filter((l) => /Current train/.test(l))
    .map((l) => l.replace('Current train = ', '').replace(/["']/g, '').replace('\r', '')).join('\n');
}
/** the version.txt line a unit reporting <train> has */
export const versionTxtFor = (train) => `Current train = ${train}\n`;

// ------------------------------------------------------------------ install.sh
/** awk -v u=U_TRAIN -v p=P_TRAIN 'BEGIN { U = toupper(u); P = toupper(p);
 *   if (U == P || substr(U, 1, length(P) + 1) == P "_") print "1"; else print "0" }' */
export function installShTrainOk(unitTrain, planTrain) {
  const U = String(unitTrain).toUpperCase(), P = String(planTrain).toUpperCase();
  return U === P || U.substr(0, P.length + 1) === P + '_';
}
/** install.sh preflight() train part: {ok, log[], err} ("REFUSED: <err>" + OEMU_INSTALL_REFUSED on refusal) */
export function installShTrainGate(versionTxt, planTrain) {
  const U = readTrainInstallSh(versionTxt), log = [];
  if (!U) return { ok: false, unit: U, err: "cannot read this unit's train (version.txt)", log: ["REFUSED: cannot read this unit's train (version.txt)", 'OEMU_INSTALL_REFUSED'] };
  log.push(`unit train ${U}`);
  if (!installShTrainOk(U, planTrain)) {
    const err = `card is for ${planTrain}, this unit is ${U}`;
    return { ok: false, unit: U, err, log: [...log, `REFUSED: ${err}`, 'OEMU_INSTALL_REFUSED'] };
  }
  return { ok: true, unit: U, err: '', log };
}
/** check_tools(): the tools the installer needs. rmdir is NOT required any more (QNX MIB units have none; rmd() falls
 *  back to rm -r on an EMPTY folder). OLD_TOOLS = the list before the fix (refused "missing tools: rmdir"). */
export const TOOLS = ['cp', 'mv', 'rm', 'mkdir', 'chmod', 'ls', 'mount', 'sync', 'expr'];
export const OLD_TOOLS = ['cp', 'mv', 'rm', 'mkdir', 'rmdir', 'chmod', 'ls', 'mount', 'sync', 'expr'];
/** what a QNX MIB2 High unit (K3341 / K3663 image listings) has: everything above but rmdir */
export const UNIT_TOOLS = ['sh', 'cp', 'mv', 'rm', 'mkdir', 'chmod', 'ls', 'mount', 'sync', 'expr', 'awk', 'sed', 'grep'];
export function checkTools(unitTools = UNIT_TOOLS, list = TOOLS) {
  const have = new Set(unitTools);
  if (!have.has('sh')) return { ok: true, err: '', log: ['tools not checked (no command -v)'] };
  let MISSING = '';
  for (const t of list) if (!have.has(t)) MISSING += ' ' + t;
  if (MISSING) return { ok: false, err: `missing tools:${MISSING}`, log: [`REFUSED: missing tools:${MISSING}`, 'OEMU_INSTALL_REFUSED'] };
  return { ok: true, err: '', log: [] };
}

// ------------------------------------------------------------------ enable_hook.sh (green-menu package)
/** sed -n 's/^CLUSTERMAP_PACKAGE_TRAINS=\([A-Za-z0-9_.,-]*\).*$/\1/p' package.conf | head -1 */
export function packageTrains(packageConf) {
  for (const line of String(packageConf ?? '').split('\n')) {
    const m = /^CLUSTERMAP_PACKAGE_TRAINS=([A-Za-z0-9_.,-]*)/.exec(line);
    if (m) return m[1];
  }
  return '';
}
/** The gate, as enable_hook.sh runs it. unitMu = what pkg_unit_mu() reads (4 digits) or '' when not readable.
 *  -> {gated, ok, lines[] (what the script prints), stderr (bool: the lines go to stderr), unitMu, note} */
export function enableHookGate(packageConf, versionTxt, unitMu = '') {
  const PKG_TRAINS = packageTrains(packageConf);
  if (!PKG_TRAINS) return { gated: false, ok: true, lines: ['(package.conf names no train: no train gate)'], stderr: false };
  const PKG_UNIT = readTrainEnableHook(versionTxt);
  let PKG_OK = 0, PKG_UNIT_MU = '', PKG_MU_READ = 0, PKG_MU_NOTE = '';
  for (const t of PKG_TRAINS.replace(/,/g, ' ').split(/\s+/).filter(Boolean)) {
    let t_train = t, t_mu = '';
    if (/_MU[0-9]/.test(t)) {                                    // case "$t" in *_MU[0-9]*)
      t_train = t.slice(0, t.lastIndexOf('_MU'));                // ${t%_MU*}  (shortest suffix = from the last _MU)
      t_mu = t.slice(t.lastIndexOf('_MU') + 3);                  // ${t##*_MU} (longest prefix = up to the last _MU)
    }
    if (!PKG_UNIT.includes(t_train)) continue;                   // case "$PKG_UNIT" in *"$t_train"*) (case-sensitive)
    if (t_mu) {
      if (PKG_MU_READ === 0) { PKG_UNIT_MU = String(unitMu || ''); PKG_MU_READ = 1; }
      if (PKG_UNIT_MU && PKG_UNIT_MU !== t_mu) { PKG_MU_NOTE = `its software is MU${PKG_UNIT_MU}`; continue; }
      if (!PKG_UNIT_MU) PKG_MU_NOTE = 'its software MU could not be read; the train matches';
    }
    PKG_OK = 1;
  }
  const mu = PKG_UNIT_MU ? ` MU${PKG_UNIT_MU}` : '';
  if (PKG_OK !== 1) {
    return { gated: true, ok: false, stderr: true, unitMu: PKG_UNIT_MU, note: PKG_MU_NOTE, trains: PKG_TRAINS,
      lines: [`ERROR: this package is made for ${PKG_TRAINS} only; this unit is ${PKG_UNIT || 'unknown'}${mu}.`,
        '       Nothing was changed. Use a package made for this MMI version.'] };
  }
  return { gated: true, ok: true, stderr: false, unitMu: PKG_UNIT_MU, note: PKG_MU_NOTE, trains: PKG_TRAINS,
    lines: [`Package for ${PKG_TRAINS}: this unit (${PKG_UNIT}${mu}) matches.${PKG_MU_NOTE ? ` Note: ${PKG_MU_NOTE}.` : ''}`] };
}

// ------------------------------------------------------------------ facts (project notes; car results only as listed)
/** the unit's reported train: K3663 cars report a revision suffix (2017 ER RS7: MHI2_ER_AU57x_K3663_1) */
export function reportedTrainFor(train) { return /_K3663$/i.test(train || '') ? `${train}_1` : String(train || ''); }
/** the generic base every old package shipped (why non-K3341 cars got "Nothing was changed") */
export const OLD_GENERIC_PKG = 'MHI2_US_AU57x_K3341_MU1426';
export const CAR_TESTED = [
  { train: 'MHI2_US_AU57x_K3341', what: 'US K3341: owner 2016 RS7 (MU1426), v109 card, green-menu install, autorun off' },
  { train: 'MHI2_ER_AU57x_K3663', what: 'ER K3663: 2017 RS7, per-train package.conf MHI2_ER_AU57x_K3663, installed + working 2026-12-09 (reference card SD_READY/OEMUnlocker_K3663_WORKING_REF)' },
];

/** everything the panel shows, for one car (pure) */
export function simulate({ train, reported, mu, pkg }) {
  const vt = versionTxtFor(reported);
  const tools = checkTools(), oldTools = checkTools(UNIT_TOOLS, OLD_TOOLS);
  const plan = installShTrainGate(vt, train);
  const conf = `CLUSTERMAP_PACKAGE_TRAINS=${pkg}\n`;
  const green = enableHookGate(conf, vt, String(mu || '').replace(/[^0-9]/g, '').slice(-4));
  const tested = CAR_TESTED.find((c) => installShTrainOk(reported, c.train) || c.train === train) || null;
  return { vt, tools, oldTools, plan, green, conf, tested };
}

// ------------------------------------------------------------------ panel (Emulator tab, under the chips strip)
export function mountInstallCheck(el, ctx) {
  const { S, esc } = ctx;
  const st = { vin: null, reported: '', mu: '', pkg: 'train' };
  const chip = (ok, txt, tip = '') => `<span class="emu-chip${ok ? ' ok' : ' bad'}" title="${esc(tip)}">${ok ? '&#10003;' : '&#10007;'} ${esc(txt)}</span>`;
  const amber = (txt, tip = '') => `<span class="emu-chip warn" title="${esc(tip)}">! ${esc(txt)}</span>`;
  function pkgName(p) {
    if (st.pkg === 'old') return OLD_GENERIC_PKG;
    if (st.pkg === 'custom') return st.custom || '';
    return p.train;                                              // the fix: per-train package.conf, no MU
  }
  function draw() {
    const p = S.profile;
    if (!p || !/^MHI2_/.test(p.train || '')) { el.hidden = true; return; }
    el.hidden = false;
    if (st.vin !== p.vin) { st.vin = p.vin; st.reported = reportedTrainFor(p.train); st.mu = String(p.mu || '').replace(/[^0-9]/g, ''); st.pkg = 'train'; st.custom = ''; }
    const pkg = pkgName(p);
    const r = simulate({ train: p.train, reported: st.reported, mu: st.mu, pkg });
    const greenWorks = r.green.ok;
    const sum = [chip(r.tools.ok && r.plan.ok, 'plan card gates'), chip(r.green.ok, 'green-menu gate'),
      greenWorks ? chip(true, 'runtime starts (green-menu route)') : chip(false, 'nothing installs'),
      chip(r.tools.ok && r.plan.ok, 'runtime starts (plan card: lsd.sh boot class path)', 'The plan card\'s LSDJAR op puts oemu_runtime.jar on the Java boot class path in lsd.sh; our copies of the stock activators start the runtime (unit/DESIGN.md 3.1 A). No libgal_hook / LD_PRELOAD is needed for that.')].join(' ');
    const open = el.open;
    el.innerHTML = `<summary><b>Install check (US / ER)</b> <span class="hint">${esc(p.train)} · unit reports ${esc(st.reported || '(nothing)')}</span> ${sum}</summary>
      <div class="emu-inst-body">
        <div class="emu-inst-in">
          <label>Unit reports (version.txt "Current train") <input class="ic-rep" spellcheck="false" value="${esc(st.reported)}"></label>
          <label>Unit software MU <input class="ic-mu" spellcheck="false" placeholder="not readable" value="${esc(st.mu)}" size="6"></label>
          <label>Green-menu package.conf <select class="ic-pkg">
            <option value="train"${st.pkg === 'train' ? ' selected' : ''}>per-train (the fix): ${esc(p.train)}</option>
            <option value="old"${st.pkg === 'old' ? ' selected' : ''}>old generic base: ${esc(OLD_GENERIC_PKG)}</option>
            <option value="custom"${st.pkg === 'custom' ? ' selected' : ''}>custom…</option></select></label>
          ${st.pkg === 'custom' ? `<label>CLUSTERMAP_PACKAGE_TRAINS= <input class="ic-custom" spellcheck="false" value="${esc(st.custom || '')}"></label>` : ''}
          <button class="ic-reset" title="Back to what this car reports (K3663 units add a _1 revision)">Reset</button>
        </div>
        <div class="emu-inst-grid">
          <div class="emu-inst-card">
            <h4>1. Per-car plan card <span class="hint">(this app's Export · installer/unit/install.sh)</span></h4>
            <div>${chip(r.tools.ok, 'tools preflight')} <span class="hint">needs ${esc(TOOLS.join(' '))}; <b>no rmdir</b> (QNX MIB units have none; rmd() falls back to rm -r on an empty folder)</span></div>
            <div class="hint">before the fix: ${r.oldTools.ok ? 'OK' : `<span class="ic-bad">REFUSED: ${esc(r.oldTools.err)}</span>`}</div>
            <div>${chip(r.plan.ok, 'train check')} <span class="hint">card ${esc(p.train)} vs unit ${esc(r.plan.unit || '?')}: case-insensitive, equal or card train + "_&lt;rev&gt;"</span></div>
            <pre class="ic-log${r.tools.ok && r.plan.ok ? '' : ' bad'}">${esc([...r.tools.log, ...r.plan.log, ...(r.tools.ok && r.plan.ok ? ['... install runs -> OEMU_INSTALL_OK'] : [])].join('\n'))}</pre>
            <div class="hint ic-gap"><b>How the runtime starts:</b> the card's LSDJAR step adds oemu_runtime.jar to the Java boot class path in
              lsd.sh, and our copies of the stock activators start it when the MMI boots. It does not use libgal_hook.so / LD_PRELOAD
              (that is the old mib-cluster-map route, which this card leaves out on purpose).</div>
          </div>
          <div class="emu-inst-card">
            <h4>2. Green-menu package <span class="hint">(OEMUnlocker/enable_hook.sh + package.conf)</span></h4>
            <div class="hint">package.conf: <code>${esc(r.conf.trim())}</code>${/_MU[0-9]/.test(pkg) ? ' (name with _MU: the unit MU must match too)' : ' (no _MU: the train decides)'}</div>
            <div>${chip(r.green.ok, r.green.gated ? 'package train gate' : 'no train gate')} <span class="hint">substring of the unit's "Current train"${/_MU[0-9]/.test(pkg) ? ' + MU' : ''}</span></div>
            <pre class="ic-log${r.green.ok ? '' : ' bad'}">${esc(r.green.lines.join('\n'))}${r.green.ok ? esc('\n... enable_hook.sh goes on: libgal_hook.so + LD_PRELOAD -> the runtime starts') : ''}</pre>
            <div class="${r.green.ok ? 'okbox' : 'badbox'} ic-route"><b>${r.green.ok ? 'Runtime starts' : 'Nothing was changed'}:</b> the green-menu package route
              is the one that works on US and ER. Car-tested: ${CAR_TESTED.map((c) => esc(c.what)).join('; ')}.
              ${r.tested ? `<br>This car's train: <b>${esc(r.tested.train)}</b> is in that list.` : '<br>This train is not car-tested yet.'}</div>
          </div>
        </div>
        <div class="hint">Simulated with the unit scripts' own logic (self-test: <code>node app/tools/check_install_gates.mjs</code>). Nothing here touches a card or a car.</div>
      </div>`;
    el.open = open;
    const $ = (s) => el.querySelector(s);
    $('.ic-rep').onchange = (e) => { st.reported = e.target.value.trim(); draw(); };
    $('.ic-mu').onchange = (e) => { st.mu = e.target.value.replace(/[^0-9]/g, ''); draw(); };
    $('.ic-pkg').onchange = (e) => { st.pkg = e.target.value; draw(); };
    const c = $('.ic-custom'); if (c) c.onchange = (e) => { st.custom = e.target.value.trim(); draw(); };
    $('.ic-reset').onclick = (e) => { e.preventDefault(); st.vin = null; draw(); };
  }
  ctx.on('profile', draw);
  draw();
  return { draw };
}
