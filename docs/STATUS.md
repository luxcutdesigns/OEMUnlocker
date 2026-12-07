<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker status (made from shared/hardware_status.json)

Made by `tools/make_status_table.py`. Do not edit by hand: change `shared/hardware_status.json` (through a car test report, see [TESTING.md](TESTING.md)) and run the tool again.

## Mods

| Mod | Status | What the car does |
|---|---|---|
| 3D car angle on drive select (angle list) | **Verified** |  |
| RealSlow.7 car body (v6 mesh, grille, titanium trim) in content.kzb | **Verified** |  |
| DS1 gauges on the virtual cockpit, old-system cards (H.264 into stream-player + libgal_hook) | **Verified** | Gauges show in the cluster (RS7, S6, S7, old-system cards); boost digits overlapped (photo); player ended on 'no DS1 data'/'Bad socket'. OEMUnlocker's export uses its own output instead (untested). |
| Customize Car key + own glass pages on Audi drive select | **Verified** |  |
| DS1 (Dyno Spectrum) gauge page in the MMI browser (ds1ui.html via Ds1Web) | **Verified** | The DS1 app works on the car (RS7, S7; user 2026-12-06). On cars without Audi connect only the MENU label positions are off (issue.menu_labels_shifted_no_connect), not the app. customer S6 v80 (no Wi-Fi creds on the card |
| Corner soft keys -> 4 DS1 screens / knob control | **Verified** |  |
| DS1 page full screen (browser cfg 800x480) | **Verified** |  |
| DS1 CSV logging to the card (DS1_logs) | **Verified** | Writes real CSVs dated by the DS1/MMI clock. |
| DS1 Wi-Fi + REC icons in the native status bar (8840/8841/9114) | **Verified** |  |
| DS1 Wi-Fi join from SSID+password baked on the card (ds1_wifi.conf/ds1_wifi.txt) | **Verified** | Joins when the card carries SSID+password; link then drops (see issue.ds1_wifi_drop). |
| Green menu 'OEMUnlocker' entries (status / install / save logs / uninstall) | **Verified** |  |
| Whole-package install via green menu / SWDL | **Verified** |  |
| MENU tile 'Dyno Spectrum' replacing Audi connect (launch_mode=app) | **Verified** | Cars with Audi connect: tile + DS1 app work 100% (user 2026-12-06). Cars without Audi connect: tile shows and the app works, but the MENU labels are shifted (issue.menu_labels_shifted_no_connect). |
| Individual -> 'RS Mode' / 'Set RS Mode' texts (lang_data) | **Verified** |  |
| Stance SF10 wheel + rim colours | **Verified** |  |
| Steering wheel star (*) button: press / hold actions (key code 50) | **Verified** | The star button runs the chosen press / hold actions (user 2026-12-06). |
| Star key hold = RS Focus (drive select profile 7 + open DS1 page) | **Verified** | Profile 7 + DS1 page work on non-heated wheels; the ESC part does nothing (see mod.esc_sport). |
| Touch pad fields 1-6 remap (drive select profiles etc.) | **Verified** | Field press is caught and the profile request is sent (log); the user confirms the touch pad 1-6 buttons work fine (2026-12-06). |
| Field pop-up (small box naming the mode) | **Verified** | The small pop-up naming the mode shows correctly after a touch pad field press (user 2026-12-06). |
| Setup MMI 'Touch pad & buttons' page (slots, star press/hold lists) | **Verified** |  |
| Auto-run on card insert (Swdlautorun.txt) | **Untested** |  |
| 'Teach the steering wheel button' (learn the button's key code, Setup MMI) | **Untested** |  |
| Camera/parking screen car picture (RealSlow.7 bonnet) | **Untested** |  |
| DS1 gauges on the virtual cockpit, OEMUnlocker's own output (DSI image displayable on the NAV/map tab) | **Untested** | Built, not tested on a car yet. Needs the virtual cockpit with map in the cluster already coded; shows on the NAV/map tab. |
| Trace logs only with DEBUG_LOGS.txt on the card (v101) | **Untested** |  |
| DS1 warnings as MMI pop-up dialog (#albar, v97) | **Untested** |  |
| DS1 page extras: presets, gauge styles/sizes, maps switch, dyno/compare/flash/history/timers, splash, status line | **Untested** |  |
| DS1 fault codes read / clear | **Untested** |  |
| Setup MMI 'Dyno Spectrum' line | **Untested** |  |
| Setup MMI > Wi-Fi page (DS1 join) | **Untested** |  |
| FEC/SWaP feature codes via a separate M.I.B. card (user downloads M.I.B. from GitHub; OEMUnlocker verifies it and writes addFecs.txt for the train) | **Untested** | Codes only take effect after M.I.B. patches the ifs-root; no pre-patched ifs-root for K3341/K3324/K3663 could be obtained (mibsolution sites down). RS7 unit has M.I.B. installed, ifs-root not patched. |
| Heated-steering-wheel button hold as the star key (cars with a heated wheel: press stays the heating) | **Untested** |  |
| DS logo picture on the MENU tile (HMI pictures 8702-8704) | **Untested** | Known side effect: 8702-8704 are shared with Audi connect, so the globe is replaced by the DS logo wherever Audi connect shows it (an earlier car run showed this). |
| MENU labels on cars without Audi connect: card PUTs each with-online twin .wlc over its NoOnline .wlc | **Untested** | Not tried on a car yet (user 2026-12-06). |
| Paint colours, calipers, liveries, custom colours/uploads | **Untested** |  |
| Third-party runtime parts in the package (NavActiveIgnore, VCAndroidAuto, turn_by_turn, fast_start, CarPlay wheel zoom, carplay_hack) | **Untested** |  |
| Touch pad swipes -> knob turns | **Untested** |  |
| TPMS disable | **Untested** |  |
| Uninstall / revert to stock | **Untested** |  |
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
| Custom startup screen (splashscreen .canim) | **Preview only** |  |

## Known issues

An issue stays **Broken** until a car log or a car test confirms the fix.

| Issue | Status | What the car does |
|---|---|---|
| MENU tile needs an Audi connect slot; logo shares picture ids | **Verified** | Resolved: the tile shows and opens the DS1 app without Audi connect too. What remains is the label shift (issue.menu_labels_shifted_no_connect); the shared logo ids are a known side effect of mod.menu_tile_logo. |
| New popup ids refused / popup shape wrong | **Verified** | Fixed for the borrowed popup 60087 (v77 box). New popup ids stay refused, so none are used. |
| Auto-run on insert never confirmed | **Untested** |  |
| Star hold dead on heated-wheel car (S7, first v87 flash) | **Untested** | First v87 flash: holding the button did nothing (log inconclusive). The current build is untested on a heated wheel (user 2026-12-06). |
| v101 ships mib-cluster-map parts (libgal_hook.so, stream-player, enable/disable_hook.sh, lsd_jar.sh, scripts/*.sh, gal_dualscreen confs, profiles.conf, upstream jar classes) | **Broken** |  |
| v101 package texts disagree with its contents | **Broken** |  |
| Logs still written to /tmp (RAM) by default in v101 | **Broken** |  |
| VIN gate code shipped dormant; builder logs VINs on the PC; owner VIN hard-coded and sent to the browser | **Broken** |  |
| Customer DS1 Wi-Fi password baked into the package folder and zip | **Broken** |  |
| content.kzb / lang_data / pictures / browser cfg backups only on the SD card | **Broken** | Lose the card = no way back to stock for those files. Script/jar backups stay on the unit. |
| Cockpit boost digits drawn over each other | **Broken** | Ghost digits like '-19.0' over '-10.9'. |
| Cockpit drive-mode label stuck (Comfort) | **Broken** |  |
| DS1 Wi-Fi link drops 16-55 s after joining | **Broken** | Drops, then auto-rejoins; the CSV log stops/restarts. |
| Error 130 during S7 install (likely final-script timeout) | **Broken** |  |
| All MENU labels shifted (label positions only, not the DS1 app) on cars without Audi connect | **Broken** | Only on cars without Audi connect: the DS1 tile shows and the app works, but EVERY label above the MENU icons (not only the DS1 tile's) is shifted and not in place. Cause (Ds1Menu v88 notes): the 3D engine places the ico |
| Native-app switch left on the unit after removal (v93: Owner's manual opened the DS1 app) | **Broken** |  |
| Old ClusterMapGate.jar / ClusterMapSettings.jar / libgal_hook still active on cars | **Broken** | Upstream hook and gate jars are loaded at every boot. |
| MMI reboots when no SD card is in (customer S6, v100) | **Broken** | Unit reboots without a card. |
| REC icon shows as a black box in the status bar | **Broken** |  |
| DS1 page too heavy for the S6 browser (heap, freeze, blank) | **Broken** |  |
| Installer silently exits (set -e landmines; VIN-gate line, multi-line '&& {') | **Broken** | Install stops with no message; update_run.sh exits 0 anyway. |
| Vehicle settings opens Customize Car / Ds1Page errors in screen 60171 | **Broken** |  |
