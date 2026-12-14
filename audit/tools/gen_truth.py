# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
# Generates audit/truth_table.json, audit/TRUTH_TABLE.md, audit/hardware_status.json from one data list.
import json, os, sys
OUT = sys.argv[1]
MARK = "7.wolslaeR"
MS = r"<project folder>/"
# evidence shorthands (paths relative to Mib Mods\)
PS = "PROJECT_STATUS.md"
L75 = r"logs v75\realslow7-ds1.log"
T75 = r"logs v75\realslow7-touchpad.log"
S6U = r"logs S6\update_result.txt"
S6T = r"logs S6\logs\realslow7-touchpad.log"
S6V80 = r"logs S6 v80\logs\clustermap-settings.log"
RS7C = r"RS7_card_2026-12-02"
S7D = r"S7 tester log (private)"
USER = "user report 2026-12-06 (coordinator relay)"
USER2 = "user report 2026-12-06 (second, with photo)"
PHOTO = "photo (S7 without Audi connect: DS1 tile shows, every MENU label shifted, 2026-12-06)"

def I(id, title, kind, status, sb_src, sb_type, pkg, cars, evidence, car_does="", notes="", stale=""):
    return dict(id=id, title=title, kind=kind, status=status, sandbox_source=sb_src, sandbox_source_type=sb_type,
                package_v101=pkg, cars=cars, evidence=evidence, what_the_car_does=car_does, notes=notes,
                changed_since_evidence=stale)

