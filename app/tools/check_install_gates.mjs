// OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
// Self-test of the emulator's Install check (web/js/emu/install_check.js): its JS ports of the unit scripts' gates
// must answer as installer/unit/install.sh (train compare + check_tools) and enable_hook.sh (package.conf train gate).
// Optional: when a POSIX awk is on PATH, the install.sh awk rule itself is run on the same cases and compared.
// Run: node app/tools/check_install_gates.mjs   (exit 0 = all pass)
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const here = path.dirname(fileURLToPath(import.meta.url));
const M = await import(pathToFileURL(path.join(here, '..', 'web', 'js', 'emu', 'install_check.js')).href);
const { installShTrainOk, installShTrainGate, enableHookGate, checkTools, OLD_TOOLS, UNIT_TOOLS, versionTxtFor, reportedTrainFor, readTrainInstallSh } = M;

let fails = 0, n = 0;
function ok(cond, what) { n++; console.log(`${cond ? 'PASS' : 'FAIL'}  ${what}`); if (!cond) fails++; }
const eq = (a, b, what) => ok(a === b, `${what}${a === b ? '' : `\n      got:  ${JSON.stringify(a)}\n      want: ${JSON.stringify(b)}`}`);

const ER = 'MHI2_ER_AU57x_K3663', US = 'MHI2_US_AU57x_K3341';
console.log('-- install.sh train check (awk rule)');
ok(installShTrainOk(`${ER}_1`, ER), 'K3663_1 unit + K3663 card -> accepted (revision suffix)');
ok(installShTrainOk(ER, ER), 'K3663 unit + K3663 card -> accepted');
ok(installShTrainOk('mhi2_er_au57x_k3663_1', ER), 'case-insensitive');
ok(!installShTrainOk(`${ER}0`, ER), 'K36630 -> refused (no "_" after the card train)');
ok(!installShTrainOk('MHI2_ER_AU57x_K3664', ER), 'K3664 -> refused');
ok(!installShTrainOk(US, ER), 'K3341 unit + K3663 card -> refused');
const g = installShTrainGate(versionTxtFor(US), ER);
eq(g.err, `card is for ${ER}, this unit is ${US}`, 'refusal text: card is for <card>, this unit is <unit>');
eq(g.log.slice(-2).join('|'), `REFUSED: card is for ${ER}, this unit is ${US}|OEMU_INSTALL_REFUSED`, 'log: REFUSED line + OEMU_INSTALL_REFUSED');
eq(readTrainInstallSh('Current train = "MHI2_ER_AU57x_K3663_1"\r\n'), `${ER}_1`, 'read_train strips quotes / CR / spaces');
eq(installShTrainGate('', ER).err, "cannot read this unit's train (version.txt)", 'no train line -> cannot read');

console.log('-- install.sh check_tools');
ok(checkTools().ok, 'QNX unit without rmdir -> tools OK (rmdir not required)');
eq(checkTools(UNIT_TOOLS, OLD_TOOLS).log[0], 'REFUSED: missing tools: rmdir', 'old list -> "REFUSED: missing tools: rmdir"');
eq(checkTools(UNIT_TOOLS.filter((t) => t !== 'sync')).err, 'missing tools: sync', 'a real missing tool is still refused');

console.log('-- enable_hook.sh package train gate');
const conf = (t) => `# Written by build_local.sh\nCLUSTERMAP_PACKAGE_TRAINS=${t}\nCLUSTERMAP_WITHOUT=carplay\n`;
const OLD = 'MHI2_US_AU57x_K3341_MU1426';
let r = enableHookGate(conf(OLD), versionTxtFor(`${ER}_1`), '1425');
ok(!r.ok, 'old generic base (K3341_MU1426) on the ER K3663_1 unit -> refused');
eq(r.lines.join('\n'), `ERROR: this package is made for ${OLD} only; this unit is ${ER}_1.\n       Nothing was changed. Use a package made for this MMI version.`, 'exact refusal text');
r = enableHookGate(conf(OLD), versionTxtFor(ER), '');
eq(r.lines[0], `ERROR: this package is made for ${OLD} only; this unit is ${ER}.`, 'K3341 package vs K3663 unit: exact ERROR line');
r = enableHookGate(conf(ER), versionTxtFor(`${ER}_1`), '1425');
ok(r.ok, 'per-train ER package (no MU) on K3663_1 -> accepted (train decides)');
eq(r.lines[0], `Package for ${ER}: this unit (${ER}_1) matches.`, 'exact accept text');
r = enableHookGate(conf(OLD), versionTxtFor(US), '1426');
ok(r.ok, 'K3341_MU1426 package on K3341 MU1426 -> accepted');
eq(r.lines[0], `Package for ${OLD}: this unit (${US} MU1426) matches.`, 'accept text names the MU');
r = enableHookGate(conf(OLD), versionTxtFor(US), '1440');
ok(!r.ok, 'K3341_MU1426 package on K3341 MU1440 -> refused (MU gate)');
eq(r.lines[0], `ERROR: this package is made for ${OLD} only; this unit is ${US} MU1440.`, 'MU refusal text');
r = enableHookGate(conf(OLD), versionTxtFor(US), '');
ok(r.ok && /could not be read/.test(r.lines[0]), 'MU not readable -> the train decides, with the note');
r = enableHookGate(conf(`${OLD},${ER}`), versionTxtFor(`${ER}_1`), '');
ok(r.ok, 'list of trains: one match is enough');
r = enableHookGate('CLUSTERMAP_WITHOUT=x\n', versionTxtFor(US), '');
ok(r.ok && !r.gated, 'no CLUSTERMAP_PACKAGE_TRAINS -> no gate');
r = enableHookGate(conf(ER), versionTxtFor(`${ER}0`), '');
ok(r.ok, 'note: the green-menu gate is a SUBSTRING match, so a K36630 unit would pass it (install.sh refuses it)');
r = enableHookGate(conf(ER), versionTxtFor('MHI2_ER_AU57x_K3664'), '');
ok(!r.ok, 'K3664 unit -> refused by the green-menu gate too');

