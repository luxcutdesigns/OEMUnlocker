<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Unit runtime — STATUS

Updated: 2026-12-07 (one-pass check added; earlier: 2026-12-05 end of session 1). Nothing has run on a car. Every unit feature is `BUILT_UNTESTED` on the new
runtime, whatever the old jar's status was.

## Done
- **2026-12-11 v109 port (NOT car-tested):** units switch, Ds1Timers (launch timer, Timers screen), Ds1DynoView, v109
  Ds1Perf, v105 Ds1Dyno + knkv + dyno_hp_per_gps/dyno_sae, Ds1Cockpit screens (gauges/timers/dyno), /units, /act,
  action cockpitscreen, page from HOME/ds1ui.html first. **Customize Car in Setup MMI** = car/CarLookSetup.java (choices
  from conf/carlook_menu.conf, made by the builder's carlook recipe "menu"); car/CustomizePage stays a skeleton (the
  old drive-select menu). Jar 215 classes, v46.
- `build_jar.py` → `out/OEMUnlocker.jar`: **198 classes, all Java 1.2 (v46), all in `com/realslow7/oemunlocker/`**
  apart from the six stock-named activators (boot variant A, DESIGN 3.1/9). No constant-pool string names cluster-map
  (`clustermap`, `ClusterMap`, `gal_dualscreen`, `stream-player`, `libgal_hook`, …). Compiled against stubs ONLY.
  Includes the cockpit team's `cockpit/src` package. Header line checked in every source file.
- `run_tests.py`: PC tests `test/PagesModelTest.java` (pages.json rules) and `test/PagesIdsTest.java` (id assignment and
  range limits). ALL OK.
- `core/` Mark, Paths, Log, Conf, Json, Files, Features. `hmi/` Sm, Texts, Frame, Ids, Line, SetupLines,
  SetupFactory, SystemMenuFactory. `boot/Boot` + the six activators. `touch/` Touch, TouchSetup. `ds1/` (20 classes,
  plus the cockpit driver over the cockpit team's CockpitArt/CockpitOutput). `data/DriveMode` (all 61 stock listener
  methods). `car/` skeleton. `pages/` Model, ModelIds, Engine, Actions (one action runner shared by the touch pad,
  star key and pages).
- Docs: `INVENTORY.md` (57 upstream items → replacements), `notes/STOCK_HOOKS.md` (firmware evidence),
  `DESIGN.md`, `CONFIG_FORMATS.md` v1.2, `tools/check_trains.py` → `notes/TRAIN_CHECK.md` (stock refs per train): **all 163 stock refs present on K3341, K3324 and K3663** (2 checker false positives, explained in the file).
- Audit inputs applied: no stock screen id reused (the DS1 page moved off 60171 to 68920+); no invented popup ids
  (popups only log); ESC removed; lazy feature start-up; LAUNCH_MODE defaults to button.
- v103 fix carried over (coordinator): ds1ui.html = the v103 page (prefs fetched before start, MMI copy is the truth,
  one guarded reload after preset Load/Default/Reset); Ds1Prefs key limit 120, write debounce 2 s, presets g1p1..g2p5
  kept in the MMI prefs (`state/ds1_prefs.conf`) with an optional card copy, card-only presets migrated on load.
  Kept under `state/`, not `conf/`, because `conf/` is installer-owned (PUT overwrites it). Both are in
  `/mnt/app/eso/oemunlocker/`, never gal_dualscreen.
- Final installer paths applied (`core.Paths`): jar `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar`, `conf/`,
  `cockpit_font.bin` (passed to CockpitArt.load).
