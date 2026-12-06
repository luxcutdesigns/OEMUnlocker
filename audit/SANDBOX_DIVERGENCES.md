# SANDBOX DIVERGENCES: where the current sandbox fakes or differs from the unit (2026-12-05)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

For the new app team. Paths: `SB` = <project folder>/sandbox`, `PKG` = `...\SD_READY\OEMUnlocker_s6_v101`,
`CM` = `PKG\OEMUnlocker`, `JSRC` = `...\work\customize\src\local\clustermap\settings`, `PS` = `PROJECT_STATUS.md` line numbers.
Status ids refer to `hardware_status.json` / `TRUTH_TABLE.md`.

## What the new app must do differently (summary)
1. **Preview the package you are building.** The old sandbox previews nothing of v101. Its server-side "latest package" is v97 (`build_sd_package.py:237-245`). Every mod screen is drawn by JS from localStorage. No code reads `features.conf`, `touchpad.conf`, `ds1_wifi.conf` or `realslow7_ds1_page.conf` (A1-A3 below).
2. **Start from the car's stock look.** The old sandbox always opens on the RS7 "RealSlow.7" body with SF10 wheels, RS Mode texts and the RS7 camera car picture (A4, B9, B10). None of these are in v101.
3. **Every hand-made screen needs a config source and a status badge.** Drive-select Customize Car, the field popup, the star/heated logic, Wi-Fi, the status bar, the MENU tile and the green-menu output are all invented (B, D).
4. **Model the car's failure states,** not only its success: cockpit "waiting for DS1 / no player", Wi-Fi drops, DS1 restart on join, S6 page load timeouts, installer failures. The old sandbox can never show any of them (D35-D37).
5. **Use one build path.** Today four separate paths make cards: `/api/build-pack`, `/api/build-sd` on v97, `/api/export-ds1-card`, and hand scripts such as `build_s6_v101.py`. The sandbox UI cannot reproduce v101 (E44).
6. **Drop sandbox-only "fixes"** such as `fixHeated` (D33), the forced-visible MENU tile (C21) and the popup box that does not match the Java (D28).

## Concrete divergences (sandbox code reader, verified against the v101 files and the Java source)

### A. The sandbox does not use the package it claims to preview
1. `build_sd_package.py:237-245` `latest_package()` returns `SD_READY\OEMUnlocker_v97`; `OEMUnlocker_s6_v101`, `OEMUnlocker_v101base`, `OEMUnlocker_v99base` never match its regex. Every server feature that reads "the package" (GEM esd+text `server.py:1103-1110`, cockpit renderer jar `server.py:935-941`, `/api/packages`, build-sd base) uses v97.
2. v97 vs v101 differ: OEMUnlocker.jar (0b11aa61 vs e745b421: v101 has the v99 Features/CustomizeCar/CarFactory recompile and v101 log gating), enable_hook.sh (e236ec03 vs 659a78ad), stream-player (9687406c vs adf73a3e), features.conf (absent vs present).
3. No sandbox code reads `features.conf`, `touchpad.conf`, `ds1_wifi.conf`, `ds1_wifi.txt`, `package.conf` or `realslow7_ds1_page.conf` of any package for the MMI emulation (grep: only `server.py:25` reads features.conf, for GEM text). All mod state is localStorage (`hmi.js:67-71`, `carlook_panel.js:15-19`, `camera_view.js:35`, `wheel_panel.js:12-14`).
4. The default 3D data set is `data_v7wheel105` (`RealSlow.7 Sandbox.pyw:14`) = RS7 v7 body + SF10 wheel; v101 has CAR_MODEL=0 and dropped all body/SF10/caliper lists (`build_pack.py:735-741`). The sandbox shows a car the package never installs.
5. `app.js:229` `modelIdx = 2 // RS7 = RealSlow.7`, `app.js:476` labels it "RealSlow.7"; v101 relabels that model to "RS (RS6/RS7)" (`build_pack.py:471,518-529`).