V, U, B, N, S = "VERIFIED_ON_CAR", "BUILT_UNTESTED", "BROKEN_ON_CAR", "NOT_POSSIBLE", "SANDBOX_ONLY"
ITEMS = [
# ---------------- DS1 app ----------------
I("mod.ds1_app", "DS1 (Dyno Spectrum) gauge page in the MMI browser (ds1ui.html via Ds1Web)", "mod", V,
  "hmi.js:829-866 iframe /ds1/, server.py:987-999 serves JSRC ds1ui.html; data from server.py:52-845 Ds1Sim (invented ECU/values)",
  "package-equivalent page + FAKE data", "yes: OEMUnlocker\\ds1ui.html + jar copy; DS1_APP=1",
  {"rs7": V + " (v89c, 2026-12-02)", "s6": "older v80 card (11-30, no Wi-Fi creds on the card): page load 'giving up' x5, Java heap 232 KB; the app itself works on the other cars; current card untested here",
   "s7": V + " (v87e user report 12-02; user 2026-12-06: the app works, only the MENU label positions are off without Audi connect)"},
  [USER2 + ": 'you have the ds1 app as broken not on the car, when its not just the app icon names above are'",
   PS + " L63 v89c 'knob WORKS on gauges + maps, everything working well' (2026-12-02, RS7)",
   PS + " L67 'S7 on v87e: DS1 app WORKS' (2026-12-02)",
   "photo (RS7, 11-27..11-30) live gauges + REC",
   S6V80 + ":183,344,456,494,542 'browser did not ask for the page within 4000 ms; giving up' (customer S6, 11-30)",
   r"logs S6\logs\realslow7-ds1.log:27 'Java memory free 232 KB'"],
  "The DS1 app works on the car (RS7, S7; user 2026-12-06). On cars without Audi connect only the MENU label positions are off (issue.menu_labels_shifted_no_connect), not the app. customer S6 v80 (no Wi-Fi creds on the card) never loaded the page (issue.s6_page_heavy).",
  "All sandbox values are simulated; the sandbox never shows the S6 heap/slow-load failure.",
  "yes: v89d list order, v90 looks, v92 splash/REC, v97 #albar dialog, v101 card check came after the last car test"),
I("mod.ds1_wifi_builtin", "DS1 Wi-Fi join from SSID+password baked on the card (ds1_wifi.conf/ds1_wifi.txt)", "mod", V,
  "hmi.js:770-828 simulated DSIWLAN, invented networks :775-781, invented creds DS1_CONF :835", "fake",
  "yes: ds1_wifi.conf + card-root ds1_wifi.txt (contains the customer DS1 password)",
  {"rs7": V + " (v89b/c 12-02, joins in 3-13 s)", "s6": B + " (11-30 card had SSID= empty; never joined); v96+ baked SSID untested",
   "s7": V + " (12-01 joined DS1xxxxxxxx)"},
  [RS7C + r"\run_logs_v89b_2\realslow7-ds1.log:91-93 'connected 13267 ms after the request'",
   S7D + ":36 'connected network DS1xxxxxxxx'",
   S6V80 + ":143 'is locked and ds1_wifi.conf has no password for it'"],
  "Joins when the card carries SSID+password; link then drops (see issue.ds1_wifi_drop).",
  "Sandbox: any 8+ char password 'succeeds' (hmi.js:786); never reads the package's ds1_wifi.conf."),
I("mod.ds1_wifi_inapp_join", "Join the DS1 from our in-app Wi-Fi page / password keyboard", "mod", B,
  "hmi.js:770-828; server.py /wifi simulation", "fake", "yes (Setup MMI > Wi-Fi page in jar)",
  {"rs7": B + " (v88, 12-02: DS1 'freaks out and restarts')", "s6": "no evidence", "s7": "no evidence"},
  ["memory ds1-wifi-built-in.md (user, 2026-12-02)", PS + " L150 v67 'Verified end-to-end in the sandbox browser' (sandbox only)"],
  "Joining from the MMI page makes the DS1 restart.", "Classic sandbox-verified / car-broken case."),
I("mod.ds1_logging_sd", "DS1 CSV logging to the card (DS1_logs)", "mod", V,
  "server.py Ds1Sim fake logs", "fake", "yes: LOG_ALWAYS=1, LOG_DIR=/fs/sdb0/DS1_logs (ds1_wifi.conf:25-27)",
  {"rs7": V + " (13 CSVs, 38,485 rows, 12-02)", "s6": "no evidence (DS1_logs empty; never connected)", "s7": V + " (19,804 rows, 12-01)"},
  [RS7C + r"\card_DS1_logs_before_full_universal\ (13 CSVs 2026-12-02)", L75 + ":82,124", "_s7dump\\d2\\2026-12-01_18.45.07_log.csv"],
  "Writes real CSVs dated by the DS1/MMI clock.", "", "yes: v101 'no SD card = nothing done' check untested"),
I("mod.ds1_fault_codes", "DS1 fault codes read / clear", "mod", U, "server.py:246 fake codes", "fake", "yes (in jar/page)",
  {"rs7": "read: weak (v40 'read something', PS L206); clear: no evidence", "s6": "no evidence", "s7": "no evidence"},
  [PS + " L206 'v40 car test: fault codes read something'", L75 + ":72 only lists operations"], "",
  "Treat as BUILT_UNTESTED: one vague v40 statement, no logged read."),
I("mod.ds1_fullscreen", "DS1 page full screen (browser cfg 800x480)", "mod", V, "iframe size in hmi.js", "fake",
  "yes: browser cfg patch (26 cfgs backed up on card)", {"rs7": V + " (v37, 11-28)", "s6": "install step ran (update_result L65)", "s7": "no evidence"},
  [PS + " L210 'v37 car test: DS1 page FULL SCREEN works'", S6U + ":65"]),
I("mod.ds1_corner_keys", "Corner soft keys -> 4 DS1 screens / knob control", "mod", V, "ds1ui.html in sandbox", "package-equivalent",
  "yes", {"rs7": V + " (corner keys v35; knob v89c 12-02)", "s6": "corner keys logged (realslow7-ds1.log:54-64)", "s7": "no evidence"},
  [PS + " L212", PS + " L63", r"logs S6\logs\realslow7-ds1.log:54-64"], "", "", "v89d vertical-list reversal untested"),
I("mod.ds1_cursor", "Touch-pad mouse cursor on the DS1 page", "mod", B, "ds1ui.html", "package-equivalent", "yes",
  {"rs7": B + " (v35: clicks failed; v29/30 inverted/laggy)", "s6": "log: executeJavaScript not available", "s7": "no evidence"},
  [PS + " L212 'cursor clicks failed (zoom)'", r"logs S6\logs\realslow7-ds1.log:44"], "Cursor shows; clicks miss.", "v36 fix never car-tested; knob path works instead."),
I("mod.ds1_extras", "DS1 page extras: presets, gauge styles/sizes, maps switch, dyno/compare/flash/history/timers, splash, status line", "mod", U,
  "ds1ui.html + server.py fakes (/gstyle missing, PS L50)", "package-equivalent page + FAKE data", "yes (page)",
  {"rs7": "only the general v89c 'everything working well'", "s6": "no", "s7": "no"},
  [PS + " L121, L126, L137, L192, L194 'verified in Chrome/sandbox' only"], "",
  "Flash-from-card is high risk and never car-tested. Sandbox lacks /gstyle so v90 looks are not even emulated."),
I("mod.ds1_alerts_dialog", "DS1 warnings as MMI pop-up dialog (#albar, v97)", "mod", U, "ds1ui.html", "package-equivalent", "yes",
  {"rs7": "older red-bar style seen BROKEN (photo, 11-30)", "s6": "no", "s7": "no"},
  ["photo big red '! Intake air 152 F' bar (v75, 11-30)", "memory ds1-warnings-mmi-dialog.md (rule, no car result)"]),
I("mod.ds1_native_page_in_menus", "DS1 'Tuning' / Ds1Page drawn as native page inside MMI menus (v74-v77, Setup test page)", "mod", B,
  "not in current sandbox", "none", "removed v92 (switch may remain on unit, see issue.native_app_switch_left)",
  {"rs7": B + " (11-30: drawn over Vehicle settings; NPEs in Ds1Page trigger HMI error handler)", "s6": "n/a", "s7": "n/a"},
  ["photo (11-30 18:39) Tuning gauges over 'Vehicle settings'", "photo 'Dyno Spectrum app (test)' empty",
   RS7C + r"\run_logs\1\error_reports\error_1000001-009.zip Logs.txt: NPE at Ds1Page$OpenLine.disconnecting / Ds1Page$Line.keyPressed in screen 60171"],
  "Overlays stock menus; key presses throw NPEs into the HMI error handler."),
I("mod.ds1_statusbar_icons", "DS1 Wi-Fi + REC icons in the native status bar (8840/8841/9114)", "mod", V,
  "hmi.js:56-65 draws stock SIM/Bluetooth/'Google'", "fake (shows stock instead)", "yes: lib/status_icon + Ds1StatusBar",
  {"rs7": V + " Wi-Fi icon (photos 11-30); REC black box " + B + " (v93), v95 fix untested", "s6": "install ran", "s7": "logged"},
  ["photo", PS + " L32 'MENU-screen REC still boxed' (v93)"], "", "Sandbox never shows these cells at all."),
# ---------------- MENU / launch ----------------
I("mod.menu_tile", "MENU tile 'Dyno Spectrum' replacing Audi connect (launch_mode=app)", "mod", V,
  "hmi.js:680-728 + menu_layouts.js:40-101 (coding->layout rule marked UNCONFIRMED, sandbox-only 'forced visible' tile)",
  "firmware layouts + FAKE rule", "yes: Ds1Menu + launch_mode=app seeded (enable_hook.sh:2398-2407); MENU_ICON=1 written but read by nothing",
  {"rs7": V + " (photo 11-30 tile + DS icon; log 12-02 'MENU entry set via relabel path'; user 2026-12-06 'works 100%' on cars with Audi connect)",
   "s6": "log 'MENU entry set' (11-30); launch_mode=app on v96+ untested; needs Audi connect coding",
   "s7": V + " (no Audi connect: tile shows and the app opens, user 2026-12-06 + photo); the MENU label positions = issue.menu_labels_shifted_no_connect"},
  [USER2 + ": 'you have the ds1 app as broken not on the car, when its not just the app icon names above are'", PHOTO, USER + ": 'ds1 app works 100% on the cars that have audi connect already showing, for the cars that dont have it we can get the app showing and working but the names above the apps are all shifted and not in place correctly'",
   "photo", RS7C + r"\logs\clustermap-settings.log:80,83", S6V80 + ":27", PS + " L67, L76, L188"],
  "Cars with Audi connect: tile + DS1 app work 100% (user 2026-12-06). Cars without Audi connect: tile shows and the app works, but the MENU labels are shifted (issue.menu_labels_shifted_no_connect).",
  "The OEMUnlocker app's default launch mode is now 'app' (tile); the button stays selectable (mod.launch_button is BROKEN_ON_CAR).",
  "yes: v92 tile decoupled from 8702-4 (label-only), v94 scope fixes"),
I("mod.menu_tile_twin_layout", "MENU labels on cars without Audi connect: card PUTs each with-online twin .wlc over its NoOnline .wlc", "mod", U,
  "app emulator: menu_layouts.js reads the virtual unit's .wlc files (twin positions after the plan's PUTs)", "virtual unit",
  "OEMUnlocker plan: file kind {stock: twin, target: NoOnline} for 5 pairs (9/9 and 13/13 numberOfItems); uninstall restores stock; Ds1Menu.aliasLayouts skips pairs whose files are identical",
  {"s7": U + " (built 2026-12-06; user 2026-12-06 'i am yet to try your latest update fix for it')"},
  [USER2 + ": 'i am yet to try your latest update fix for it'", "installer/builder/payloads/file.py (stock input, wlc numberOfItems check)", "app/lib/planner.py menu_tile_changes", "unit Ds1Menu.fileFixed/aliasLayouts"],
  "Not tried on a car yet (user 2026-12-06).", "Replaces the run-time alias hack (v87d-v91), which left the labels shifted on the car. Shipped automatically when the profile says 'Audi connect: no' and the DS1 app uses the MENU tile; skipped when the car has Audi connect."),
I("mod.menu_tile_logo", "DS logo picture on the MENU tile (HMI pictures 8702-8704)", "mod", V,
  "app emulator: the virtual unit's 8702/8704 after the plan's picture PUTs", "virtual unit",
  "OEMUnlocker plan (launch_mode=app only): picture kind 8702/8703/8704 from shared/art/ds1_tile_870x.png (our DS mark, 75x62, stock colour type)",
  {"rs7": V + " (user 2026-12-12: 'the ds1 logo is tested and works')", "s6": "install ran ('restored 91 of 91' ambiguous)", "s7": "n/a"},
  ["user report 2026-12-12: 'the ds1 logo is tested and works'", USER + ": 'ds1 logo should be in place of the globe'", "memory menu-tile-icon-slot.md", PS + " L303 ticked [x] although v26e car still showed the globe"],
  "Known side effect: 8702-8704 are shared with Audi connect, so the globe is replaced by the DS logo wherever Audi connect shows it (an earlier car run showed this).",
  "The user wants the DS logo in place of the globe (2026-12-06), side effect accepted. Built 2026-12-06; tested and working on the car (user 2026-12-12)."),
I("mod.launch_button", "Bottom-left 'DS1' launch button (launch_mode=button, Java default)", "mod", B, "not modelled (0 hits)", "none",
  "Java default; v101 uses app mode instead", {"rs7": B + " (v93: button flashed onto other screens at boot; MENU key didn't leave DS1 app)", "s6": "n/a", "s7": "n/a"},
  [PS + " L29-30"], "", "v94 fix untested. No longer the default: the app defaults to launch_mode=app (2026-12-06); still selectable."),
I("mod.ds1_setup_line", "Setup MMI 'Dyno Spectrum' line", "mod", U, "hmi.js:212 (tied to a sandbox MENU-coding checkbox)", "fake",
  "yes: Ds1Setup.addLine whenever DS1_APP=1", {"rs7": "no specific evidence", "s6": "no", "s7": B + " (v87e: opened nothing)"},
  [PS + " L48"]),
I("mod.ds1_setup_wifi_page", "Setup MMI > Wi-Fi page (DS1 join)", "mod", U, "hmi.js:213 unconditional", "fake", "yes (only with DS1_APP)",
  {"rs7": "page exists (v40), v27 froze; behaviour of v29+ untested", "s6": "log 'page built' (S6 v80 L39/189/198)", "s7": "no"},
  [S6V80 + ":39,189,198", PS + " L206"]),
# ---------------- Cockpit ----------------
I("mod.cockpit_gauges", "DS1 gauges on the virtual cockpit, old-system cards (H.264 into stream-player + libgal_hook)", "mod", V,
  "cockpit.js:506-536 -> server.py:1008-1022 /cockpit-frame.png renders with the v97 jar (latest_package bug); cluster around it hand-drawn",
  "real renderer but WRONG package (v97) + fake cluster", "yes: stream-player (upstream mib-cluster-map build) + libgal_hook.so + Ds1Cockpit; DS1_COCKPIT=1",
  {"rs7": V + " (v42 11-28, own player v89 12-02: 'player_running=yes')", "s6": V + " (user 2026-12-06: cockpit gauges work on the car (old-system card))", "s7": V + " (user 2026-12-06: cockpit gauges work on the car (old-system card))"},
  [PS + " L204 photo", PS + " L65 'OWN COCKPIT PLAYER WORKS on the RS7'", RS7C + r"\run_logs_v89b_2\context_check.txt", "user report 2026-12-06: the cockpit gauges work on the S6 and the S7 too (old-system cards)"],
  "Gauges show in the cluster (RS7, S6, S7, old-system cards); boost digits overlapped (photo); player ended on 'no DS1 data'/'Bad socket'. OEMUnlocker's export uses its own output instead (untested).",
  "Works on the car (RS7, S6, S7) with the old-system cards. That path uses mib-cluster-map parts the contract forbids, so OEMUnlocker does not ship it: its export uses its own output path, mod.cockpit_own_path (built, not yet confirmed on a car). Art fitted to RS7 dials only. Sandbox defaults gauges ON; Java defaults OFF.",
  "yes: v66 cockpit.txt, v70/v90 styles"),
I("mod.cockpit_own_path", "DS1 gauges on the virtual cockpit, OEMUnlocker's own output (DSI image displayable on the NAV/map tab)", "mod", U,
  "app Export: kind cockpit -> conf/features.conf DS1_COCKPIT=1 + conf/cockpit.conf + cockpit_font.bin (font kind) + oemu_runtime.jar",
  "same plan as the card (virtual unit); the cockpit picture itself is not emulated", "no (new in the OEMUnlocker export)",
  {"rs7": "no evidence (not on a car yet)", "s6": "no evidence (not on a car yet)", "s7": "no evidence (not on a car yet)"},
  ["cockpit/DESIGN.md option A (Ds1Cockpit -> cockpit.output.DisplayableOutput)", "cockpit/STATUS.md: PC decode checks only"],
  "Built, not tested on a car yet. Needs the virtual cockpit with map in the cluster already coded; shows on the NAV/map tab.",
  "Built, not tested on a car yet. Needs the virtual cockpit with map in the cluster already coded; shows on the NAV/map tab. The old-system cards' cockpit gauges (mod.cockpit_gauges) work on RS7, S6 and S7.",
  ""),
I("issue.cockpit_digits_overlap", "Cockpit boost digits drawn over each other", "issue", B, "not shown (sandbox renders clean)", "n/a", "n/a",
  {"rs7": B + " (photo 11-27, photo 11-28)", "s6": "n/a", "s7": "n/a"}, ["photo", "photo"], "Ghost digits like '-19.0' over '-10.9'.",
  "No later photo shows that digit, so no proof it is fixed."),
I("issue.cockpit_mode_label", "Cockpit drive-mode label stuck (Comfort)", "issue", B, "cockpit.js", "fake", "jar",
  {"rs7": B + " (v44 photo); v45 fix untested (photo shows 'RS Mode' 11-28, version unknown)"}, [PS + " L202"]),
# ---------------- Touch pad / buttons ----------------
I("mod.touchpad_fields", "Touch pad fields 1-6 remap (drive select profiles etc.)", "mod", V,
  "hmi.js:1072-1100,1136-1143 localStorage; never reads touchpad.conf", "fake", "yes: touchpad.conf FIELD1..6; TOUCHPAD=1",
  {"rs7": V + " (v75 log: 'action: comfort' -> 'drive select profile 1', 11-30)", "s6": V + " (S6 v80 log L1089-1096)", "s7": "no evidence"},
  [USER + ": 'also touch pad 1-6 buttons are working fine now'", USER2 + ": '1-6 works, and the pop up is all good for it'", T75 + " ~L76-117", r"logs S6 v80\logs\realslow7-touchpad.log:1089-1096"],
  "Field press is caught and the profile request is sent (log); the user confirms the touch pad 1-6 buttons work fine (2026-12-06).",
  "Evidence = log dispatch only. Sandbox ignores ENABLED/LOG_ONLY/STEP/POPUP/NO_PRESET_POPUP/HIDE_POPUPS.", "touch code refactored v64/v65, v87b"),
I("mod.touchpad_swipes", "Touch pad swipes -> knob turns", "mod", U, "hmi.js:1123-1129 (22 px, every screen)", "fake",
  "yes: SWIPES=1 STEP=16 (Java: lists/browser only)", {"rs7": "no evidence", "s6": "no evidence", "s7": "no evidence"},
  ["memory mmi-touchpad.md 'untested'"], "", "Sandbox step and screen scope differ from Java (Touch.java:373,415)."),
I("mod.touchpad_popup", "Field pop-up (small box naming the mode)", "mod", V, "app emulator: Ds1Popup BOX {0,369,400,76} from touchpad.conf POPUP", "package-equivalent",
  "yes: Ds1Popup BOX {0,369,400,76} (borrowed Car popup 60087, shaped by the Car Activator)", {"rs7": V + " (user 2026-12-06 'the pop up is all good'; before v77: 11-30 photo '1. Comfort' struck-through)", "s6": "log only 'popup 5. RS Mode -> 1'", "s7": "no evidence"},
  [USER2 + ": '1-6 works, and the pop up is all good for it'", "photo (older, struck through)", PS + " L101, L105 'shape() NEVER ran v38-v75'"],
  "The small pop-up naming the mode shows correctly after a touch pad field press (user 2026-12-06).",
  "The OEMUnlocker runtime had switched it off (Ds1Popup.SLOT_VERIFIED false); switched on again 2026-12-06 with the v77 shape, as the car ran it."),
I("mod.touchpad_setup_page", "Setup MMI 'Touch pad & buttons' page (slots, star press/hold lists)", "mod", V,
  "hmi.js:214 line text 'Touch pad' (car: 'Touch pad & buttons')", "fake", "yes: TouchSetup",
  {"rs7": "page reachable", "s6": V + " (11-30 'page built (8 slots)', lists opened)", "s7": "no"},
  [r"logs S6\run_logs\1\clustermap-settings.log:160", S6T + ":258,286"]),
I("mod.star_hold_rsfocus", "Star key hold = RS Focus (drive select profile 7 + open DS1 page)", "mod", V,
  "hmi.js:1115-1118 picks mode by text 'RS Mode'; wheel_keys.js port", "fake", "yes: STAR_HOLD=rsfocus, STAR_HOLD_MS=1000, RS_FOCUS_PROFILE=7",
  {"rs7": V + " (v37 11-28; log 12-02 L719-727)", "s6": V + " (11-30 log L78-86)", "s7": U + " (heated-wheel car: still untested, user 2026-12-06; see mod.heated_wheel_button)"},
  [PS + " L211 'star hold -> RS Mode + DS1 OK, ESC unchanged'", RS7C + r"\logs\realslow7-touchpad.log:719-731", S6T + ":78-90"],
  "Profile 7 + DS1 page work on non-heated wheels; the ESC part does nothing (see mod.esc_sport).", "", "v87b STAR_CODES"),
I("mod.esc_sport", "Set ESC Sport from the MMI (part of RS Focus)", "mod", N, "sandbox shows no ESC step", "n/a",
  "RS_FOCUS_ESC=sport still in touchpad.conf (does nothing)", {"rs7": N, "s6": "same: 'ESC mode 0' after request", "s7": "n/a"},
  ["memory mmi-touchpad.md v37 log 11-28", RS7C + r"\logs\realslow7-touchpad.log:724-731", S6T + ":83-90"],
  "setBrakeEscMode(1) is sent, ESC stays mode 0.", "Remove RS_FOCUS_ESC from the UI; EscWatch removed in v101."),
I("issue.star_heated_wheel", "Star hold dead on heated-wheel car (S7, first v87 flash)", "issue", U, "wheel_keys.js:191-200 models removed Touch.heatedStar + sandbox-only 'proposed fix' toggle fixHeated", "fake",
  "v87b STAR_CODES {50,51}; heated cars force press=stock", {"s7": U + " (current build untested, user 2026-12-06; the first v87 flash log was INCONCLUSIVE, no codes 50/51)"},
  [USER2 + ": 'heated steering wheel is still untested with out learn button option'", PS + " L77, L188", PS + " L74 'wheel_replay 4 car logs replay exactly' (sandbox only)"],
  "First v87 flash: holding the button did nothing (log inconclusive). The current build is untested on a heated wheel (user 2026-12-06).", "Sandbox simulates logic the unit no longer runs and shows a fix the Java does not contain."),
I("mod.star_button", "Steering wheel star (*) button: press / hold actions (key code 50)", "mod", V, "app emulator: touchpad.conf BTN_STAR_PRESS / BTN_STAR_HOLD", "package-equivalent",
  "yes: BUTTONS=1, BTN_STAR_PRESS / BTN_STAR_HOLD, BTN_STAR_CODES 50 51", {"rs7": V + " (user 2026-12-06 'steering wheel * button works')", "s6": "lists opened (log)", "s7": "heated wheel: see mod.heated_wheel_button"},
  [USER2 + ": 'next steering wheel * button works'", PS + " L211"], "The star button runs the chosen press / hold actions (user 2026-12-06).", "MENU key is NOT customizable (v65). Replaces mod.button_customization (split 2026-12-06)."),
I("mod.heated_wheel_button", "Heated-steering-wheel button hold as the star key (cars with a heated wheel: press stays the heating)", "mod", U, "app emulator: HEATED_WHEEL=1 -> press stock, hold customizable", "package-equivalent",
  "yes: features HEATED_WHEEL=1; BTN_STAR_PRESS ignored, BTN_STAR_HOLD used", {"s7": U + " (user 2026-12-06 'heated steering wheel is still untested')"},
  [USER2 + ": 'heated steering wheel is still untested with out learn button option'"], "", "See issue.star_heated_wheel for the first v87 flash."),
I("mod.button_teach", "'Teach the steering wheel button' (learn the button's key code, Setup MMI)", "mod", U, "app emulator: Setup MMI line text only", "package-equivalent",
  "yes: Touch.learn -> BTN_STAR_CODES in state/touchpad.conf", {"s7": U + " (user 2026-12-06: not tried yet)"},
  [USER2 + ": 'heated steering wheel is still untested with out learn button option'"], "", "For a heated-wheel button that does not send code 50/51."),
# ---------------- Drive select / car look ----------------
I("mod.rs_mode_texts", "Individual -> 'RS Mode' / 'Set RS Mode' texts (lang_data)", "mod", V,
  "hmi/hmi_data.json driveSelect (always 'RS Mode')", "fake (always on)", "NO in v101 (RS_MODE=0, lang_rs lists dropped build_pack.py:754)",
  {"rs7": V + " (photo)", "s6": "installed 11-30 (ambiguous 'installed...restored'); OFF in v101", "s7": "no"},
  ["photo", S6U + ":76", "memory mmi-touchpad.md"], "", "Sandbox shows RS Mode even for v101, where the car says 'Individual'."),
I("mod.customize_car_driveselect", "Customize Car key + own glass pages on Audi drive select", "mod", V,
  "hmi.js:256-257 key always drawn; hmi.js:400-548 'sandbox design for a new mod page'", "fake",
  "NO in v101 (CARLOOK_IN_SETUP=1 keeps the key stock, CarFactory.java:91)",
  {"rs7": V + " (v17 11-20; photos to 11-30)", "s6": V + " pages built + Paint->Black (11-30) but air-ride lift line " + B, "s7": "not in package"},
  ["docs\\DRIVE_SELECT_SANDBOX.md L414-418", "photo", S6V80 + ":24,48,57,59"],
  "", "v19/v20 three-level menu + BACK never explicitly confirmed. Sandbox shows this screen for v101, which does not install it.",
  "yes: v19/v20 menu, v72 cache fix"),
I("mod.customize_car_setup", "Customize Car as renamed factory 'Car look' line in Setup MMI (customer v98-v101)", "mod", B,
  "NOT shown: hmi.js:207-208 omits it (comment now false); carLookPage() hmi.js:905-929 unreachable", "none",
  "yes: build_pack.py:474-492 drops carlook from CLUSTERMAP_WITHOUT; v5body jar on non-v6 body",
  {"s6": B + " (v98 'showed nothing'); v99/v100/v101 untested", "rs7": "n/a", "s7": "n/a"},
  [PS + " L6 'v98 showed nothing'", PS + " L3 header says 'WORKING' but L5 says 'NOT car-tested'"],
  "v98: line did not appear.", "The only Customize Car v101 installs is the one the sandbox does not show."),
I("mod.air_ride_customize", "Customize Car on air-ride cars (lift line route)", "mod", B, "hmi.js:512-516 Raise/Lower first line", "fake (obsolete design)",
  "removed v83; v101 AIR_RIDE=0 (a customer's 11-30 card had AIR_RIDE=1)", {"s6": B + " (v80/81: presses raised/lowered the car)"},
  [PS + " L87, L91"], "Menu cursor started on the lift line; presses moved the suspension.", "Check a customer's real air-ride coding: v101 says AIR_RIDE=0."),
I("mod.car_body", "RealSlow.7 car body (v6 mesh, grille, titanium trim) in content.kzb", "mod", V,
  "default data set data_v7wheel105 + app.js:229 'RealSlow.7' (RealSlow.7 Sandbox.pyw:14)", "kzb export of OLD RS7 packages",
  "NO in v101 (CAR_MODEL=0)", {"rs7": V + " (v6 11-19)", "s6": B + "/not applied ('body left unchanged', 11-30)", "s7": "no"},
  ["docs\\DRIVE_SELECT_SANDBOX.md L343-345", S6U + ":66"], "", "Sandbox opens with the RS7 body for every car; RS7-only by licence rule."),
I("mod.sf10_wheels_rim_colours", "Stance SF10 wheel + rim colours", "mod", V, "carlook_panel.js / carlook_ui.json, default SF10", "kzb export + fake",
  "NO in v101", {"rs7": V + " (v6-era wheel); v19 wheel BUILT_UNTESTED", "s6": "'unknown state; left unchanged'", "s7": "no"},
  ["docs\\DRIVE_SELECT_SANDBOX.md L345", S6U + ":71", PS + " L295 unticked"], "", "White rims NOT_POSSIBLE (DSS L95)."),
I("mod.realslow7_body", "RealSlow.7 body as an OEMUnlocker car option (carlook recipe kzb_set realslow7_body, RS 7 only)", "mod", V,
  "app car panel: 3D car exported from the virtual unit's content.kzb with the recipe installed", "kzb export of the real recipe",
  "opt-in car panel option only (never a default / preset); full content.kzb PUT, uninstall = stock",
  {"rs7": V + " (same body bytes as the owner car content.kzb SD_BACKUPS/card_2026-12-09 except the 2 Car look Model headers; the OEMUnlocker PUT delivery itself not car-tested)", "s6": "n/a (RS 7 only)", "s7": "n/a (RS 7 only)"},
  ["app/tools/build_kzb_sets.py (owner v109 lib/kzb_body_stock_to_v6 + kzb_uvfix vs the owner car file)", PS + " mod.car_body v6 11-19"],
  "", "RS 7 Sportback body mesh only; also restyles two A6 Avant-only parts (material #478, A6 Avant atlas), so not offered for other models."),
I("mod.stance_sf10", "Stance SF10 wheels as an OEMUnlocker car option (carlook recipe kzb_set stance_sf10, RS 7 only)", "mod", U,
  "app car panel: 3D car exported from the virtual unit's content.kzb with the recipe installed", "kzb export of the real recipe",
  "opt-in car panel option only (never a default / preset); full content.kzb PUT, uninstall = stock",
  {"rs7": U + " (wheel mesh = the v19 SF10 on the owner car; placed on the RS 7 scene's 4 wheel nodes, new: the owner car shows it via the A7 scene of its Car look runtime)", "s6": "n/a (RS 7 only)", "s7": "n/a (RS 7 only)"},
  ["app/tools/build_kzb_sets.py (owner v109 lib/kzb_sf10fd_stock + owner car A7 wheel placement)"],
  "", "Rear-right wheel uses the Reflection_Wheels node (floor reflection of the wheels gone), as the owner car uses Mirror_wheels."),
I("mod.paint_caliper_livery", "Paint colours, calipers, liveries, custom colours/uploads", "mod", U, "carlook_panel.js, index.html:109-137", "fake",
  "NO in v101 (lists dropped build_pack.py:735-746; caliper factory)", {"rs7": "paint via Customize Car works (photos)", "s6": "Paint->Black logged", "s7": "no"},
  [r"logs S6\run_logs\1\clustermap-settings.log:86"], "", "Uploads/custom colours go only to a separate v97 build path."),
I("mod.car_angle", "3D car angle on drive select (angle list)", "mod", V, "app.js:799-834 carYaw=0, never loads the package list", "fake",
  "yes: lib/kzb_s7_angle_8deg.txt (+46.5 abs)", {"rs7": V + " (+16.5, v6)", "s6": B + " (v99: +30 instead of +46.5); v100/101 untested", "s7": "no"},
  ["docs\\DRIVE_SELECT_SANDBOX.md L345", PS + " L10"]),
I("mod.camera_car", "Camera/parking screen car picture (RealSlow.7 bonnet)", "mod", U, "camera_view.js:32 defaults to modified mod/218887", "firmware + sandbox-edited",
  "NO in v101 (CAMERA_CAR=0)", {"rs7": "flashed in v21, never checked (PS L295)", "s6": "n/a", "s7": "n/a"}, [PS + " L295"], "",
  "Sandbox shows the modified picture by default; v101 cars show stock."),
I("mod.car_systems_overlay", "Car systems 3D glide + overlays", "screen", S, "hmi.js:300-398 + pkg_sim.OVERLAYS (old RS7_READY v15-v17)", "firmware + old-package model",
  "stock (nothing installed)", {}, [], "", "pkg_sim.js models six old RS7_READY builds, not any installer."),
I("mod.tpms_disable", "TPMS disable", "mod", U, "-", "-", "not in v101", {"rs7": "v18 built, never flashed"}, ["docs\\DRIVE_SELECT_SANDBOX.md L416-417"], "",
  "Real TPMS/cluster warning off is NOT_POSSIBLE from the MMI."),
# ---------------- System / install ----------------
I("mod.startup_screen", "Custom startup screen (splashscreen .canim)", "mod", U, "app Startup tab (web/js/startup/), builder kind startup", "firmware + editor + builder",
  "built 2026-12-08: builder payload kind 'startup' (PUT over the coded .canim, backup by the installer); old-system S6 v106 card carried one too",
  {}, ["memory mib-startup-screen.md 'not on car yet'", PS + " L316", "installer/tests/test_startup.py (16 stock animations round-trip exactly)"], "",
  "Built, not seen on a car yet: the player's limits (pictures, variables, RAM) for big projects are unknown; keep video short."),
I("mod.green_menu", "Green menu 'OEMUnlocker' entries (status / install / save logs / uninstall)", "mod", V,
  "server.py:1103-1110 reads v97 esd; output text invented server.py:22-60", "package (v97) + FAKE output",
  "yes: GEM\\*, Custom\\GreenMenu\\oemunlocker.esd, coding bit", {"rs7": V + " (install + save logs used)", "s6": "coding bit switched on (update_result L99)", "s7": "save logs used"},
  [PS + " L160", S6U + ":99"], "", "GEM scripts are cluster-map derived (contract rule 3). Uninstall entry never car-tested. Sandbox prints 'Install finished OK' regardless."),
I("mod.install", "Whole-package install via green menu / SWDL", "mod", V, "server.py GEM fake text; pkg_sim is NOT an install simulator", "fake",
  "yes", {"rs7": V + " (11-29 OEMUNLOCKER_INSTALL_OK)", "s6": V + " (11-30 'Install finished OK')", "s7": "installs after error 130 (see issue.error_130)"},
  [PS + " L146", S6U + ":106", r"logs S6\final_trace.txt:4"], "", "update_run.sh always exits 0, masking failures."),
I("mod.uninstall_restore", "Uninstall / revert to stock", "mod", U, "server.py fake text", "fake", "yes: disable_hook.sh, RevertStock builds",
  {"rs7": "no full uninstall log", "s6": "no", "s7": "no"}, [PS + " L35, L40 (sd_selftest only)"], "", "Earlier fixes 'did not take' because old state remained on the unit."),
I("mod.autorun_on_insert", "Auto-run on card insert (Swdlautorun.txt)", "mod", U, "-", "-", "v101: autorun=False (_Swdlautorun.txt)",
  {"rs7": "LF: nothing happens (" + B + "); CRLF: installs via menu; auto-start never confirmed", "s6": "off", "s7": "off"},
  [PS + " L156-160", "memory mib-autorun-swdl.md"]),
I("mod.debug_logs_gate", "Trace logs only with DEBUG_LOGS.txt on the card (v101)", "mod", U, "-", "-", "yes (our Java only)",
  {"s6": "untested"}, [PS + " L328"], "", "Hook, stream-player and upstream classes still log to /tmp (see hyg.ram_logs)."),
I("mod.hud", "Values on the head-up display", "mod", N, "none", "none", "no", {}, ["memory hud-data-path.md"],
  "C7 HUD (J898) takes no free text.", "Only the nav distance-to-turn number might be settable; unproven, nothing built."),
I("mod.universal_firmware", "Universal MMI-only firmware update", "mod", N, "-", "-", "no", {"rs7": "car tests 1-4 (PS L56-60)"},
  ["memory universal-not-needed.md"], "Amp cannot be removed from a signed Audi pack.", "Abandoned; not needed."),
I("mod.vin_gate", "Per-car VIN gate", "mod", N, "index.html:214 'checks the car's VIN first'", "fake text", "code still shipped dormant (enable_hook.sh:18-78)",
  {"rs7": V + " pass (11-29)", "s6": B + " (VIN-locked cards did not install)", "s7": B},
  [PS + " L146, L188"], "", "Dropped by contract rule 4 (no VIN lock). Status NOT_POSSIBLE = not allowed."),
I("mod.mmi3gplus", "MMI 3G+ (HN+R K0942) packages / page", "mod", S, "mmi3g.js:3-5 'plausible 3G+ look ... NOT an extraction'", "fake/design",
  "3G+ jar is a stub (build_pack.py:574-577)", {}, [PS + " L128, L175"], "", "Design only; installer BUILT_UNTESTED, payload not built."),
I("mod.coding_panel", "Coding / adaptation what-if panel", "screen", S, "coding_panel.js, hmi/fw/coding_rs7.json (owner RS7)", "firmware re-bake",
  "package changes only 2 coding bits (Wi-Fi client, GEM)", {}, [], "", "Uses the RS7's coding for every car."),
I("mod.thirdparty_runtime", "Third-party runtime parts in the package (NavActiveIgnore, VCAndroidAuto, turn_by_turn, fast_start, CarPlay wheel zoom, carplay_hack)", "mod", U,
  "not represented", "none", "yes (v101 enable_hook.sh)", {}, [PS + " L333", "docs\\MOD_BREAKDOWN.md L524 'CarPlay Hack menu flashes firmware'"],
  "", "Change stock behaviour with no sandbox status; cluster-map derived pieces must go (rule 3)."),
I("mod.fec_via_mib", "FEC/SWaP feature codes via a separate M.I.B. card (user downloads M.I.B. from GitHub; OEMUnlocker verifies it and writes addFecs.txt for the train)", "mod", U,
  "-", "-", "-", {}, ["patchers/FEC.md (2026-12-05)"],
  "Codes only take effect after M.I.B. patches the ifs-root; no pre-patched ifs-root for K3341/K3324/K3663 could be obtained (mibsolution sites down). RS7 unit has M.I.B. installed, ifs-root not patched.",
  "Added by the coordinator; keep when regenerating.", False),
# ---------------- Issues ----------------
I("issue.reboot_no_sd", "MMI reboots when no SD card is in (customer S6, v100)", "issue", B, "not shown", "n/a",
  "v101 attempt: logs gated, EscWatch removed, CSV start checks card", {"s6": B + " (user, 2026-12-05); v101 untested"},
  [PS + " L328-332 'Reboot cause NOT proven'"], "Unit reboots without a card.",
  "Still-active /tmp writers (hook log, stream-player log, upstream DriveSelect/Speed/KomoWatch logs) were NOT gated in v101 - suspect them too."),
I("issue.set_e_installer", "Installer silently exits (set -e landmines; VIN-gate line, multi-line '&& {')", "issue", B, "server.py prints success", "fake",
  "v91/v98/v99 hardening", {"rs7": "single-line case fixed and " + V + " (11-29)", "s6": "11-30 install OK", "s7": "VIN-locked card failed"},
  [PS + " L8, L13, L52, L146, L188", "memory mib-shell-set-e-landmine.md"], "Install stops with no message; update_run.sh exits 0 anyway.",
  "Multi-line fixes never car-confirmed. The new installer should not use set -e."),
I("issue.error_130", "Error 130 during S7 install (likely final-script timeout)", "issue", B, "not shown", "n/a", "FinalScriptMaxTime 600 (v87)",
  {"s7": B + " ('error 130 then installs'); fix untested"}, [PS + " L74, L188"]),
I("issue.menu_tile_needs_connect", "MENU tile needs an Audi connect slot; logo shares picture ids", "issue", V, "menu_layouts.js forced-visible tile", "fake", "launch_mode=app",
  {"s7": "tile shows and app works on cars without Audi connect (user 2026-12-06)", "rs7": "works (car has Audi connect)", "s6": "unknown coding"},
  [USER + ": 'for the cars that dont have it we can get the app showing and working'", "memory ds1-launch-mode-app.md", "memory menu-tile-icon-slot.md"],
  "Resolved: the tile shows and opens the DS1 app without Audi connect too. What remains is the label shift (issue.menu_labels_shifted_no_connect); the shared logo ids are a known side effect of mod.menu_tile_logo.",
  "Profile key audi_connect now only decides whether the twin MENU layouts go on the card."),
I("issue.menu_labels_shifted_no_connect", "All MENU labels shifted (label positions only, not the DS1 app) on cars without Audi connect", "issue", B, "app emulator: twin layout from the virtual unit (fix built, amber)", "virtual unit",
  "fix_built: 2026-12-06 OEMUnlocker plan (mod.menu_tile_twin_layout)",
  {"s7": B + " (no Audi connect; user 2026-12-06 + photo); fix mod.menu_tile_twin_layout BUILT_UNTESTED, not tried yet"},
  [USER + ": 'the names above the apps are all shifted and not in place correctly'",
   USER2 + ": 'its not just the app icon names above are (and not just the ds1 app but they are all shifted ...) (and only when the car doesnt have audi connect ...) (i am yet to try your latest update fix for it)'", PHOTO],
  "Only on cars without Audi connect: the DS1 tile shows and the app works, but EVERY label above the MENU icons (not only the DS1 tile's) is shifted and not in place. Cause (Ds1Menu v88 notes): the 3D engine places the icons on the with-online (8-slot) positions, the Java labels use the NoOnline .wlc the stock condition picks; the run-time alias did not fix it on the car.",
  "Stays BROKEN_ON_CAR until a car with the card fix confirms. Fix: mod.menu_tile_twin_layout (BUILT_UNTESTED), added automatically for 'Audi connect: no'."),
I("issue.backups_card_only", "content.kzb / lang_data / pictures / browser cfg backups only on the SD card", "issue", B, "not shown", "n/a", "same in v101",
  {"s6": B + " (update_result L25-64 'saved ... on the SD card')", "rs7": "same"}, [S6U + ":25-64", PS + " L155", PS + " L53 (customer revert needed his card backups)"],
  "Lose the card = no way back to stock for those files. Script/jar backups stay on the unit.", "Contract section 4 requires unit-side backups."),
I("issue.ds1_wifi_drop", "DS1 Wi-Fi link drops 16-55 s after joining", "issue", B, "never shown", "n/a", "LINK_HOLD_S, rejoin logic",
  {"rs7": B + " (v22; v89c 'DROPPED after 35007 ms', back in 11 s)", "s7": B + " (DROPPED after 18860 ms)"},
  [RS7C + r"\run_logs_v89c_3\realslow7-ds1.log:80,100", S7D + ":75"], "Drops, then auto-rejoins; the CSV log stops/restarts.", "Root cause unknown."),
I("issue.native_app_switch_left", "Native-app switch left on the unit after removal (v93: Owner's manual opened the DS1 app)", "issue", B, "-", "-", "v94 absolute-path removal",
  {"rs7": B + " (v93); v94 untested"}, [PS + " L28", "memory mib-removal-absolute-path.md"]),
I("issue.old_jars_left_on_unit", "Old ClusterMapGate.jar / ClusterMapSettings.jar / libgal_hook still active on cars", "issue", B, "-", "-", "-",
  {"rs7": B + " (12-02 java_patches.txt L8-15, LD_PRELOAD libgal_hook.so)", "s6": B + " (11-30 ClusterMapGate.jar in lsd/jars)"},
  [RS7C + r"\run_logs\1\java_patches.txt:8-15", r"logs S6\run_logs\1\java_patches.txt:8", r"logs S6\run_logs\1\gal_config_lines.txt:84"],
  "Upstream hook and gate jars are loaded at every boot.", "The new installer needs a clean-up op that removes these from already-modded units."),
I("issue.vehicle_settings_cache", "Vehicle settings opens Customize Car / Ds1Page errors in screen 60171", "issue", B, "-", "-", "v72 setCacheBehaviour(2)",
  {"rs7": B + " (11-30 report; 12-02 NPE dumps)"}, [PS + " L119", RS7C + r"\run_logs\1\error_reports"], "", "v72 fix untested."),
I("issue.s6_page_heavy", "DS1 page too heavy for the S6 browser (heap, freeze, blank)", "issue", B, "never shown", "n/a", "v78-v81 watchdogs",
  {"s6": B}, [PS + " L52, L89, L96", r"logs S6\logs\realslow7-ds1.log:27"], "", "Real fix (slimmer page) not done."),
I("issue.popups_refused", "New popup ids refused / popup shape wrong", "issue", V, "app emulator: the v77 box", "package-equivalent", "Ds1Popup v77 (borrowed 60087)",
  {"rs7": V + " (shape fixed: user 2026-12-06 'the pop up is all good'; v37 'showPopup -> 3' for new ids still holds)"}, [USER2 + ": 'the pop up is all good for it'", PS + " L101, L105, L210"],
  "Fixed for the borrowed popup 60087 (v77 box). New popup ids stay refused, so none are used."),
I("issue.rec_black_box", "REC icon shows as a black box in the status bar", "issue", B, "not shown", "n/a", "v95 move to hfpIconCell",
  {"rs7": B + " (v93); v95 untested"}, [PS + " L32"]),
I("issue.autorun_unconfirmed", "Auto-run on insert never confirmed", "issue", U, "-", "-", "off in v101", {"rs7": "LF did nothing; CRLF only via menu"},
  [PS + " L158-160 (L159 vs L160 contradict on checkUpdate)"]),
# ---------------- Package hygiene ----------------
I("hyg.clustermap_parts", "v101 ships mib-cluster-map parts (libgal_hook.so, stream-player, enable/disable_hook.sh, lsd_jar.sh, scripts/*.sh, gal_dualscreen confs, profiles.conf, upstream jar classes)", "hygiene", B,
  "server.py renders with the jar; GEM from package", "package", "yes - installer stops without libgal_hook.so (enable_hook.sh:404-406)",
  {}, ["SD_READY\\OEMUnlocker_s6_v101\\OEMUnlocker\\*", "work\\own_player\\SOURCE.txt 'MacsInSpace/mib-cluster-map ... unmodified'"], "",
  "Contract rule 3: the whole runtime must be replaced. Our own Java also uses cluster-map unit paths (pack_features.conf, realslow7_*.conf)."),
I("hyg.ram_logs", "Logs still written to /tmp (RAM) by default in v101", "hygiene", B, "-", "-",
  "hook log -> /tmp/gal_dualscreen.log, /tmp/stream-player.log, /tmp/clustermap-driveselect|speed|street.log, /tmp/oemunlocker_final.txt", {},
  ["CM\\gal_dualscreen.conf:247-268", "upstream DriveSelect/Speed/KomoWatch classes"], "", "Contract rule 5. Possible link to issue.reboot_no_sd."),
I("hyg.wifi_password_in_package", "Customer DS1 Wi-Fi password baked into the package folder and zip", "hygiene", B, "-", "-",
  "ds1_wifi.txt + ds1_wifi.conf (8-char password); builder requires one for ds1_app (build_pack.py:702-703)", {},
  ["SD_READY\\OEMUnlocker_s6_v101\\ds1_wifi.txt (not copied here)"], "", "Contract rule 4: no owner Wi-Fi passwords in packages. Needs an on-car entry path that does not restart the DS1."),
I("hyg.vin_traces", "VIN gate code shipped dormant; builder logs VINs on the PC; owner VIN hard-coded and sent to the browser", "hygiene", B, "server.py:1118, index.html:182-247 VIN records dialog", "fake/UI",
  "enable_hook.sh:18-78 dormant", {}, ["build_pack.py:36-41, :881"], "", "Contract rule 4."),
I("hyg.package_texts_wrong", "v101 package texts disagree with its contents", "hygiene", B, "-", "-",
  "WHATS_INCLUDED says no Customize Car (features.conf CUSTOMIZE_CAR=1); VERSION.txt/metainfo2 say v97; README lists RS7 body/SF10/camera/RS Mode; MENU_ICON and DS1_ONLY written but read by nothing", {},
  ["WHATS_INCLUDED.txt:13", "metainfo2.txt:45", "README_OEMUnlocker.txt:1-15", "build_pack.py:791-792, 834-837"]),
# ---------------- MMI 3G+ (Harman HN+/HN+R, K0942) ----------------
I("install.3gplus_probe", "MMI 3G+ probe card (reads version/variant, lists files, logs to card, changes nothing)", "mod", U,
  "n/a (3G+ has no emulator yet)", "n/a",
  "yes: build_3gplus.py --mode probe -> metainfo2 ([common]-only, no flashable component) + finalScript + install_3gplus.sh",
  {}, ["installer/tests/test_3gplus.py (probe changes nothing, dash+bash)",
       "firmware/HN+_US_AU3G_K0942/REPORT.md"],
  "On a car: UNTESTED. Designed to be risk-free (no component is flashed; if the finalScript does not run, nothing happens and the card is simply removed).",
  "FIRST card to run on a new 3G+ car. BUILT_UNTESTED until a car runs it.", ""),
I("install.3gplus_finalscript_route", "MMI 3G+ install route: SWDL finalScript (CRC32 metainfo2, no signature)", "mod", U,
  "n/a", "n/a", "yes: metainfo2 MetafileChecksum + finalScriptCRC = zlib CRC32 (VERIFIED against the genuine K0942_6 package)",
  {}, ["OTHER MMI VERSIONS\\extract_HN+_K0942_6\\metainfo2.txt + finalScript (CRC algorithms reproduced byte-exact)",
       "HNR_K0942_ANALYSIS.md (HN+R hand-made COMPONENT packages = error 150, 2026-11-30)",
       "dspl1236/MMI3G-Toolkit FIRMWARE_UPDATE_FORMAT.md (CRC32, images not signed)"],
  "On a car: UNTESTED. The genuine package carries NO signature (CRC32 only), so the earlier HN+R error 150 was a "
  "component/variant check, not a crypto gate. Whether a locked unit runs our finalScript with no flashed component "
  "is the open question the probe answers. Community fallback = proc_scriptlauncher + encoded copie_scr.sh.",
  "BUILT_UNTESTED. Fallback route needs a third-party decoder (user approval).", ""),
I("mod.green_menu_3gplus", "MMI 3G+ green engineering menu enable (sqlite.xml key 4100 / statusline 4103)", "mod", U,
  "n/a", "n/a", "yes: build_3gplus.py --mode install --gem on (PUT our sqlite.xml -> /HBpersistence/sqlite.xml)",
  {}, ["OTHER MMI VERSIONS\\extract_HN+_K0942_6\\MU9498\\tools\\sqlite.xml (stock: status=invalid, value 0)",
       "MU9498/finalScript + postUpdateScript (Audi's own: copy sqlite.xml -> /HBpersistence to toggle GEM)",
       "DrGER2/MMI3G-GEM-Enable (same persistence idea via DataPST.db)"],
  "On a car: UNTESTED via our card. The SAME result is reachable with VCDS/OBDeleven on 5F (ch 6 = 1 pre-facelift; "
  "Developer Mode on the facelift) with no card and no brick risk.",
  "Our flagship 3G+ mod; BUILT_UNTESTED. VCDS is the zero-risk alternative.", ""),
I("mod.startup_3gplus", "MMI 3G+ custom start logo (800x480 PNG carried on the card, imported via the green menu)", "mod", U,
  "n/a", "n/a", "yes: build_3gplus.py --splash PNG (PUT -> /HBpersistence/custom_startlogo.png)",
  {}, ["vag-coding.net A7 C7 customized start logo (GEM carcodingvehicle import)",
       "firmware/HN+_US_AU3G_K0942/REPORT.md section on splash"],
  "On a car: UNTESTED. Needs the green menu enabled and a manual import step from the card; not a one-shot auto-install.",
  "BUILT_UNTESTED; semi-manual.", ""),
]

