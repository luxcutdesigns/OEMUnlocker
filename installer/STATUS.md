# Installer team — STATUS (2026-12-05)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Spec: `PLAN_OPS.md` (card/1). Shared code: `lib/oemuplan.py` (canonical JSON, checksums, plan.txt), `lib/canonical.js`
(same canonical/checksum for the app), `lib/fwprofile.py` (stock files of firmware/<TRAIN>/unit).
Run all tests: `py -3 installer/tests/run_all.py` (unittest; pytest is not installed).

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

## Open / to do
- Nothing has run on a real unit. Unproven unit tools: `cp -r`, `ls -laR`, `command -v` (fallback present), `df -k`
  layout, `${var%pat}` on QNX ksh, sha256.awk speed/precision on the unit's old gawk (PC: 0.7 s for 19.5 KB).
- install.sh is ~1000 lines; trim later (keep well within FinalScriptMaxTime 600).
- Green-menu script entries take no arguments: one wrapper script per entry.
- `mount -uw /mnt/system` assumed to be the right remount for /etc/eso/production (migration of
  smartphone_integrator.json).
- MIGSTOCK adds the stock content.kzb (53 MB) to every card with migration on.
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
