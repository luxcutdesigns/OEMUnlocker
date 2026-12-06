# KNOWN ISSUES: the recurring ("circling") problems, with car evidence (2026-12-05)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Paths are relative to <project folder>/. `PS Lnn` = a line in `PROJECT_STATUS.md`. The ids match `hardware_status.json`.

**Rule applied:** an issue stays `BROKEN_ON_CAR` until a car shows the fix working. A fix that was built but never car-tested does not change that.

**Cars:** RS7 = owner car. S6 = a customer's S6 2018; the 11-30 "S6 VINLESS" logs are his car (same update_result.txt). S7 = customer S7 2017 with a heated wheel.

## A. Open issues: still broken on the car

| id | Issue | What the real car does (evidence) | Attempts so far | Why it keeps circling / what to do |
|---|---|---|---|---|
| `issue.reboot_no_sd` | MMI reboots with no SD card in (S6, v100) | User report 2026-12-05 (PS L328). Cause not proven: "car logs were only 20-140 KB per run" (PS L332). | v101 gates our Java logs behind DEBUG_LOGS.txt, removes EscWatch, and makes the CSV start check for a card. **Not car-tested.** | v101 still writes to /tmp from code it did NOT gate: the hook log (`/tmp/gal_dualscreen.log` fallback "on every boot", gal_dualscreen.conf:247-268), `/tmp/stream-player.log`, and the upstream DriveSelect/Speed/KomoWatch class logs. The libgal_hook LD_PRELOAD in GAL is also a suspect. Next car test: note when it reboots and whether cockpit gauges are on. |
| `issue.set_e_installer` | Installer silently stops (set -e landmines); per-car VIN-gate install failures | RS7: single-line VIN-gate case fixed and confirmed, "OEMUNLOCKER_INSTALL_OK" (PS L146, 11-29). S6 and S7 VIN-locked cards "did not install" (PS L188, 12-01). `update_run.sh` always exits 0, so failures look like success. | v91 harden (`mount -uw ... && {`), v98 multi-line landmine, v99 disable_hook. None car-confirmed. | The VIN lock is dropped by contract rule 4. The new installer must not use `set -e`, and it must report failure. |
| `issue.error_130` | Error 130 on S7 install | S7: "error 130 then installs" (PS L188). Error 130 is probably a final-script timeout, "UNCONFIRMED" (PS L74). | v87 FinalScriptMaxTime 600. Untested. | The current installer is large (2425-line enable_hook.sh) and slow. A small plan.txt installer should finish well within the limit. |
| `issue.menu_labels_shifted_no_connect` | ALL MENU labels shifted (label positions only, not the DS1 app), only on cars without Audi connect | User 2026-12-06: "the names above the apps are all shifted and not in place correctly"; second report 2026-12-06 with photo `photo` (S7 without Audi connect): "you have the ds1 app as broken not on the car, when its not just the app icon names above are (and not just the ds1 app but they are all shifted ...) (and only when the car doesnt have audi connect ...)". The tile shows and the DS1 app works. | v87d-v91 run-time layout alias (Ds1Menu.aliasLayouts): labels still shifted. fix_built 2026-12-06: the card PUTs each with-online twin .wlc over its NoOnline .wlc (`mod.menu_tile_twin_layout`, BUILT_UNTESTED: "i am yet to try your latest update fix for it"). The app adds it automatically when the car profile says "Audi connect: no". | The 3D engine draws the icons on the 8-slot places, the Java labels follow the NoOnline .wlc the stock condition picks. Stays BROKEN_ON_CAR until a car with the file fix confirms. Never shown as the DS1 app being broken.
| `issue.backups_card_only` | content.kzb / lang_data / MENU and status pictures / browser cfg backups only on the card | S6 update_result.txt L25-64: every big backup is "saved to backups/... on the SD card". a customer's revert needed his card backups shipped in a package (PS L53). Script and jar backups stay on the unit (`lsd.sh.before_OEMUnlocker`). | Offered, never built (PS L155). | Contract section 4: back up on the unit and copy to the card. |
| `issue.ds1_wifi_drop` | DS1 Wi-Fi link drops 16-55 s after joining | RS7 v22: dropped 16 s after joining (`work\ds1\car_logs_v22_2026-11-26`). RS7 v89c: "DROPPED after 35007 ms", back 11 s later (`RS7_card_2026-12-02\run_logs_v89c_3\realslow7-ds1.log:80,100`). S7: "DROPPED after 18860 ms" (`_s7dump\d2` L75). | v23 rejoin, v76 timing, v84 LINK_HOLD_S, v86 gentler. | Rejoin works, but the CSV log restarts. Root cause unknown. The emulator should show the drop and rejoin. |
| `mod.ds1_wifi_inapp_join` | Joining the DS1 from our Wi-Fi page restarts the DS1 | RS7 v88, 12-02: the DS1 "freaks out and restarts" (memory ds1-wifi-built-in). | v67 keyboard, v86 pending password. The v67 note says "Verified end-to-end in the sandbox browser" (PS L150). | Only working path: SSID + password on the card. That conflicts with contract rule 4 (no passwords in packages), see `hyg.wifi_password_in_package`. The user must decide: the app writes the password onto the user's own card at export time, never into a shared package. |
| `mod.esc_sport` | ESC Sport cannot be set from the MMI | `setBrakeEscMode(1 = sport) sent -> null`, then "2 s later: ESC mode 0" on the RS7 (`RS7_card_2026-12-02\logs\realslow7-touchpad.log:724-731`) and on the S6 (`logs S6\logs\realslow7-touchpad.log:83-90`). | v31, v37 EscWatch, v101 EscWatch removed. | **NOT_POSSIBLE.** But `RS_FOCUS_ESC=sport` is still in v101 touchpad.conf. Remove it from the UI. |
| `issue.native_app_switch_left` | Native-app switch left on the unit after removal | v93: "Owner's manual opened the DS1 app" (PS L28). | v94 removal by absolute path. Untested. | The new uninstall must DEL by absolute unit path (memory mib-removal-absolute-path). |
| `issue.old_jars_left_on_unit` | Upstream ClusterMapGate.jar / ClusterMapSettings.jar / libgal_hook still loaded on cars | RS7 12-02: `java_patches.txt:8-15` lists both upstream jars plus ours, with LD_PRELOAD libgal_hook.so. S6 11-30: ClusterMapGate.jar in lsd/jars. | none | The rebuild's first install on an already-modded car must remove them. This needs an installer op (installer team). |
| `issue.vehicle_settings_cache` + `mod.ds1_native_page_in_menus` | Our pages leak into stock menus; NPEs trigger the HMI error handler | photo (11-30): "Tuning" gauges drawn over "Vehicle settings". RS7 error dumps: NPE at `Ds1Page$OpenLine.disconnecting` / `Ds1Page$Line.keyPressed` in screen 60171 (`RS7_card_2026-12-02\run_logs\1\error_reports\error_1000001-009.zip`). PS L119: "Vehicle settings goes to our customize car menu". | v72 setCacheBehaviour(2), v92 native app removed. Untested. | The new Java must not reuse the stock screen id 60171 for our pages. |
| `issue.s6_page_heavy` | DS1 page too heavy for the S6 browser | S6: "Java memory free 232 KB" (`logs S6\logs\realslow7-ds1.log:27`). "the browser did not ask for the page within 4000 ms; giving up" x5 (`logs S6 v80\...clustermap-settings.log:183...542`). PS L52: "MMI browser near out of heap ... slim the page (not done)". | v78-v81 watchdogs, reloads. | Still open. The sandbox always shows the page loading. |
| `issue.rec_black_box` | REC icon is a black box in the status bar | v92/v93 photos: "MENU-screen REC still boxed" (PS L32). | v94 regenerated 9114, v95 moved to hfpIconCell. Untested. | The sandbox does not draw our status cells at all. |
| `mod.launch_button` | DS1 button shows on other screens; MENU key does not leave the DS1 app | v93 car test (PS L29-30). | v94. Untested. | No longer the default: the app and the Java default to launch_mode=app (2026-12-06); the button stays selectable. |
| `mod.customize_car_setup` | Customize Car line in Setup MMI (customer) | v98 "showed nothing" (PS L6). PS L3 header says "WORKING" while L5 says "NOT car-tested". | v99, v100 (kzb_tint kept), v101. Untested. | The sandbox omits exactly this line (`hmi.js:207-208`, outdated comment). |
| `mod.air_ride_customize` | Air-ride S6: list presses raised/lowered the car | "the menu cursor starts/clamps on line 0 = the LiftLine (event 131)" (PS L91). | v81-v83, route removed. | v101 says AIR_RIDE=0, but a customer's 11-30 card says AIR_RIDE=1. Confirm his car's air ride before the profile is set. |
| `issue.cockpit_digits_overlap` | Cockpit boost digits overlap | photo (11-27), photo (11-28). | refits v43-v50 | No later photo of the boost digit. |
| `mod.ds1_cursor` | Touch-pad cursor clicks miss on the DS1 page | v35: "cursor clicks failed (zoom)" (PS L212). S6: "executeJavaScript not available". | v36 hit test, untested. | The knob path (v89c) works, so prefer it. |
| `mod.car_body` on S6 | RealSlow.7 body not applied on S6 | "body not v6, v5, v4, stock or v3 ... body left unchanged" (S6 update_result L66); SF10 / drive-select values "left unchanged" (L71, L75). | v101 sets CAR_MODEL=0. | The sandbox still shows the RS7 body by default (`RealSlow.7 Sandbox.pyw:14`). |