### B. Screens shown that v101 does not install
6. Drive select top-left "Customize car" key always drawn and live (`hmi.js:256-257`). v101: CARLOOK_IN_SETUP=1 -> key stays stock (CarFactory.java:91; features.conf:18).
7. Glass "customize car" pages (`hmi.js:400-548`, self-described "sandbox design for a new mod page" :400) with RS7 groups, "Restart MMI" double-press (:519-522), "(Restart required)" headers (:418-420). Not in v101.
8. Air-ride "Raise / Lower vehicle" as Customize Car's first line (`hmi.js:512-516`): old v57 design. Java: AIR_RIDE keeps the stock Raise/Lower key and Customize Car moves to Setup MMI (Features.java:11-12, CarFactory.java:89-91). `build_pack.py:220` FEATURES note still repeats the old design.
9. "RS Mode" / "Set RS Mode" on drive select and touch pad from `hmi/hmi_data.json` driveSelect (modes[4]="RS Mode", setIndividual "Set RS Mode"); v101 RS_MODE=0 -> unit shows "Individual" (Features.java:61-63; lang_rs lists dropped build_pack.py:754).
10. Camera car: `camera_view.js:32` default `mod/218887`/`mod/218880` (RS7 bonnet pictures made by `tools/hood_detail.py`); v101 CAMERA_CAR=0, lib/camera_car dropped.
11. Car look side panel offers custom colours, rim/body uploads, light edits, car angle, data sets (`index.html:79-137`, `carlook_panel.js:1-4`) - none of which can reach v101 (they go only to the separate `build_sd_package` path on v97).
12. `pkg_sim.js:24-31` "Installed package" selector lists RS7_READY v12-v17 only; default `v17` (`hmi.js:562`). The overlay pictures it swaps in (`pkg_sim.js:57-61`, `hmi/img/v15_aussenbeleuchtung.png`) belong to those old packages.
13. "Cluster map mod" page `clusterMapPage()` (`hmi.js:884-902`, data `hmi_data.json` mod.clusterMap with phone map / main screen / local video / rear camera options) and cockpit.js header (:3-6) still describe cluster-map features the package excludes (package.conf CLUSTERMAP_WITHOUT=carplaymap,mirror,rvc,media,carplay). Unreachable now but still in code and exported in `window.__hmi.screens` (hmi.js:1247).
14. Startup screen editor (`startup.html`, `startup.js`) - not in any package (0 hits for splash/canim in v101 enable_hook.sh). Must be SANDBOX_ONLY.
15. MMI 3G+ page - self-declared design, not extraction (`mmi3g.js:3-5`); the 3G+ jar is a stub (`build_pack.py:574-577`).