- Not shipped (contract §8): the Dyno Spectrum DTC table (now an optional `conf/ds1_dtc.txt` from the user's source)
  and the two DS logo images in `ds1ui.html` (blanked). The other 8 embedded pictures in ds1ui.html (one is the
  "AUDI PERFORMANCE" splash) still need an owner check by the audit team.

## One-pass check of the runtime — 2026-12-07 (RS7 K3663 "half installed")
- Read for first-start seeding: nothing in the runtime seeds state that the HMI needs before it builds a screen.
  Features (conf/features.conf), the launch mode (Ds1Menu.launchMode: state/ds1_prefs.conf, else conf/ds1.conf
  LAUNCH_MODE, else "app"), the touch pad / star key (conf/touchpad.conf) and the cockpit (conf/cockpit.conf, then
  state/cockpit.conf) are all read from files the card installs, at the first HMI start. state/* is written only on a
  user change. So the runtime is complete after ONE install + ONE MMI start; no change needed in the jar (not rebuilt).
- What made the first RS7 card look half done: (1) it had no conf/cockpit.conf (stale app server, see
  installer/STATUS.md), and Ds1Cockpit.readConf defaults COCKPIT_GAUGES to false, so the gauges stayed off until the
  user switched them on in the DS1 page; (2) the jar only starts with the next MMI start, which the update does not
  always do. The installer now asks for the stock reset after an auto-run install (PLAN_OPS.md section 12).
- K3663 (J9 1.16) is still not car-tested with this jar; the V2 card is the first test. Logs to ask for: the card's
  oemunlocker/logs/ (final_trace.txt, final_last.txt, install_<n>.txt) and, with DEBUG_LOGS.txt, /tmp/oemunlocker_debug.txt.

## To do (next)
1. **Car test of boot + one Setup MMI line** (Touch pad & buttons) on K3341 with DEBUG_LOGS.txt. That proves the shadow
   activators, `Sm.addPage` (Units clone), `Frame` (screen 110032 clone) and `Texts`. Everything else depends on it.
2. Pages engine: car test of nested pages, BACK from an option list (event 121 is sent after a choice; untested),
   and live line-text update. Item presses are dispatched in Java (Engine.onEvent), not through the state machine.
3. Customize Car: `car/` is a skeleton (load() false, pick/restart only log). It needs our own per-train kzb site table
   and a replacement for the upstream `carpaint` binary. Hardware status: NOT ported.
4. Popups: DONE 2026-12-06. The user confirmed the touch pad popup works on the car ("the pop up is all good"), so
   Ds1Popup.SLOT_VERIFIED = true and the Car Activator shapes popup 60087 again (as the working v77 runtime did); the
   DS1 warning dialog uses the same box (untested on the car).
5. Check the Settings/System activators on K3324/K3663 byte by byte (the firmware team checked only the Car ones). Our
   re-implementations are K3341 decodes.
6. K3663: J9 1.16. Needs one car test of the jar. The cockpit path is unverified there (dmdt/NVIDIA libraries changed).
7. Boot variant C (`-Dlsd.bundles` + `boot.*` subclasses, so no stock class is shadowed). It needs an installer op.
8. Translations: our line texts are English only (upstream had DE/RU tables). Small.
9. Text id budget: 200 ids (119800-119999). Each visible page line keeps its own id. With the 120-item cap this fits,
   but it has no margin.

## Blocked
- nothing on our side. Car tests need the user.

## Contract questions
1. **Installer (paths settled):** jar `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar`, config `/mnt/app/eso/oemunlocker/conf/`,
   font `/mnt/app/eso/oemunlocker/cockpit_font.bin`; the runtime uses them (`core.Paths`). Open point: the runtime writes `state/*` itself, so those files are not in your backup index: uninstall must
   also remove `/mnt/app/eso/oemunlocker/state/` (and the then-empty folders).
2. **Installer:** for boot variant C, add an op (e.g. `LSDOPT -Dlsd.bundles=/eso/oemunlocker/conf/bundles.properties`)
   that inserts a `VMOPTIONS` line into lsd.sh the same way LSDJAR does. The bundle list must be made per train from
   the jxe's built-in `LSDPropertiesGenerated` (113 entries) with six values changed.
3. **App:** the emulator must implement CONFIG_FORMATS section 6 exactly (limits 16 pages / 40 items per page /
   120 items total / 8 entries; tree rule; availability rules). `test/Pages*Test.java` are the reference cases.
4. **Cockpit:** `DisplayableOutput` gets the Car bundle's BundleContext (`Ds1.context()`); styles are read from the
   cards' `oemunlocker/cockpit_styles`. OK?

## Needs approval
- none

## 2026-12-12 Customize Car groups Car model / Rims / Rim finish (custmenu)
- No runtime logic change: car/CarLookSetup.java already writes any group of conf/carlook_menu.conf (same file format);
  the builder now makes every choice of a group write the same places (stock bytes where a choice changes nothing) and
  no byte is in two groups. Doc comment updated; jar rebuilt (215 classes, v46, --check OK, run_tests ALL OK).
- PC check (scratch, not shipped): the real CarLookSetup compiled against the stubs read a 100 KB A7 menu (6 groups, up
  to 94 places per group), found every group on Factory, wrote the last choice of each group, read it back, wrote
  Factory again: the content.kzb copy = stock byte for byte.

## 2026-12-12 Customize Car: Car angle on every car + every car panel group in the menu (angleall / menuall; NOT car-tested)
User: "angle should turn whichever car is previewed, not just the 7 series of cars" and "these should all be selectable and
changeable within the car's MMI in the Customize Car setting we added".
- **Car angle** (-8, -4, +4, +8, +15, +30, +45 deg): the menu's angle choices now carry the car's kzb variant (planner
  `{"deg", "variant"}`), builder recipe angle mode `variant` (_carscene.angle_writes): the car's drive select AND car menu
  scenes, left + right (12 nodes per car: Interior/Exterior/Reflection placeholders; A6 allroad drive select = its own
  CarLocator/Exterieur copy instead of the missing Exterior placeholder). Each node's Transformation = P x T(c) x R_y(deg) x
  T(-c), c = the car's wheel centre: the car turns in place (centre stays put, scale kept), on all 9 cars. A Car model choice
  only repoints the placeholders (ref bytes) and sits on the same wheel centre (within 1 cm), so the swapped car turns in
  place too. The old `scope` mode (AU573 / all CharismaView, around the placeholder origin) stays for plain angle changes.
  Bytes: the placeholders' 64-byte Transformations only; disjoint from Car model (refs + template translations) and Rims.
- **Menu = every car panel value group**: Brake calipers (now the panel's 7 colours, same bytes as Edit the car exports:
  Red, Black, Yellow, Blue, Orange, Silver, Green), Brake discs (Dark, Carbon ceramic grey, Bright), Grille (Gloss black,
  Titanium, Chrome, Carbon grey, Red), Exterior trim (RS 7) (Gloss black, Satin black, Titanium grey, Silver, Red, Blue,
  Bronze; only the RS 7 body shows it), Interior (Black, Rotor grey, Lunar silver, Nougat brown, Magma red, Arras red,
  Beige). planner MENU_VALUE_GROUPS + _value_choices (= car_panel.js colourGroup / tableSets bytes), recipe `sets`.
  Form toggles caliper / brake_disc / grille / trim / interior (default on). Builder MENU_MAX_GROUPS 8 -> 16 (the Java page
  lists groups like a choice list; 11 groups + Restart line; the main page never had more than 7 lines on the car).
- Final group list (RS 7): Car model 8, Paint 9, Rims 8 (SF10 with opt-in), Rim finish 9, Brake calipers 7, Brake discs 3,
  Grille 5, Exterior trim (RS 7) 7, Interior 7, Car angle 7 (+ Factory each). A6 allroad: same minus Car model.
  Menu ~111 KB (allroad ~55 KB) of 256 KB.
- NOT a menu group: **RealSlow.7 body** (141 KB of mesh bytes in 1023 sets; as menu rows Factory + On in hex = ~565 KB,
  over the 256 KB menu limit). It stays an Edit the car opt-in. Would need a side file the runtime copies in (Java change).
- Car panel 3D preview: it has no car-angle control (nothing to change there).
- Tests: installer/tests/test_custmenu.py 5 tests OK (new test_5: angle on 584 shown-car scene nodes = 9 variants x every
  Car model choice x -8/+45, yaw + deg, wheel centre stays within 2 mm (own car) / 1 cm (swapped model); all-pairs +
  random combos + Factory = stock with all 11 groups); full installer suite; app export check RS 7 (+SF10) and A6 allroad:
  check_card OK, virtual install + uninstall = stock (throwaway profiles/exports deleted). Jar unchanged (no Java change).
  Backups *.before_angleall / *.before_menuall.
