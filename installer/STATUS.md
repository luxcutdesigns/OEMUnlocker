# Installer team — STATUS (2026-12-08)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Spec: `PLAN_OPS.md` (card/1). Shared code: `lib/oemuplan.py` (canonical JSON, checksums, plan.txt), `lib/canonical.js`
(same canonical/checksum for the app), `lib/fwprofile.py` (stock files of firmware/<TRAIN>/unit).
Run all tests: `py -3 installer/tests/run_all.py` (unittest; pytest is not installed).

- 2026-12-12 BOOTSPLASH (PLAN_OPS.md section 15): a startup animation now also goes to the display manager's boot copy `/mnt/persist/var/splash.canim` (the folder file alone never showed: the boot copy is refreshed only on a coding change). Card op `BOOTSPLASH <splashscreen PUT target>` (startup kind, first target); written after the commit only over a stock/folder or our own animation, free >= size/1024 + 4096 KB, mount -uw/-ur /mnt/persist, temp + byte check + mv + sync; never fails the install; original kept in /mnt/app/oemunlocker/bootsplash + card backup; uninstall/rollback/full card without startup put it back; status MATCH/DIFF. startup.py refuses animations beyond the DM limits (64 sprites, 64 eases, stack 256, program < 64 KB, pixels < 16 MB, image count). install.sh = virtual_install.py; tests/test_bootsplash.py (14 tests, virtual + dash + bash). BUILT_UNTESTED on a car.
- 2026-12-12: lint false positive fixed (tests/test_unit_scripts.py strip_awk now blanks one-line double-quoted strings first; an apostrophe in a message no longer pairs with an awk quote). install.sh unchanged; real && / || chains still caught. run_all: 111 tests, the only failure was this one.

## Done
- **Format**: plan.json (`schema/plan.schema.json`, oemu.plan/1, `schema/example_plan.json`) -> card with
  `oemunlocker/plan.txt` (ops EXPECT, PUT, DEL, LSDJAR + migration MIGRESTORE/MIGLSD/MIGDEL/MIGGLOB/MIGRMDIR/MIGSTOCK).
  Checksum = sha256("7.wolslaeR" + canonical JSON), verified by the app (canonical.js), the builder, check_card, and on
  the car (`unit/sha256.awk`, pure awk).
- **Unit backups** in `/mnt/app/oemunlocker/` (backup/, backup.idx, installed.txt, journal) plus a card copy;
  evidence in PLAN_OPS.md section 3 (`tests/qnx6_free.py`: smallest free /mnt/app 195 MB, K3663 variant 50).
- **On-car installer** `unit/install.sh` (POSIX sh, LF, no set -e, if/then/fi only, no tr), `unit/oemunlocker_menu.sh`
  (green-menu launcher). Truthful result markers + exit codes 0/1/2/3.
- **Virtual installer** `virtual/virtual_install.py` (same semantics; `make_virtual_unit` for the emulator).
- **Builder** `builder/build_card.py` (+ swdl.py metainfo2 CRLF/autorun/Version/FinalScriptMaxTime 600, migrate.py,
  card_files/finalScript.sh, check_card.py), payload makers `builder/payloads/` (text by content in every language,
  picture, carlook, jar, config, file, font) — see `builder/payloads/KINDS.md`.
- **Tests**: install->uninstall = stock byte for byte, install twice = once, P2 after P1 = P2 on stock, rollback,
  interrupted runs, refusals, old-mod-car migration; each on virtual + dash + bash --posix with identical trees;
  `tests/test_e2e.py` builds the real example card (K3341) and installs it on virtual + dash.