### C. Screens v101 installs that the sandbox does not show (or shows differently)
16. Setup MMI "Customize Car" line (the factory Car look page, renamed) is the only Customize Car in v101 (`build_pack.py:474-492`, package.conf without `carlook`). Sandbox omits it on purpose with a now-false comment (`hmi.js:207-208`). `carLookPage()` (`hmi.js:905-929`) exists but nothing opens it.
17. Setup MMI touch line: car text = "Touch pad & buttons" (TouchSetup.java:110-120); sandbox line text "Touch pad" (`hmi.js:214`).
18. Setup MMI Wi-Fi line added unconditionally in sandbox (`hmi.js:213`, also hand list `hmi.js:874`); Java only with DS1_APP (Ds1Setup.java:49-52). Sandbox "Dyno Spectrum" line depends on a MENU-coding checkbox (`hmi.js:212`), Java on DS1_APP only (Ds1Setup.java:53-58).
19. Status bar: car shows DS1 Wi-Fi + LOG REC cells (Ds1StatusBar.java; `lib/status_icon`); sandbox draws stock SIM/"Google" (`hmi.js:56-65`).
20. MENU launch mode: Java default "button" draws a bottom-left "DS1" corner key (Ds1Menu.java:15-38,48-60,147-160); v101 seeds `launch_mode=app` (enable_hook.sh:2398-2407). Sandbox has no launch_mode at all (grep: 0 hits in web/ and server.py), so neither the button form nor the app/button switch is previewable.
21. Java app mode remaps NoOnline layouts to their with-online twin (Ds1Menu NOONLINE {3,5,6,11,17} -> WITHONLINE {0,2,1,9,8}, index 14 never). Sandbox instead offers a sandbox-only "forced visible" tile on the same NoOnline layout (`menu_layouts.js:36,85-89`, `hmi.js:714-716` dashed orange ring "UNCONFIRMED"), and its coding->layout rule is a file-name guess (`menu_layouts.js:10,39-52`).
22. MENU tile picture: sandbox `hmi/img/wiz_dynospectrum_{enabled,rollover}.png` (4.2 KB, sha 56e06ed0/e7bd8d36) is not the package's `lib/menu_icon/8702-8704.png` (b4a3fd7a, 27210572, 9bffb87b) nor the kzb_ds1_icon patch.
23. Car angle: v101 applies `lib/kzb_s7_angle_8deg.txt` (+46.5 deg absolute, enable_hook.sh:1262-1271); sandbox `carYaw` starts at 0 (`app.js:803`) and never loads the list.
24. Car look jar: on a non-v6 body (a customer's stock S6) the installer picks `OEMUnlocker_v5body.jar` (enable_hook.sh:2216-2220), which differs from OEMUnlocker.jar in CarLook / CarLookLines / CarLookTable (no Grille mesh group). Sandbox always shows "Grille mesh" (`hmi.js:401,417`; `carlook_panel.js`).
25. Third-party/upstream runtime pieces v101 installs that the sandbox never represents: NavActiveIgnore_Audi.jar, VCAndroidAuto*.jar (thirdparty/, 32+22 refs in enable_hook.sh), turn_by_turn.sh, fast_start.sh ("faststart" profile, enable_hook.sh:2290-2307), CarPlay roller zoom ("wheelzoom", enable_hook.sh:2069-2157), GAL LD_PRELOAD of libgal_hook.so into smartphone_integrator (enable_hook.sh:404-510,1447-1500). These change stock unit behaviour with no sandbox status.

### D. Same feature, different semantics
26. touchpad.conf ignored: sandbox fields from `hmi.js:1094` defaults + localStorage; Java reads card copies first then `realslow7_touchpad.conf` (Touch.java CONF, :34-35) and honours ENABLED/LOG_ONLY/SWIPES/STEP/POPUP/NO_PRESET_POPUP/HIDE_POPUPS/BTN_STAR_CODES/BACK_KEY (Touch.java:155-170). None of these exist in the sandbox.
27. Swipe step: sandbox 22 SVG px (`hmi.js:1124`) vs Java STEP=16 pad units (Touch.java:112,415). Up/down: Java only on list screens or the browser (Touch.java:373), sandbox on any non-drive-select screen (`hmi.js:1128`).
28. Popup box: sandbox `[8,382,250,40]` (`hmi.js:1103`, comment wrongly cites Ds1Popup.BOX) vs Java `{0,369,400,76}` (Ds1Popup.java:24).
29. Option label "Stock (radio presets)" (`hmi.js:1082`) vs Java "Stock (button / field unchanged)" (TouchSetup.java:48).
30. Action list: sandbox always lists DS1 page / logging / cockpit (`hmi.js:1085`); Java hides them per Features (Touch.available + TouchSetup.java:60-63). Same result on v101 only because all DS1 features are on.
31. RS Focus: sandbox selects mode by the text "RS Mode" (`hmi.js:1116`), always opens the DS1 page; Java uses profile number 7 (RS_FOCUS_PROFILE) and ESC (RS_FOCUS_ESC), DS1 page only with DS1_APP.
32. Star key: sandbox port models `Touch.heatedStar (v87)` (`wheel_keys.js:191-200`) - that method is gone from Touch.java (now `hardKey(..., Features.heatedWheel() ? "stock" : starPress, starHold, ...)`, Touch.java:346-353). The sandbox simulates logic the unit no longer runs.
33. Sandbox-only "proposed fix" toggle `fixHeated` (`wheel_keys.js:192,199`; `wheel_panel.js:13,135,151,162`) - not in Java. Classic "fixed in sandbox, not on hardware" case.
34. Heated wheel / air ride are sandbox toggles (`store.heated`, `store.airRide`, `hmi.js:1146,1247`), not HEATED_WHEEL / AIR_RIDE from features.conf.
35. Cockpit gauges default: sandbox on (`server.py:211`), Java off until the user switches them on (Ds1Cockpit.java readConf `COCKPIT_GAUGES` default "0"). Sandbox also never shows the car's failure states ("waiting for the DS1", "no stream-player on the unit", "the player ended", Ds1Cockpit.java:121-122,151,174).
36. Wi-Fi: sandbox password check is "8+ chars = success" (`hmi.js:786`), auto-connect from localStorage (`hmi.js:796-803`); Java uses ds1_wifi.conf SSID/PASSWORD/AUTO and ds1_wifi.txt. `DS1_CONF` (`hmi.js:835`) is an invented stand-in.
37. GEM: real scripts run on the unit; sandbox prints invented success text (`server.py:22-60`), so install/uninstall failures (e.g. the set -e landmines build_pack.py:356-391 hardens) can never appear in the sandbox.
38. Coding: the sandbox car is the owner RS7 (`hmi/fw/coding_rs7.json`, `menu_layouts.js:29-37` DEFAULT_CODING connect:true); v101 targets an S6 whose Audi connect coding decides whether the launch_mode=app tile even appears (memory note: app mode needs Audi connect).

### E. Builder / package internal inconsistencies (sandbox fixes vs package text)
39. `WHATS_INCLUDED.txt:13` says "[ ] Customize Car menu" (not included) while features.conf has CUSTOMIZE_CAR=1 and the Setup page is wired: `build_pack.py:834-837` builds the list from `feats` before `:816-819` forces CUSTOMIZE_CAR=1.
40. `VERSION.txt` / `metainfo2.txt:45` say "OEMUnlocker v97" for the folder named v101 (release name inherited from the v101base; version_stamp reads it, build_pack.py:52-62).
41. `README_OEMUnlocker.txt` (package root) still advertises RS7 body, SF10 wheels, camera car pictures, RS Mode, cluster map / CarPlay map (lines 1-15) - none are in v101.
42. `MENU_ICON` and `DS1_ONLY` are written to features.conf (`build_pack.py:791-792`) but nothing reads them: not Java (grep JSRC: 0 hits), not enable_hook.sh (only VIN_CHECK and DS1_APP via pack_get, enable_hook.sh:35-36). The docstring claim "DS1_ONLY=1 tells the installer to leave drive select ... stock" (`build_pack.py:695`) is false.
43. `build_pack.py:12-13` docstring / `index.html:214` still describe a VIN-locked package as the norm; v101 is VINLESS but carries the full VIN gate code (enable_hook.sh:18-78) and the seller gate-jar block (enable_hook.sh:2158-2191), both dormant.
44. The sandbox build dialog cannot produce v101: `/api/build-pack` (`server.py:1120-1125`) passes no `launch_mode`, `factory_carlook`, `angle_list`, `revert_stock`; v101 needs `build_s6_v101.py`. Two other independent paths also make cards: `/api/build-sd` (`build_sd_package.build`, server.py:1093-1102) and `/api/export-ds1-card` (server.py:1226). Not "one build plan".

## Sandbox claimed fixed or working; the car says otherwise or never confirmed (project history)

| Quote | Source | Why it matters |
|---|---|---|
| "Last updated: 2026-12-04 (customer S6 v99: WORKING Setup-MMI Customize Car via CUSTOMIZE_CAR=1 ...)" | PS L3 | Header says WORKING; same entry PS L5 "NOT car-tested" and PS L6 "proof is code-level ... **Needs a car test**". |
| "**Sandbox cannot functionally emulate the MIB2 Setup-MMI state-machine flow** ... hmi.js ... hardcodes the carlook line "left out"" | PS L6 | Sandbox does not show a customer's package as it installs. |
| "[x] 3D MENU icon: Dyno Spectrum logo (v26e: HMI pictures 8702-8704 ...)" | PS L303 | Ticked done; car v26e = "still globe" (MEM:mmi-wifi-ds1) and the tile is now label-only (MEM:menu-tile-icon-slot). |
| "[x] **Sandbox**: "Dyno Spectrum" replaces "Audi connect" on the main menu (official logo; grey when not selected, colour when selected)" | PS L278 | Car tile has no logo; on S7 no tile at all. |
| "Emulation brought to v32: ... field popup "2. Comfort"; star hold (cluster controls) = RS Focus" | PS L253 | Field popup was a full-width red box on car until v76 (PS L105). |
| "v34 with the touch pad field popup as a small floating box ... sandbox matches" / "Sandbox popup 250x40" | PS L213, L202 | Car: popup never reshaped v38-v75 (PS L105). Classic sandbox-fixed / car-broken. |
| "[x] Sandbox: Vehicle functions > Dyno Spectrum = boost arc along the tach curve ..." and "Added sandbox-only Vehicle functions > Dyno Spectrum" | PS L257; MEM:sandbox-cockpit | Removed v62: "never worked on the car" PS L180. |
| v88 knob: "Checked in the sandbox (Chrome): maps turn sends nothing, press sends /map?n=2 once ..." | PS L70 | Car v89: "Knob "not working at all"" PS L65; v88 "works" maybe "the browser's own focus fallback". |
| v67 Wi-Fi keyboard: "Verified end-to-end in the sandbox browser (server.py `/wifi` simulation added)" | PS L150 | Car: in-app join makes the DS1 restart (MEM:ds1-wifi-built-in). |
| v92 splash: "Previewed in the sandbox emulator (localhost:8765/ds1/), no JS errors" | PS L51 | no car result. |
| v71 presets: "Verified in Chrome on a TEST server on :8766" | PS L121 | no car result. |
| v69: "Verified in Chrome: '95 Hz' left of REC, list + switch, renderer output changes" | PS L126 | no car result. |
| v55: "prefsSync ... checked in the sandbox incl. a full storage wipe" | PS L192 | no car result. |
| v53: "Checked in the sandbox: 7 gauges x 4 styles keep their size" | PS L194 | no car result. |
| website preset "loaded through the REAL ds1ui.html (sandbox /ds1/ Presets>Load)" | PS L137 | PS L140 still lists "confirm the DS1 app reads this designer's exported ... format". |
| v89c: "Sandbox: left/right, fast 5, stale all correct"; v89d "Sandbox: maps horizontal unchanged, Settings 10 items vertical reversed" | PS L64, L63 | v89c later car-confirmed; v89d not. |
| v89e: "sandbox: no overlap either side" | PS L61 | no car result. |
| v90: "To do: sandbox server.py lacks /gstyle" | PS L50 | Sandbox lags the package (gauge looks not emulated). |
| Sandbox cluster v62: "cluster screen fitted to the dials with the car's picture fit"; v61 real cockpit picture via SandboxCockpit | PS L180-181 | Fit is from RS7 photos; S7/S6 cockpit unverified (PS L71 "S7 may need a refit"). |
| MMI 3G+ sandbox: "Menu w/ Dyno Spectrum MOD, green menu, DS1 bar gauges (MMI screen), drive select with a car IMAGE + RS Mode, Cluster DIS text view" | PS L175 | Nothing on a 3G+ unit; jar is a stub (PS L128). DESIGN only (MEM:release-roadmap). |
| Sandbox "View > Car > Air suspension (Raise / Lower vehicle as Customize Car's first line)" | PS L186 | Car route removed v83 (PS L85). |
| v64/v65: "Sandbox (MIB2 + 3G+): star-only slots, MENU plain, Heated toggle hides the star-press slot" | PS L173 | Not car-tested; S7 heated star broken. |
| Touch pad: "Sandbox: done and tested (hmi.js touch pad ...)" | MEM:mmi-touchpad; PS L273 | Car swipes/fields never confirmed. |
| Startup screen editor "[x]" | PS L288; MEM:mib-startup-screen "Not on the car yet" | SANDBOX_ONLY. |
| Heated star: "Part F: sandbox wheel_keys.js / wheel_panel.js / tools/wheel_replay.mjs (4 car logs replay exactly)" | PS L74 | Replay of logs, not a car result of the fix. |
| v92: "Verification without the car. sd_selftest.py extended with three revert-from-prior-state cases" | PS L40 | sd_selftest PASS treated as verification; car showed earlier fixes "did not take" (PS L35). |
| v94/v95/v99: "SELF-TEST PASS (3/3 reverts), NOT car-tested" | PS L21, L27 | PC-only. |
| Many entries "Tests N/N, self-test. **Not car-tested.**" v27-v101 | PS L182-222 etc. | Package-level PC tests only. |

## Sandbox looks the car does not match (photo/log evidence)
- Field popup: sandbox draws a neat 250x40 box. On the car (RS7, photo, 2026-11-30) "1. Comfort" is struck through and garbled. Earlier versions drew a full-width red box (PS L105). Status `mod.touchpad_popup` = BROKEN_ON_CAR.
- DS1 warnings: the car showed a big red "! Intake air 152 F" bar (photo). The v97 #albar dialog has not been car-tested.
- Cockpit: the sandbox renders clean digits. On the car the boost digits overlapped (photo, photo). The sandbox renders with the v97 jar and defaults gauges ON (`server.py:211`). Java defaults them OFF (Ds1Cockpit readConf `COCKPIT_GAUGES` "0").
- Status bar: the sandbox shows stock SIM/Bluetooth cells (`hmi.js:56-65`). The car shows DS1 Wi-Fi + REC (photo), and REC was a black box on v93.
- a customer's S6: the sandbox shows a working DS1 page with live values. On the car the page never loaded and the DS1 never joined (`logs S6 v80\logs\clustermap-settings.log:143,183`).
- MENU tile on the S7: the sandbox can force a tile visible (`menu_layouts.js:36,85-89`). On the S7 the label overlapped Navigation and pressing it did nothing (PS L67, L76).