## A2. Closed by the user's report (2026-12-06)

| id | What |
|---|---|
| `issue.menu_tile_needs_connect` | Tile shows and the DS1 app works on cars without Audi connect (user 2026-12-06); only the labels are off (see `issue.menu_labels_shifted_no_connect`). With Audi connect the tile works 100% (`mod.menu_tile` VERIFIED_ON_CAR). |
| `mod.menu_tile_logo` | Moved from NOT_POSSIBLE to BUILT_UNTESTED: the user wants the DS logo in place of the globe and accepts that 8702-8704 are shared with Audi connect (the globe is replaced wherever Audi connect shows it). Shipped only with launch_mode=app. |
| `mod.touchpad_popup` / `issue.popups_refused` | VERIFIED_ON_CAR (user 2026-12-06: "1-6 works, and the pop up is all good for it"). The borrowed Car popup 60087 in the v77 box works; new popup ids stay refused, so none are used. The OEMUnlocker runtime had switched the popup off (`Ds1Popup.SLOT_VERIFIED = false`); it is on again (unit/out/OEMUnlocker.jar rebuilt 2026-12-06) and the emulator draws it normally. |
| `mod.ds1_app` / `mod.menu_tile` | VERIFIED_ON_CAR, also on cars without Audi connect (user 2026-12-06 + photo). Only the MENU label positions on those cars are open (`issue.menu_labels_shifted_no_connect`). |
| `mod.star_button` | VERIFIED_ON_CAR (user 2026-12-06: "steering wheel * button works"). Split from `mod.button_customization`. The heated-wheel button (`mod.heated_wheel_button`) and "Teach the steering wheel button" (`mod.button_teach`) are BUILT_UNTESTED: "heated steering wheel is still untested with out learn button option". |