console.log('-- reported train');
eq(reportedTrainFor(ER), `${ER}_1`, 'K3663 cars report the _1 revision');
eq(reportedTrainFor(US), US, 'K3341 reports plain');

// the real awk rule, when an awk is available (Git for Windows / WSL / Linux)
const RULE = 'BEGIN { U = toupper(u); P = toupper(p); if (U == P || substr(U, 1, length(P) + 1) == P "_") print "1"; else print "0" }';
let awk = null;
for (const a of ['awk', 'gawk', 'C:/Program Files/Git/usr/bin/awk.exe']) { try { execFileSync(a, ['BEGIN { print 1 }'], { stdio: 'pipe' }); awk = a; break; } catch (e) { /* next */ } }
if (awk) {
  console.log(`-- the install.sh awk rule itself (${awk})`);
  for (const [u, p] of [[`${ER}_1`, ER], [ER, ER], [`${ER}0`, ER], ['MHI2_ER_AU57x_K3664', ER], [US, ER], ['mhi2_er_au57x_k3663_2', ER]]) {
    const out = execFileSync(awk, ['-v', `u=${u}`, '-v', `p=${p}`, RULE]).toString().trim();
    eq(out === '1', installShTrainOk(u, p), `awk == JS for unit ${u} / card ${p} (${out})`);
  }
} else console.log('-- (no awk on PATH: awk cross-check skipped)');

// the enable_hook.sh gate itself, when bash is available: its loop + messages cut from the working reference card's
// enable_hook.sh (read only), run with a stub pkg_unit_mu, compared with the JS port
const REF = path.join(here, '..', '..', '..', 'SD_READY', 'OEMUnlocker_K3663_WORKING_REF', 'OEMUnlocker', 'enable_hook.sh');
let bash = null;
for (const b of ['bash', 'C:/Program Files/Git/bin/bash.exe']) { try { execFileSync(b, ['-c', 'true'], { stdio: 'pipe' }); bash = b; break; } catch (e) { /* next */ } }
const fs = await import('node:fs');
if (bash && fs.existsSync(REF)) {
  const lines = fs.readFileSync(REF, 'utf8').replace(/\r/g, '').split('\n');
  const a = lines.findIndex((l) => /^\s*PKG_OK=0; PKG_UNIT_MU=/.test(l)), b = lines.findIndex((l, i) => i > a && /^\s*echo "Package for /.test(l));
  if (a > 0 && b > a) {
    console.log(`-- the enable_hook.sh gate itself (lines ${a + 1}-${b + 1} of the reference card, ${bash})`);
    const block = lines.slice(a, b + 1).join('\n');
    const cases = [[OLD, `${ER}_1`, '1425'], [OLD, ER, ''], [ER, `${ER}_1`, '1425'], [OLD, US, '1426'], [OLD, US, '1440'], [OLD, US, ''],
      [`${OLD},${ER}`, `${ER}_1`, ''], [ER, `${ER}0`, ''], [ER, 'MHI2_ER_AU57x_K3664', '']];
    for (const [t, u, mu] of cases) {
      const sh = `PKG_TRAINS='${t}'; PKG_UNIT='${u}'; pkg_unit_mu() { echo '${mu}'; }\n${block}\n`;
      let out = '', code = 0;
      try { out = execFileSync(bash, ['-c', sh + 'exit 0'], { stdio: ['pipe', 'pipe', 'pipe'] }).toString(); }
      catch (e) { code = e.status; out = (e.stdout || '').toString() + (e.stderr || '').toString(); }
      const js = enableHookGate(conf(t), versionTxtFor(u), mu);
      eq(`${code === 0}|${out.trim()}`, `${js.ok}|${js.lines.join('\n').trim()}`, `sh == JS: package ${t} on unit ${u}${mu ? ' MU' + mu : ''}`);
    }
  } else ok(false, 'enable_hook.sh gate block not found in the reference card');
} else console.log('-- (no bash or no reference enable_hook.sh: shell cross-check skipped)');

console.log(`\n${n - fails} of ${n} passed${fails ? `, ${fails} FAILED` : ''}`);
process.exit(fails ? 1 : 0);
