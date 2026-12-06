<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Contributing to OEMUnlocker

OEMUnlocker by Realslow.7 (Instagram @realslow.7) gets better with every car it is tested on. There are three ways
to help. All of them need the same car facts.

## Required car facts (every report and every fix)

- **Car model** (A6 / S6 / RS6 / A7 / S7 / RS7, Avant / Sportback / Sedan)
- **Model year**
- **Body**: C7 or C7.5 (C7.5 = facelift, model year 2016 and later)
- **MMI train / version**, exactly as the MMI shows it in MENU > Setup MMI > Version information, e.g.
  `MHI2_US_AU57x_K3341_MU1426`
- **Audi connect**: yes / no
- **What was changed** (which mods / changes were on the card)
- **What worked and what did not**, per change

Do **not** include your VIN or your DS1 Wi-Fi password anywhere (see [SECURITY.md](SECURITY.md)).

## 1. Report a car test (most wanted)

Open an issue with the **Car test report** form. Attach:

- the card's `oemunlocker/plan.json` and/or `oemunlocker/plan.txt` (they never contain the Wi-Fi password or VIN),
- the install log(s) `oemunlocker/logs/*.txt` and, if you made one, `export_log.txt`,
- photos of the MMI screens (no VIN, no plate).

Do **not** attach the whole card or a zip of it: if you entered a DS1 Wi-Fi password, the card's `ds1.conf` holds it.

## 2. Submit a working fix

You changed something (a file of this repository, or a setting) and it now works on your car? Please send it.

**Pull request (preferred):**

1. Fork the repository on GitHub and make a branch (e.g. `fix/k3663-rsmode-text`).
2. Make your change. Keep the header line `OEMUnlocker — (c) Realslow.7 — 7.wolslaeR` in every source file you
   touch and in new files you add.
3. Run the tests: `py -3 installer/tests/run_all.py` (needs your own K3341 firmware added for the full run; without
   it the firmware tests are skipped) and, for the on-car Java, `py -3 unit/build_jar.py` (needs a JDK 11+).
4. If you changed a mod's status, edit `shared/hardware_status.json` and run `py -3 tools/make_status_table.py`.
5. Open a pull request with the template. Fill in the car facts and how you tested it on the car.

**No GitHub/git experience?** Open an issue with the **Working fix submission** form and attach the changed files
(or describe the change), plus the car facts, the plan and the logs.

By contributing you agree that Realslow.7 may use, change and publish your contribution as part of OEMUnlocker under
its licence (PolyForm Noncommercial 1.0.0) and under other terms Realslow.7 chooses. Only send what you made yourself:
no Audi files (pictures, fonts, texts, kzb, jars, firmware), no code from mib-cluster-map or other projects whose
licence does not allow it.

## 3. Report a bug in the app

Use the **Bug report** form for problems on the PC (app does not start, preview fails, export fails). Attach the
error text, `app/oemunlocker_app.log` (start with `"Start OEMUnlocker.bat" --console` for more output) and your
Windows and Python versions.

## What happens with reports

Realslow.7 reviews them, updates `shared/hardware_status.json` (a mod becomes **Verified** only with a car report or
log) and merges working fixes. Per-train facts go into `firmware/<TRAIN>/REPORT.md`.

## Code rules (short)

- Read [ARCHITECTURE.md](ARCHITECTURE.md) first: one build plan is the single source of truth for the preview and
  the card; never a "preview-only fix".
- Paths on the unit are absolute (`/mnt/app/eso/...`). On-car shell scripts are POSIX sh, LF, no `set -e` tricks
  (`if/then/fi`, never `[ x ] && cmd`).
- Texts are changed by module and id in the train's own `lang_data.zip`, never by byte offset.
- No owner data in anything committed: no VINs, no Wi-Fi passwords, no unit backups, no private photos.