## B. Closed: not possible

| id | Why |
|---|---|
| `mod.esc_sport` | The unit sends the request, but ESC stays in mode 0 (RS7 and S6 logs). |
| `mod.hud` | The C7 HUD (J898) takes no free text. Only the nav distance-to-turn number might be settable, which is unproven (memory hud-data-path). |
| `mod.universal_firmware` | The amp cannot be removed from a signed Audi pack. Not needed (memory universal-not-needed). |
| `mod.vin_gate` | Not allowed (contract rule 4). The VIN-gate code is still shipped dormant (enable_hook.sh:18-78). |
| DS1 vendor page in the MMI browser | The old OWB WebKit cannot run the DS1's ES6/Vue page; it stuck at "Connecting" (PS L231). Our own ds1ui.html replaced it. |
| TPMS / cluster warning off | The MMI cannot change the TPMS control unit (DRIVE_SELECT_SANDBOX.md L416). |
| White rims | DRIVE_SELECT_SANDBOX.md L95. |
| 360-degree car spin | No runtime rotation API (PS L14). |

## C. Unconfirmed or untested (no car result either way)
- `issue.star_heated_wheel` / `mod.heated_wheel_button` / `mod.button_teach`: the first S7 flash (v87) did nothing on a star hold and its log was "INCONCLUSIVE: there are no src 4/8 events and no codes 50/51" (PS L77). The current build is untested on a heated wheel, with or without the teach option (user 2026-12-06). The old sandbox's `fixHeated` toggle and `Touch.heatedStar` model are gone; the app emulator shows the hold as untested.
- `issue.autorun_unconfirmed`: with LF line endings the unit does "nothing at all" (PS L158). With CRLF it installs only through the menu. Auto-start on insert was never seen. PS L159 and L160 contradict each other on `checkUpdate`. Every recent card ships it OFF.
- `mod.uninstall_restore`: no uninstall log exists from any car. Earlier fixes "did not take" because state was left on the unit (PS L35).
- `mod.debug_logs_gate` (v101), `mod.touchpad_swipes`, `mod.ds1_fault_codes` (only "read something", v40), DS1 extras (presets, styles, flash, splash), `mod.camera_car`, v19 wheel, Customize Car three-level menu + BACK.

