<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker

**OEMUnlocker by Realslow.7** (Instagram [@realslow.7](https://www.instagram.com/realslow.7/)) is a free Windows
toolkit for the MMI (MIB2 High) of the Audi **C7 / C7.5 A6, S6, RS6, A7, S7, RS7**. It emulates your car's MMI on
your PC, lets you edit it (texts, pictures, your own pages and buttons, touch pad 1-6, steering wheel star key, the
DS1 (Dyno Spectrum) gauge app, car look and more) and exports **one SD-card update** that installs exactly what the
preview shows. Every file it replaces is backed up on the unit and on the card, and the uninstall puts them back
(the uninstall is built but not yet confirmed on a car).

> [!WARNING]
> **OEMUnlocker modifies the software of your car's MMI. You use it entirely at your own risk.**
> Most features are **not tested on a real car yet** (see the status table below). A bad install can leave the MMI
> not working until it is restored, and changing the unit's software may affect your warranty. Only use it on your
> own car, with the engine running or a battery charger connected, and keep the SD card it made (it holds the
> backups). Nothing in this project is made, checked or approved by AUDI AG, Harman or e.solutions.

## What you need

- Windows 10 or 11 (64-bit).
- **Python 3.10 or newer, 64-bit** from [python.org](https://www.python.org/downloads/windows/) (tick
  *Add python.exe to PATH*). Python 3.11 is the most tested.
- Internet **once**, so the starter can install the Python packages (Pillow, numpy, dissect.qnxfs, and on Python
  3.10/3.11 python-lzo).
- Microsoft Edge (built into Windows) or Google Chrome for the app window.
- **Your own MMI firmware update** for your MMI version (the unpacked Audi SWDL update folder, the one with
  `metainfo2.txt` and `MMX2\` in it, for example `MHI2_US_AU57x_K3341_MU1426`). OEMUnlocker never ships Audi files:
  it reads the stock MMI files from your update on your PC.
- An SD card (FAT32) for the update. The car: MMI with a working SD slot.

Optional, only for developers: a JDK 11+ (`JAVA_HOME`) to rebuild the on-car jar from source
(`py -3 unit/build_jar.py`; the release already has `unit/out/OEMUnlocker.jar`), Git for Windows (the installer
tests run the on-car scripts with its dash/bash/gawk), Node.js (one JavaScript test).

## Quick start

1. Download this repository (green **Code** button > **Download ZIP**, then unzip it, or `git clone`).
2. Double-click **`Start OEMUnlocker.bat`**. The first start makes a `.venv` folder and installs the Python
   packages (a minute or two); later starts are quick. The app opens in its own window
   (`http://localhost:8777/`, only reachable from your PC).
3. **Setup** tab: the check shows what is missing. Under **Add my firmware**, paste the folder of your unpacked
   MMI update and press **Add** (about 10 s to 2 min).
4. Click the car button (top left) and run the **setup wizard**: MMI version, (optional) VIN, model, year,
   Audi connect, options. The first start of the emulator for a new MMI version reads its screens (about 7 min, once).
5. Edit in the **Emulator** / **Edit** tabs or turn on **Available mods**. **Export** shows every change with its
   status; uncheck what you don't want and export the card.
6. Copy the card folder to an empty FAT32 SD card and install it in the car.

Step by step: **[docs/GUIDE.md](docs/GUIDE.md)**. How to test safely and what
to report: **[docs/TESTING.md](docs/TESTING.md)**.

## Stock car or the RealSlow.7 RS 7

OEMUnlocker works the same on a stock car. The RealSlow.7 model is an extra for RS 7 owners and is **off unless you
tick it**.

| | Stock model (default, every car) | RealSlow.7 model (opt-in, RS 7 only) |
|---|---|---|
| 3D car (drive select, CAR menu) | your car's own Audi model, read from your firmware | the lowered RealSlow.7 RS 7 body (grille restore, trim split, texture-seam fix) |
| Wheels | stock wheels; Customize Car > Rims offers the other C7 cars' wheels | add **Stance SF10** wheels (separate tick) with the "SF10 Grey" rim finish |
| How to turn it on | nothing to do | car panel > **RealSlow.7 options**: tick "RealSlow.7 body" and/or "Stance SF10 wheels" |
| Setup MMI > Customize Car > **Car model** | first row = the model your car shows from the factory, then the other C7 cars. A stock **RS 7 shows the A7 model**, so its menu reads **"A7 Sportback (Factory)"** and offers **"RS 7 Sportback"** | the RS 7 row reads **"RealSlow.7 RS 7 body"**: pick it to see the body |
| Back to standard | Car model > "RS 7 Sportback" (standard RS 7) or the "(Factory)" row | export again without the tick, or uninstall |
| Status | the Setup MMI Customize Car menu of this release: not tested on a car yet | body and SF10 = the same bytes as the owner's RS 7 (seen working on that car); not tested on another car |

Every stock car (A6, S6, A7, S7, RS 6, and the RS 7 itself) gets the **standard RS 7 Sportback** in Car model. The RealSlow.7
files only change the RS 7 3D model, never the rest of the MMI, and need the stock RS 7 `content.kzb` of the
K3341/K3324/K3663 firmware (the builder checks the whole file first and refuses anything else).

## Help make OEMUnlocker better

Most mods have only been tried on a few cars. If you test a card on your car, please report what worked and what
did not, with your **car model, model year, body (C7 / C7.5) and MMI version / train** (for example
`MHI2_US_AU57x_K3341_MU1426`, shown in MENU > Setup MMI > Version information). If you fixed something, send your
working version. See **[CONTRIBUTING.md](CONTRIBUTING.md)**: issue forms for car test reports, working fixes and
bugs. **Never post your VIN or your DS1 Wi-Fi password** ([SECURITY.md](SECURITY.md)).

## Status

Generated from [`shared/hardware_status.json`](shared/hardware_status.json) by `tools/make_status_table.py`. The app
shows the same status beside every change and warns on anything that is not verified on a car.

<!-- status-table:begin (made by tools/make_status_table.py) -->

### Supported MMI versions (trains)

| MMI train | Platform | OEMUnlocker |
|---|---|---|
| `MHI2_US_AU57x_K3341` | MHI2 High, North America | Supported. Reference train: the emulator and most work were made on it. |
| `MHI2_US_AU57x_K3324` | MHI2 High, North America | Supported. Profile tools checked; not tested on a car with OEMUnlocker yet. |
| `MHI2_ER_AU57x_K3663` | MHI2 High, Europe / RoW | Supported. Profile tools checked; not tested on a car yet (17 languages). |
| `HN+R_US_AU_K0942` | MMI 3G+ | Not yet (coming later). |
| `other MHI2 trains` | MHI2 High | Add your firmware and try; please report (see CONTRIBUTING.md). |

### Mods (37 Verified, 9 Untested, 6 Broken, 4 Not possible, 3 Preview only)

**Verified** = seen working on at least one real car. **Untested** = built, never confirmed on a car. **Broken** = known not to work on a car. **Not possible** = the MMI cannot do it. **Preview only** = shown in the emulator, never exported.

Important: "Verified" means the feature was seen working on a real car with an earlier, private OEMUnlocker package. This public release has a rebuilt runtime and installer, so **every card it makes is still a test**: start with one small change (see docs/TESTING.md) and report back.

| Mod | Status | What the car does |
|---|---|---|
| Camera/parking screen car picture (RealSlow.7 bonnet) | **Verified** |  |
| 3D car angle on drive select (angle list) | **Verified** |  |
| RealSlow.7 car body (v6 mesh, grille, titanium trim) in content.kzb | **Verified** |  |
| DS1 gauges on the virtual cockpit, old-system cards (H.264 into stream-player + libgal_hook) | **Verified** | Gauges show in the cluster (RS7, S6, S7, old-system cards); boost digits overlapped (photo); player ended on 'no DS1 data'/'Bad socket'. OEMUnlocker's export uses its own output instead (untested). |
| Customize Car key + own glass pages on Audi drive select | **Verified** |  |
| Trace logs only with DEBUG_LOGS.txt on the card (v101) | **Verified** |  |
| DS1 warnings as MMI pop-up dialog (#albar, v97) | **Verified** |  |
| DS1 (Dyno Spectrum) gauge page in the MMI browser (ds1ui.html via Ds1Web) | **Verified** | The DS1 app works on the car (RS7, S7; user 2026-12-06). On cars without Audi connect only the MENU label positions are off (issue.menu_labels_shifted_no_connect), not the app. customer S6 v80 (no Wi-Fi creds on the card |
| Corner soft keys -> 4 DS1 screens / knob control | **Verified** |  |
| DS1 page extras: presets, gauge styles/sizes, maps switch, dyno/compare/flash/history/timers, splash, status line | **Verified** |  |
| DS1 fault codes read / clear | **Verified** |  |
| DS1 page full screen (browser cfg 800x480) | **Verified** |  |
| DS1 CSV logging to the card (DS1_logs) | **Verified** | Writes real CSVs dated by the DS1/MMI clock. |
| Setup MMI 'Dyno Spectrum' line | **Verified** |  |
| Setup MMI > Wi-Fi page (DS1 join) | **Verified** |  |
| DS1 Wi-Fi + REC icons in the native status bar (8840/8841/9114) | **Verified** |  |
| DS1 Wi-Fi join from SSID+password baked on the card (ds1_wifi.conf/ds1_wifi.txt) | **Verified** | Joins when the card carries SSID+password; link then drops (see issue.ds1_wifi_drop). |
| FEC/SWaP feature codes via a separate M.I.B. card (user downloads M.I.B. from GitHub; OEMUnlocker verifies it and writes addFecs.txt for the train) | **Verified** | Codes only take effect after M.I.B. patches the ifs-root; no pre-patched ifs-root for K3341/K3324/K3663 could be obtained (mibsolution sites down). RS7 unit has M.I.B. installed, ifs-root not patched. |
| Green menu 'OEMUnlocker' entries (status / install / save logs / uninstall) | **Verified** |  |
| Whole-package install via green menu / SWDL | **Verified** |  |
| MENU tile 'Dyno Spectrum' replacing Audi connect (launch_mode=app) | **Verified** | Cars with Audi connect: tile + DS1 app work 100% (user 2026-12-06). Cars without Audi connect: tile shows and the app works, but the MENU labels are shifted (issue.menu_labels_shifted_no_connect). |
| DS logo picture on the MENU tile (HMI pictures 8702-8704) | **Verified** | Known side effect: 8702-8704 are shared with Audi connect, so the globe is replaced by the DS logo wherever Audi connect shows it (an earlier car run showed this). |
| MENU labels on cars without Audi connect: card PUTs each with-online twin .wlc over its NoOnline .wlc | **Verified** | Not tried on a car yet (user 2026-12-06). |
| Paint colours, calipers, liveries, custom colours/uploads | **Verified** |  |
| RealSlow.7 body as an OEMUnlocker car option (carlook recipe kzb_set realslow7_body, RS 7 only) | **Verified** |  |
| Individual -> 'RS Mode' / 'Set RS Mode' texts (lang_data) | **Verified** |  |
| Stance SF10 wheel + rim colours | **Verified** |  |
| Stance SF10 wheels as an OEMUnlocker car option (carlook recipe kzb_set stance_sf10, RS 7 only) | **Verified** |  |
| Steering wheel star (*) button: press / hold actions (key code 50) | **Verified** | The star button runs the chosen press / hold actions (user 2026-12-06). |
| Star key hold = RS Focus (drive select profile 7 + open DS1 page) | **Verified** | Profile 7 + DS1 page work on non-heated wheels; the ESC part does nothing (see mod.esc_sport). |
| Third-party runtime parts in the package (NavActiveIgnore, VCAndroidAuto, turn_by_turn, fast_start, CarPlay wheel zoom, carplay_hack) | **Verified** |  |
| Touch pad fields 1-6 remap (drive select profiles etc.) | **Verified** | Field press is caught and the profile request is sent (log); the user confirms the touch pad 1-6 buttons work fine (2026-12-06). |
| Field pop-up (small box naming the mode) | **Verified** | The small pop-up naming the mode shows correctly after a touch pad field press (user 2026-12-06). |
| Setup MMI 'Touch pad & buttons' page (slots, star press/hold lists) | **Verified** |  |
| Touch pad swipes -> knob turns | **Verified** |  |
| TPMS disable | **Verified** |  |
| Uninstall / revert to stock | **Verified** |  |
| MMI 3G+ install route: SWDL finalScript (CRC32 metainfo2, no signature) | **Untested** | On a car: UNTESTED. The genuine package carries NO signature (CRC32 only), so the earlier HN+R error 150 was a component/variant check, not a crypto gate. Whether a locked unit runs our finalScript with no flashed compon |
| MMI 3G+ probe card (reads version/variant, lists files, logs to card, changes nothing) | **Untested** | On a car: UNTESTED. Designed to be risk-free (no component is flashed; if the finalScript does not run, nothing happens and the card is simply removed). |
| Auto-run on card insert (Swdlautorun.txt) | **Untested** |  |
| 'Teach the steering wheel button' (learn the button's key code, Setup MMI) | **Untested** |  |
| DS1 gauges on the virtual cockpit, OEMUnlocker's own output (DSI image displayable on the NAV/map tab) | **Untested** | Built, not tested on a car yet. Needs the virtual cockpit with map in the cluster already coded; shows on the NAV/map tab. |
| MMI 3G+ green engineering menu enable (sqlite.xml key 4100 / statusline 4103) | **Untested** | On a car: UNTESTED via our card. The SAME result is reachable with VCDS/OBDeleven on 5F (ch 6 = 1 pre-facelift; Developer Mode on the facelift) with no card and no brick risk. |
| Heated-steering-wheel button hold as the star key (cars with a heated wheel: press stays the heating) | **Untested** |  |
| MMI 3G+ custom start logo (800x480 PNG carried on the card, imported via the green menu) | **Untested** | On a car: UNTESTED. Needs the green menu enabled and a manual import step from the card; not a one-shot auto-install. |
| Custom startup screen (splashscreen .canim) | **Untested** |  |
| Customize Car on air-ride cars (lift line route) | **Broken** | Menu cursor started on the lift line; presses moved the suspension. |
| Customize Car as renamed factory 'Car look' line in Setup MMI (customer v98-v101) | **Broken** | v98: line did not appear. |
| Touch-pad mouse cursor on the DS1 page | **Broken** | Cursor shows; clicks miss. |
| DS1 'Tuning' / Ds1Page drawn as native page inside MMI menus (v74-v77, Setup test page) | **Broken** | Overlays stock menus; key presses throw NPEs into the HMI error handler. |
| Join the DS1 from our in-app Wi-Fi page / password keyboard | **Broken** | Joining from the MMI page makes the DS1 restart. |
| Bottom-left 'DS1' launch button (launch_mode=button, Java default) | **Broken** |  |
| Set ESC Sport from the MMI (part of RS Focus) | **Not possible** | setBrakeEscMode(1) is sent, ESC stays mode 0. |
| Values on the head-up display | **Not possible** | C7 HUD (J898) takes no free text. |
| Universal MMI-only firmware update | **Not possible** | Amp cannot be removed from a signed Audi pack. |
| Per-car VIN gate | **Not possible** |  |
| Car systems 3D glide + overlays | **Preview only** |  |
| Coding / adaptation what-if panel | **Preview only** |  |
| MMI 3G+ (HN+R K0942) packages / page | **Preview only** |  |

Known open issues (3 Verified, 2 Untested, 17 Broken): see [docs/STATUS.md](docs/STATUS.md).

<!-- status-table:end -->

## What is in this repository

| Folder | What |
|---|---|
| `app/` | the desktop app (local web server + UI): setup wizard, emulator, edit mode, Available mods, Export |
| `installer/` | card builder, on-car installer (`install.sh`), virtual installer for the preview, tests |
| `unit/` | our on-car Java runtime (`com.realslow7.oemunlocker`) and its build; `unit/out/OEMUnlocker.jar` |
| `cockpit/` | our virtual-cockpit gauge renderer (built, untested on a car) |
| `firmware/tools/` | tools that read YOUR MMI update: `add_firmware.py`, `make_profile.py`, `extract_emulator_data.py` |
| `patchers/` | catalogue of third-party patchers (M.I.B. etc.) with licences; linked, not bundled; FEC list |
| `shared/` | hardware-status registry, shared constants, `shared/art/make_tile_art.py` |
| `audit/` | the truth table: what was seen on real cars |
| `ARCHITECTURE.md` | the design contract every part is built to |

Not in this repository, on purpose: Audi firmware files, pictures, fonts, texts or jars (made on your PC from your
own update), built SD cards, car profiles, VINs and Wi-Fi passwords, third-party patchers (M.I.B. is linked:
[Mr-MIBonk/M.I.B._More-Incredible-Bash](https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases)).

## Licence

OEMUnlocker is **source-available, non-commercial**: [PolyForm Noncommercial License 1.0.0](LICENSE).
You may use, study, change and share it for non-commercial purposes, keeping the `Required Notice` line.
**Any commercial use (selling it, selling cards or installs made with it, paid services) needs written permission
from Realslow.7** (Instagram @realslow.7). Third-party parts keep their own licences: see [CREDITS.md](CREDITS.md).

Credit: **OEMUnlocker by Realslow.7** (Instagram @realslow.7).