- Coordinator section 8 applied: migration ops, no set -e, DS1 Wi-Fi only on the user's own card (`--ds1-ssid/
  --ds1-password`, ds1.conf payload, never in plan/README/logs), statuses from shared/hardware_status.json,
  text by content per train, cockpit font made per car (`font` kind).
- Runtime state `/mnt/app/eso/oemunlocker/state/` (DS1 prefs, presets): kept by install/reinstall/rollback,
  removed by uninstall (PLAN_OPS.md section 11, tests/test_runtime_state.py).

## MMI 3G+ (card3g/1) — NEW, 2026-12-07
- Separate subsystem (MHI2 path untouched): `CARD_3GPLUS.md`, `builder/build_3gplus.py` (probe/install/uninstall,
  --gem on, --splash), `builder/check_3gplus.py`, `unit/install_3gplus.sh`, `unit/sum3g.awk` (sha256.awk with the
  card3g/1 schema). Card is a real SWDL package that flashes NO component; the finalScript only runs our installer.
- metainfo2 MetafileChecksum/finalScriptCRC = zlib CRC32, VERIFIED against the genuine HN+_US_AU3G_K0942_6 package.
- `tests/test_3gplus.py`: probe changes nothing, GEM install->uninstall = stock, file backup/restore, SUM-tamper
  refusal, release-mismatch refusal; all on dash + bash. Full suite still green.
- ALL BUILT_UNTESTED on a car. Open: does a locked unit run a [common]-only finalScript (no component)? The probe
  card answers it. Fallbacks: copie_scr.sh/proc_scriptlauncher (3rd-party decoder, user approval) or VCDS 5F.
  State/backups on /HBpersistence (3G+ has no /mnt/app). No reconcile-across-different-plans (simpler than MHI2).

## One-pass install fix — 2026-12-07 (RS7 2017, MHI2_ER_AU57x_K3663, "something installed but not everything")
- **Proven: the first RS7 card was made by a stale app server.** The server (pid 25964) had run since 2026-12-06
  11:41; planner.py/configs.py (cockpit.conf + cockpit font) changed at 16:27; the launcher only said "server already
  running, opening window only". The 00:26 export therefore had features.conf DS1_COCKPIT=1 but no cockpit.conf
  (runtime default COCKPIT_GAUGES=0 = gauges off) and no cockpit_font.bin. Fixed in app/ (lib/codever.py: launcher
  restarts a server running older code, export refuses while stale, export_log lists every plan change) and here:
  `check_card.one_pass_problems` refuses a features.conf flag without its config file (the old card now fails it).
- **Likely: no MMI restart after the update.** Our jar/configs only act after an HMI start; pictures can show at once.
  install.sh (auto mode) now starts `/tmp/oemunlocker_restart.sh` (sleep 75, then the stock reset with persistence of
  performePersReset.sh). PLAN_OPS.md section 12. BUILT_UNTESTED on a car.
- **Install time:** a clean K3663 first install no longer copies 55 MB (MIGSTOCK clean-car skip, one copy instead of
  two when it does run); `[t=Ns]` stamps + final-script start line show a cut run. Measured on PC (dash): old installer
  10 MIGSTOCK copies, 55,202,799 B onto /mnt/app + 55,213,299 B card archive; new: 0 / 0.
- rmdir no longer required (not in the K3341/K3663 image listings), mount -uw retried 3x with a write test, green
  menu switched on after install (pc b:0:0xC002000D 1, as the old update_run.sh), MIGSTOCK also restores the old
  mod's 8840/8841/9114 and camera 218887/218880 pictures.
- `tests/test_one_pass.py` (K3663, clean + old-mod car, auto mode, one run final, second run no-op, cut run, check
  rule). V2 card: app/exports/OEMUnlocker_RS7_2017_V2_20261207-115443 (+ OEMUnlocker_RS7_2017_ER_V2.zip),
  Version 14166474, simulated: on stock / over a complete V1 / after a V1 cut before LSDJAR = same files, uninstall = stock.

## Add-on cards (ADDON) — 2026-12-08
- New op `ADDON <name>` (PLAN_OPS.md section 13, op table in section 2): a card that installs ONLY its own changes
  (first use: a startup animation `.canim`) and keeps everything else OEMUnlocker installed. No reconcile, no
  migration; targets already in backup.idx get their CURRENT file kept in `addon_prev/` so a failed add-on puts back
  exactly the earlier state (ADD-ON UNDO, never UNDO ALL). Journal `addon<TAB>N`; every install undoes an interrupted
  run as its journal says. A full card later removes `addons/` (reconcile already restores the add-on targets).
- install.sh = virtual_install.py; oemuplan + VAL_AWK refuse ADDON not first / twice / with LSDJAR / MIG* / lsd.sh.
  build_card: `options.addon` -> ADDON line; refuses unless migrate_clustermap and green_menu are explicitly false,
  refuses jar changes, options.migrate, uninstall_card. README line "Add-on card: ...". check_card accepts add-on
  cards (one-pass rule not applied to them) and checks the add-on rules. STATUS lists `addons/*.txt`.
- `tests/test_addon.py` (virtual + dash + bash --posix, identical trees): A + add-on, prev copies + failures at
  B1-B4 / ops 1-5 == state before, add-on on stock -> uninstall == stock, interrupted add-on then add-on / full /
  uninstall, full after add-on == full on stock, add-on twice == once, refusals, SUM covers ADDON, builder + check_card.
- BUILT_UNTESTED on a car.

## Open / to do
- Nothing has run on a real unit. Unproven unit tools: `cp -r`, `ls -laR`, `command -v` (fallback present), `df -k`, `sleep`/`/dev/ooc/reset` (restart helper)
  layout, `${var%pat}` on QNX ksh, sha256.awk speed/precision on the unit's old gawk (PC: 0.7 s for 19.5 KB).
- install.sh is ~1000 lines; trim later (keep well within FinalScriptMaxTime 600).
- Green-menu script entries take no arguments: one wrapper script per entry.
- `mount -uw /mnt/system` assumed to be the right remount for /etc/eso/production (migration of
  smartphone_integrator.json).
- MIGSTOCK adds the stock content.kzb (53 MB) to every card with migration on (copied on the car only when the old mod is found).
- New lang_data.zip changes size/offsets (never run on a car yet).
- Cockpit display route (dmdt) left by the old mod is runtime state, not migrated; unverified.

## Contract questions
- Unit paths chosen by the installer team (please mirror in unit/ and cockpit/): config files
  `/mnt/app/eso/oemunlocker/conf/<name>`, cockpit font `/mnt/app/eso/oemunlocker/cockpit_font.bin`, our jar
  `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar` (not `oemunlocker.jar`: it would clash with the old `OEMUnlocker.jar`
  on case-insensitive PC filesystems while migration deletes the old one), launcher
  `/mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh`, screen `/mnt/app/eso/hmi/engdefs/oemunlocker.esd`.
  `/mnt/app/oemunlocker/` is reserved for installer state.

## Needs approval
(none)