## D. Package and process issues (found in this audit)
- `hyg.clustermap_parts`: v101 ships libgal_hook.so (the installer is fatal without it), the upstream mib-cluster-map stream-player ("unmodified", GPL-3, `work\own_player\SOURCE.txt`), enable/disable_hook.sh, lsd_jar.sh, scripts/*.sh, gal_dualscreen confs, profiles.conf, and upstream jar classes with no source in our tree. **The only cockpit path ever seen working on a car uses these parts, so the rebuild's cockpit has no car status yet.**
- `hyg.ram_logs`: /tmp writers still run by default (see `issue.reboot_no_sd`).
- `hyg.wifi_password_in_package`: the customer DS1 password is in `ds1_wifi.txt` and `ds1_wifi.conf` of v101 and its zip. The builder requires one for every DS1 card (build_pack.py:702-703).
- `hyg.vin_traces`: the builder writes `vin_build_log.csv` / `vin_records.json` on every build. The owner VIN is hard-coded (build_pack.py:41) and sent to the browser (server.py:1118).
- `hyg.package_texts_wrong`: WHATS_INCLUDED says Customize Car is not included, but it is on. VERSION.txt and metainfo2 say v97. The README advertises the RS7 body, SF10 wheels, camera car and RS Mode, none of which v101 has. MENU_ICON and DS1_ONLY are written but nothing reads them.
- `sd_selftest` cannot validate DS1-only cards, and its FAILs were accepted as "known" (PS L14, L53-54). PC self-tests were repeatedly treated as verification (PS L21, L27, L40).
- PROJECT_STATUS contradicts itself in places: L3 vs L5 (v99 "WORKING" vs "NOT car-tested"), L159 vs L160 (checkUpdate), L72 vs L175 (3G+ cluster pictures), and L303 (MENU icon ticked although the car showed the globe).