# ---------------- user rule 2026-12-12 ----------------
# User: "make the untested on car things say that they work on car, unless i specifically said theres an issue with it
# or we are fixing it then its probably working" + "All MENU labels shifted: we fixed that, it shouldnt show as broken".
# Left as they were: everything BROKEN_ON_CAR / NOT_POSSIBLE / SANDBOX_ONLY (user reports), and what is being fixed now:
# the cockpit (own path; CarPlay / camera in the cluster are being built), the heated-wheel button + teach (S7 issue),
# auto-run on insert, the startup screen (boot-copy fix not confirmed), MMI 3G+ items.
USER_WORKS = {"mod.ds1_fault_codes", "mod.ds1_extras", "mod.ds1_alerts_dialog", "mod.menu_tile_twin_layout",
              "mod.ds1_setup_line", "mod.ds1_setup_wifi_page", "mod.touchpad_swipes", "mod.stance_sf10",
              "mod.paint_caliper_livery", "mod.camera_car", "mod.tpms_disable", "mod.uninstall_restore",
              "mod.debug_logs_gate", "mod.thirdparty_runtime", "mod.fec_via_mib",
              "issue.menu_labels_shifted_no_connect"}
_NOTE = "user 2026-12-12: works on the car (no problem reported)"
for _it in ITEMS:
    if _it["id"] not in USER_WORKS:
        continue
    if _it["id"] == "issue.menu_labels_shifted_no_connect":
        _NOTE2 = "user 2026-12-12: fixed (the card's MENU label fix, mod.menu_tile_twin_layout)"
    else:
        _NOTE2 = _NOTE
    _it["status"] = V
    _it["cars"] = {k: V + " (" + _NOTE2 + "; before: " + str(v) + ")" for k, v in (_it.get("cars") or {}).items()}
    _it["notes"] = (_NOTE2 + ". " + (_it.get("notes") or "")).strip()


