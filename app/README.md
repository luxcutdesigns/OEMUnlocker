<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker (desktop app)

OEMUnlocker by Realslow.7 (Instagram @realslow.7). Emulates an Audi C7 / C7.5 MMI (MIB2 High), lets you edit it,
and exports ONE SD-card update that matches the preview. Contract: `../ARCHITECTURE.md`.

## Launch
- Double-click `Start OEMUnlocker.bat` in the repository root (makes `.venv`, installs `requirements.txt`, then runs
  `OEMUnlocker.pyw`). It starts the local server on port **8777** and opens an Edge/Chrome app window; closing the
  window stops the server. First start: the **Setup** tab checks the PC and runs "Add my firmware".
- Without the launcher: `py -3 server.py [port]` and open `http://localhost:8777/`.
- Log of the launcher: `oemunlocker_app.log`.

## Use
1. Setup wizard (first start, or the car button top left): MMI version, VIN (optional, only to set up the emulator:
   model year + model are decoded from it; nothing is locked to it and it never goes into a package), model, year,
   Audi connect, Audi smartphone interface, head-up display, heated steering wheel, air suspension.
   Profiles: `profiles/<VIN>.json` (+ `<VIN>.changes.json`, `<VIN>.assets/`), reopenable from the wizard.
2. **Emulator**: the MMI read from a virtual unit = firmware/<TRAIN>/unit with your plan INSTALLED by the installer
   team's virtual installer (build_card --plan-only -> virtual_install.py -> extract_emulator_data.py), cached per plan
   checksum. While that runs (or if it fails) the stock unit is shown, labelled as such.
3. **Edit** ("Edit this page"): taps pick what to edit (text, picture, add a page / a button on your own pages,
   the car). Things the real unit cannot do are shown as not editable, with the reason.
4. **Available mods**: mods for this car / firmware / options with their hardware status; enabling one adds changes.
5. **Export**: every change with a checkbox and its hardware status. Unchecking removes it from the preview too.
   One export = one card made by installer/builder/build_card.py and checked by check_card.py (both outputs shown,
   and saved in exports/<name>/export_log.txt next to the card).
6. **Setup**: first-run check (`lib/setup.py`, `GET /api/setup`) and "Add my firmware" (runs
   `firmware/tools/add_firmware.py` on the user's own MMI update folder, `POST /api/firmware/add`).
7. **Patchers**: linked third-party patchers with version, licence text and credits. **About**: credits, what is stubbed.

## Layout
```
OEMUnlocker.pyw      launcher (app window, port 8777)
server.py            stdlib HTTP server + JSON API (endpoint list in its docstring)
lib/                 project.py (profiles, changes) planner.py (changes -> installer plan oemu.plan/1)
                     vu.py (virtual unit pipeline) coding.py (firmware/tools/coding_from_profile.py per car)
                     configs.py (unit/CONFIG_FORMATS.md files)
                     hw.py (hardware status) catalog.py (mods, FEC, patchers) export.py mark.py paths.py
tools/make_hmi_side.py   per-train MENU layouts (wlc), wizard icons (content.kzb), hard keys (lsd.jxe)
data/                mods.json (catalogue), hw_fallback.json (until shared/hardware_status.json)
web/                 index.html, css/, js/main.js (shell) state.js (shared state + API) wizard.js mods.js export.js
                     patchers.js about.js, js/emu/ (emulator + edit mode), js/car/ (car editor)
profiles/ exports/ cache/   PC-only data (never shipped)
```