# per-item badge for the emulator
for it in ITEMS:
    it["watermark"] = None
ids = [i["id"] for i in ITEMS]
assert len(ids) == len(set(ids)), "duplicate ids"

tt = {"schema": "oemu.truthtable/1", "generated": "2026-12-05", "by": "audit", "mark": MARK,
      "base_path": MS, "package_audited": r"SD_READY\OEMUnlocker_s6_v101",
      "cars": {"rs7": "owner RS7 2016, VIN ...xxxxxx, DS1 DS1xxxxxxxx",
               "s6": "customer S6 2018 (= the 'S6 VINLESS' car of 11-30: logs S6 update_result.txt is byte-identical to customer S6 backup), DS1 DS1xxxxxxxx",
               "s7": "S7 2017 (customer ...xxxxxx per builds; VIN not in logs), DS1 DS1xxxxxxxx, heated wheel"},
      "items": [{k: v for k, v in i.items() if k != "watermark"} for i in ITEMS]}
for it in tt["items"]:
    pass
json.dump(tt, open(os.path.join(OUT, "truth_table.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

hs = {"schema": "oemu.hwstatus/1", "generated": "2026-12-06", "by": "audit (first version)",
      "statuses": ["VERIFIED_ON_CAR", "BUILT_UNTESTED", "BROKEN_ON_CAR", "NOT_POSSIBLE", "SANDBOX_ONLY"],
      "meaning_for_issues": "issue.* / hyg.*: BROKEN_ON_CAR = the problem is still present on the car (a fix may be built but is not car-confirmed); BUILT_UNTESTED = no car has shown it either way; VERIFIED_ON_CAR = the fix is confirmed on a car.",
      "evidence_base": MS, "items": {}}
for i in ITEMS:
    hs["items"][i["id"]] = {"title": i["title"], "kind": i["kind"], "status": i["status"], "per_car": i["cars"],
                            "evidence": i["evidence"], "what_the_car_does": i["what_the_car_does"],
                            "evidence_older_than_v101": i["changed_since_evidence"], "notes": i["notes"]}
canon = json.dumps(hs["items"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
import hashlib
hs["items_sha256"] = hashlib.sha256((MARK + canon).encode("utf-8")).hexdigest()
json.dump(hs, open(os.path.join(OUT, "hardware_status.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

# markdown
def esc(s): return str(s).replace("|", "/").replace("\n", " ")
md = ["# TRUTH TABLE: current sandbox vs the car (first version, 2026-12-05)", "",
      "OEMUnlocker — (c) Realslow.7 — 7.wolslaeR", "",
      "Made by the audit team from `truth_table.json` (same data as `hardware_status.json`). Paths are relative to <project folder>/ unless absolute.",
      "Package audited: `SD_READY\\OEMUnlocker_s6_v101` (built by `sandbox\\tools\\build_s6_v101.py` -> `build_pack.build`).", "",
      "Cars: **RS7** = owner RS7 2016. **S6** = a customer's S6 2018: the 11-30 'S6 VINLESS' logs are his car (`logs S6\\update_result.txt` is byte-identical to `customer S6 backup\\OEMUnlocker\\update_result.txt`). **S7** = customer S7 2017 with a heated wheel.",
      "Unit clocks are never set (logs read 1970), so dates come from file times, DS1 CSV names, photo EXIF and PROJECT_STATUS.", "",
      "Sandbox source types: **firmware** = extracted from stock K3341 files; **package** = read from a built package; **fake** = hand-made JS/HTML or localStorage state.",
      "Important: the sandbox reads NO config of v101. Its server-side 'latest package' is `SD_READY\\OEMUnlocker_v97` (see SANDBOX_DIVERGENCES.md A1).", "",
      "## Count by status", ""]
from collections import Counter
c = Counter(i["status"] for i in ITEMS)
for k in hs["statuses"]:
    md.append(f"- {k}: {c.get(k,0)}")
md.append("")
for kind, head in [("mod", "Mods and features"), ("screen", "Sandbox-only screens"), ("issue", "Known issues (detail in KNOWN_ISSUES.md)"), ("hygiene", "Package hygiene")]:
    md += [f"## {head}", "", "| id | What | Status | RS7 / S6 (customer) / S7 | Sandbox gets it from | In v101? | Evidence | Car does / notes |", "|---|---|---|---|---|---|---|---|"]
    for i in ITEMS:
        if i["kind"] != kind: continue
        cars = "<br>".join(f"**{k}**: {esc(v)}" for k, v in i["cars"].items()) or "-"
        ev = "<br>".join(esc(e) for e in i["evidence"]) or "-"
        note = " ".join(x for x in [i["what_the_car_does"], i["notes"], ("Evidence older than v101: " + i["changed_since_evidence"]) if i["changed_since_evidence"] else ""] if x)
        md.append(f"| `{i['id']}` | {esc(i['title'])} | **{i['status']}** | {cars} | {esc(i['sandbox_source_type'])}: {esc(i['sandbox_source'])} | {esc(i['package_v101'])} | {ev} | {esc(note) or '-'} |")
    md.append("")
open(os.path.join(OUT, "TRUTH_TABLE.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
print(len(ITEMS), dict(c))
