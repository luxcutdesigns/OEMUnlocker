<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# App team — STATUS (2026-12-05)

Launch: double-click `app/OEMUnlocker.pyw` (port 8777, Edge/Chrome app window) or `py -3 app/server.py [port]`.
Verified in Chrome (port 8781/8791/8792 test servers): all tabs load, no console errors, emulator draws MENU from the
stock K3341 unit extraction, Export unchecking removes a change from the preview.
Round 3 (port 8793): test car opened, emulator = "this plan installed on a virtual MHI2_US_AU57x_K3341 unit", no
console errors.

## 2026-12-12 RealSlow.7 body + Stance SF10 wheels: opt-in car options (RS 7 only; NOT car-tested via OEMUnlocker)
- **Car panel** ("Edit the car" > "RealSlow.7 options"): two checkboxes, OFF by default, never added by a preset /
  Available mods / default: `RealSlow.7 body` (hw `mod.realslow7_body`, VERIFIED_ON_CAR for rs7 = same body bytes as the
  owner car) and `Stance SF10 wheels` (hw `mod.stance_sf10`, BUILT_UNTESTED: wheel mesh = owner car, placement in the
  RS 7 scene is new). Each = ONE change kind `carlook`, mod = its name, inputs {recipe "kzb_set", name, hw_key}.
  Other models: shown disabled with the reason; planner leaves them out ("made for the RS 7 Sportback 3D car only").
- **Recipes** `installer/builder/payloads/kzb_sets/{realslow7_body,stance_sf10}.json` (oemu.kzbsets/1: stock_sha256
  d927560f..., sets {off, old, new} <= 256 B, touches, why_only), made by `app/tools/build_kzb_sets.py` from the owner
  v109 card lists (work/owner_v109/OEMUnlocker_final/lib: kzb_body_stock_to_v6 + kzb_uvfix; kzb_sf10fd_stock) on stock,
  checked against the owner car's content.kzb (SD_BACKUPS/card_2026-12-09_before_merge_v105/.../content.kzb.original).
  Body = 133697 B (AU573_RS7_PA_Exterior + A6 Avant-only material #478 + A6 Avant atlas) = car bytes except the 2 Car
  look Model headers (car 405 = A7 paint, here 410 = RS 7 paint). SF10 = 345981 B: v19 wheel in the free mesh slot #703
  (= car), A3RubberNew Texture1, and the 4 wheel nodes of AU573_RS7_PA_Geometry (FL, FR, rear, Reflection_Wheels) ->
  #703 with the owner car's placement (scale 1.065, passenger side turned) moved from its A7 scene into the RS 7 frame.
  Why: the owner's car shows the SF10 through AU573_A7_PA_Geometry (its Car look runtime's Model swap); a car without
  that runtime shows AU573_RS7_PA_CharismaView. The wheels' floor reflection is gone (its node carries the rear-right
  wheel, as Mirror_wheels does on the owner car). No byte in both recipes. SF10 Grey rim = the existing "Rim finish"
  choice (preview only, still no builder recipe); calipers/trim preset not included.
- **Builder**: carlook recipe `kzb_set` (carlook.py, KINDS.md, schema enum): refuses unless this train's stock kzb has the
  recipe's sha256 and every `old` = stock; combines with paint/caliper/angle/menu in ONE full-file PUT of content.kzb,
  so uninstall = the backed-up file. A car whose content.kzb still has the old-mod body/SF10 bytes: the card's kzb is
  always made from the PC stock file (not from the car), MIGSTOCK archives the old file when the run sees an old-mod
  trace, uninstall = stock. A modified kzb with NO other old-mod trace is kept as the unit's "original" (installer
  rule, PLAN_OPS section 9) and would come back on uninstall. The v109 customer cards (other session) put the owner's
  body/SF10 back to stock on install (lib/kzb_rv_*.txt); our recipe starts from stock either way.
- **Preview**: virtual unit (real builder + installer) carries the bytes once ready; until then
  `carmodels._with_kzb_sets` exports from stock + the checked options (cache/car/kzbset_<names>_<sha>.kzb, max 3).
  Emulator CAR / drive select uses the same renderer, so it shows the SF10/body too.
- **Tests**: `installer/tests/test_bodysf10.py` (4): alone / together / with paint = stock + sets (all 3 trains), owner
  car regions match, refusals, real card -> check_card OK -> virtual install over stock and over an old-mod car,
  twice = once, uninstall = stock kzb (tree = stock for the clean unit). test_payloads, test_builder, test_e2e,
  test_canonical still pass. App (port 8800, headless Chrome, throwaway RS 7 + S6 profiles, deleted): options appear,
  ticking swaps the 3D car to the SF10/body (car panel + emulator drive select), unticking = stock wheels; export ->
  check_card OK; its content.kzb = the preview's kzb (sha 2e1b437a...); virtual install + uninstall = stock; S6 ->
  left out with the reason. Backups `*.before_bodysf10` (carlook.py, KINDS.md, plan.schema.json, planner.py,
  car_panel.js, carmodels.py, gen_truth.py, shared/hardware_status.json, STATUS.md).
- Open: car test on an RS 7 with the public runtime (which scene it shows, SF10 placement, rear-right wheel); other
  models (S7/A7 have their own wheel nodes, not made); a builder recipe for Rim finish (SF10 Grey).

## 2026-12-11 Public unit brought up to v109 for Export + Customize Car menu in Setup MMI (NOT car-tested)
- **Public runtime (`unit/src/com/realslow7/oemunlocker`), ported from the owner v109 (no VIN lock, no owner Wi-Fi,
  no enable_hook, no autorun):** units switch (Ds1Prefs `units` + `/units`, ds1.conf UNITS default, Ds1Live.metric
  volatile), cockpit launch timer + Timers / Dyno screens (new ds1/Ds1Timers, ds1/Ds1DynoView drawn via the new public
  facade `cockpit/.../CockpitPaint` on CockpitArt; Ds1Cockpit screens gauges/timers/dyno, launch HUD also with the
  gauges off; `/cockpit?screen=&launch_hud=`; cockpit.conf COCKPIT_SCREEN / LAUNCH_HUD / SHIFT_RPM), v109 Ds1Perf
  (0-60, 1/4 mile, history), v105 Ds1Dyno (acceleration hp, air density) + `dyno_hp_per_gps` / `dyno_sae`, per-cylinder
  knock `knkv` in `/data`, `/act` (Actions vocabulary; ESC answers "not available"), new action `cockpitscreen`
  (touch pad / star key / pages). Ds1Web serves `/mnt/app/eso/oemunlocker/ds1ui.html` first, else the jar's page.
  Not ported: Track mode (v106/v107), v108 CockpitSource (needs the mib-cluster-map phone map), v104 cockpit presets /
  extra button combos, green-menu Feature enables (owner-only, K3341-only, M.I.B. based; FEC stays a separate card).
- **Jar:** `py -3 unit/build_jar.py` OK: 215 classes (was 198), all class version 46, no cluster-map strings,
  sha256 6d1c99a4...; `unit/out/OEMUnlocker.jar.json` rewritten; `unit/run_tests.py` ALL OK.
- **Customize Car in Setup MMI (the S6 way, v99+: line in Setup MMI, drive select key stock):** new
  `car/CarLookSetup.java` (Boot registers it when CUSTOMIZE_CAR=1 + CARLOOK_IN_SETUP=1): page with Paint / Brake
  calipers / Car angle lines, a choice list per group, Restart MMI (press twice, stock performePersReset.sh). Choices
  come from `conf/carlook_menu.conf`, made by the builder's new carlook recipe `menu` from the train's own stock
  content.kzb (KINDS.md, CONFIG_FORMATS 5b, test_payloads.test_carlook_menu); the car writes a choice in place, the
  uninstall restores the stock kzb. App mod `carlook_setup` (form: groups on/off), hw BUILT_UNTESTED (app fallback; the
  registry's mod.customize_car_setup is the OLD system's page).
- **App:** mods `ds1_units`, `cockpit_timers`, `carlook_setup` (mods.json, mods.js forms, project KINDS, configs.py,
  planner.py), action `cockpitscreen`, the DS1 app now also ships the page as a unit file (change "DS1 page (latest)",
  asset oemu-ds1ui.html = `unit/src/com/realslow7/oemunlocker/ds1/ds1ui.html`). Emulator: Setup MMI "Customize Car"
  line + pages from carlook_menu.conf, `cockpitscreen` action. check_card: base64 `data:` URIs in .html are not
  scanned for VIN-like strings (the page's pictures tripped it).
- **Checked:** throwaway S6/K3341 + RS7/K3663 exports with every new mod: build_card + check_card OK, virtual install
  OK, uninstall = stock (byte-identical); test profiles and exports deleted. Backups: `*.before_v109pub`.

## 2026-12-11 (later) Saved gauge / cockpit designs go onto the update card (user: yes)
- Supersedes the "left out" below: `planner.translate` turns a checked `gauge_design` into installer plan kind
  **`card_file`** (needs the DS1 app in the same update, else left out with that reason). New builder recipe
  (installer/PLAN_OPS.md section 14, schema `in_card_file`, `build_card.card_files`): plain files written to the CARD,
  never to the unit (no plan.txt op, no payload, not in plan-only / virtual-unit builds), LF line ends, only the paths
  the DS1 page reads, size limits (presets 6000, styles 4000), no path twice, no VIN-like text; README section
  "FILES FOR THE DS1 PAGE ON THIS CARD"; check_card checks them byte for byte.
- Read paths confirmed in unit/src Ds1Prefs + Ds1Files (same in work/customize/src): `<card>/DS1_presets/` on the card
  the DS1 logs go to (LOG_DIR, default /fs/sdb0) else the other slot; `/fs/sda0|sdb0/OEMUnlocker/gauge_styles/`. So the
  update card works left in either slot. OEMUnlocker/gauge_styles is written into the card's `oemunlocker/` folder
  (FAT is case-insensitive: same folder) - assumption, not checked on a car.
- Tests: installer/tests/test_card_files.py (6 tests: paths + LF + README + check_card, unit side = same ops as without,
  plan-only has none, check_card sees a missing / changed file, refusals, virtual + dash install / uninstall = stock and
  the card files stay); test_builder + test_e2e + test_canonical still pass (34). App: throwaway K3341 profile (DS1 +
  cockpit + design) -> /api/plan has card_file -> export: "25 payload file(s), 5 card file(s)", check_card OK, files at
  DS1_presets/... and oemunlocker/gauge_styles/..., virtual + dash install and uninstall of that card = stock; no DS1 app
  -> left out "needs the DS1 app"; profile + export deleted.
- Files (backups `.before_gaugecard`): installer/schema/plan.schema.json, installer/builder/build_card.py, check_card.py,
  installer/PLAN_OPS.md, app/lib/planner.py, app/web/js/cockpit/designer.js (texts); new installer/tests/test_card_files.py.
- BUILT_UNTESTED on a car. Same file already on the card (e.g. a cockpit.txt saved on the car) is replaced on export.

## 2026-12-11 Cockpit tab (website gauge + virtual cockpit designer) + emulator cockpit preview
- New tab **Cockpit** (pane `side-full`): the website designer `website/oemunlocker-gauges.liquid` in a same-origin iframe
  (`/cockpit_designer/designer.html`). Generated, never hand-copied: `py -3 tools/build_cockpit_designer.py` (Liquid tags
  stubbed as website/preview/build_preview.py does; community gallery + "Submit to gallery" removed, submit URL empty so
  the page makes no request; fails loudly if an anchor in the .liquid is gone). The server re-runs it when the .liquid
  (or the script) is newer than the output, so updating the website updates the app. It also writes
  `web/cockpit_designer/cockpit_render.js` = the designer's own cockpit renderer (port of Ds1CockpitArt.java) as a module.
- App hook in the generated page: `window.OEMG_APP` (design / options / files / cockpitText / load / reset).
  `web/js/cockpit/designer.js`: "Save to this car" = ONE change kind `gauge_design` (inputs.key `gauge-design`):
  inputs.design (designer_backup.json v2), options (preset slots, cockpit name, active), files [{path, text}] = exactly
  the designer's SD .zip files (DS1_presets/gauges_presetN.txt, custom_presetN.txt, cockpit_<name>.txt, cockpit.txt,
  OEMUnlocker/gauge_styles/<slug>.json), cockpit (layout text). Saved / unsaved state shown; Reload saved; Remove.
  Opening a car loads its saved design into the designer.
- Export: the card builder has NO recipe for these (they are card-root files the DS1 page reads from the logging SD card
  at runtime, not unit files; check_card would also flag their CRLF), so `planner.translate` leaves `gauge_design` out
  with that reason (Export shows "Left out ... use Cockpit tab > Download for SD card (.zip)"). `project.KINDS` += gauge_design.
  Badge shows the app default BUILT_UNTESTED ("no hardware record yet"). No unit-side format invented.
- Emulator tab: `web/js/cockpit/preview.js` in `#ck-host` under the MMI: "Virtual cockpit (cluster)" panel = the C7
  cluster display (usable-display mask between rev counter and speedometer) with the DS1 cockpit drawn by the designer
  renderer from /data (lib/ds1sim.py, "simulated data"), 5 fps, metric values converted back to the renderer's US ranges;
  reads /cockpit for the DS1 page's on/off + screen. Live only when the plan has the DS1 app AND Cockpit gauges; else a
  still picture with "Not on this car's update" and the reason. Layout = Cockpit tab's unsaved design, else the saved
  one, else the default. Hidden on the other tabs; emulator.js untouched.
- Files: new tools/build_cockpit_designer.py, web/js/cockpit/designer.js, web/js/cockpit/preview.js, generated
  web/cockpit_designer/*; small additive edits (backups `.before_cockpittab`): web/index.html, web/js/main.js, server.py,
  lib/planner.py, lib/project.py.
- Tested (Chrome, test server 8797, throwaway profile, deleted afterwards): tab loads, gallery/submit hidden, centre
  style/colour edit, save -> change stored with 5 files, plan skips it with the reason, Export lists it left out (count 2),
  emulator preview draws the saved layout live; reload restores it; no plan without DS1+cockpit -> labelled still;
  stale .liquid/script -> server rebuilds; 0 console errors.
- Left: a builder recipe for card-root files (installer team) if presets should ride on the update card; fonts (the
  designer uses Barlow from Google Fonts, falls back to Arial offline; the car uses Audi Type); preview draws only the
  "gauges" cockpit screen (not timers / dyno) and ignores COCKPIT_STYLE looks.

## 2026-12-11 Car models from the firmware + the car's own 3D car (GitHub issue #1)
Backups of every changed file: `<file>.before_models`.
- **Model list = the firmware's.** `lib/carmodels.py` (`GET /api/carmodels?train=`) reads the train's unit: content.kzb
  scenes `<variant>_CharismaView_Leftsided` / `_CarMenu_Leftsided` and their `LayouterCharisma*` nodes, lsd.jxe
  `CAR_MODEL_TYPE_C7_LIMO_AU571 / AVANT_AU572 / COUPE_AU573 / ALLROAD_AU572 / ALLROAD_AU576`, splashscreen
  StartupImageConfig.txt canims. Offered (all 3 trains, same content.kzb d927560f...): A6 sedan (AU571_PA), S6 sedan
  (AU571_S_PA), A6 hybrid (car-menu scene AU571_PA_Hybrid only; 3D = A6 sedan), A6 L + A6 L e-tron (startup canims
  only; 3D = A6 sedan), A6 Avant (AU572_Avant_PA), S6 Avant (AU572_S_PA), RS 6 Avant (AU572_RS6_Avant_PA), A6 allroad
  (AU572_Allroad_PA), A7 / S7 / RS 7 Sportback (AU573_*). Not offered: A3 (AU37x) and RS e-tron (AU914) constants are in
  lsd.jxe but content.kzb has no car for them. No model-name texts exist in lang_data (names come from scene names).
  The wizard shows each model's sources and its drive select modes under the select.
- **Profile:** new keys `variant` (catalogue id), `body_style`, `aux_heating`; `body` = generation C7 / C7.5 (own
  select, follows the year unless set by hand). Old profiles map model -> variant (A6 -> sedan, RS6 -> Avant).
  `model` stays the short name (A6, S6, RS6, A6 allroad, A6 hybrid, A6 L ...).
- **Editable after setup:** "Change car setup" (Emulator side pane) and a new "Edit" button per car in the car list
  open the full setup (MMI version, language, model/body, year, generation, Audi connect, options incl. aux heating).
  Saving re-codes and rebuilds the virtual unit and the emulator reloads. Top bar: "RS6 Avant 2017 (C7) · ER_AU57x_K3663".
- **Coding:** `firmware/tools/coding_from_profile.py` maps aux_heating -> ANP_AUXILARY_HEATING and hybrid models
  (hybrid / e-tron) -> ANP_HYBRID. `lib/coding.py`: model/year/generation are no longer part of the coding key (they
  have no stock screen effect, CODING_FORMAT.txt), so changing the model does not start a new ~8 min coding
  extraction; only a hybrid model passes model "hybrid". Note: the tool change makes every car re-extract its coded
  screens once. The emulator now loads the car's coding (`/vu/<car>/fw/coding.json`): equipment lines with
  hideText (Aux. heating/AC; Hybrid, Charge, e-tron statistics) hide when the car lacks them (was always shown).
- **3D car = the car's own variant from its own firmware (STATUS "Stubbed / next" 1 done).** `tools/export_car_scene.py`
  (ours, adapted from sandbox/tools/export_scene.py + build_carmenu.py without the ClusterMap tables) exports
  `<variant>_CharismaView_Leftsided` + its car-menu cameras from the car's VIRTUAL unit content.kzb (stock file if the
  virtual unit is not ready) to `cache/car/<kzb sha256[:16]>/<variant>/` (scene.json, geometry.bin, carmenu.json;
  tex/ shared), ~1 s, 3-4 MB per model, newest 6 kzb folders kept. Served at `/car/<VIN>/[v_<tag>/]<file>` +
  `info.json`. car_render.js loads from there (setSource), pass names Car57x generic, no S/RS camera shift; car_panel.js
  shows "3D car from this firmware's content.kzb: <scene>"; a missing export shows a clear message instead of
  "scene.json HTTP 404". The `/sb/` route is REMOVED from server.py (nothing reads the old sandbox now). Exterior trim:
  only RS 7 (the RS 6 has its own AU572_RS6_PA_Matt, no recipe). Paint sites already covered all 9 variants' paint.
- **Drive select (CAR key)** already opened Audi drive select (charismaMain3D) over the 3D car; it now shows the chosen
  model's car and the modes of that model's 3D scene layouter: A6 allroad = allroad, efficiency, comfort, auto,
  dynamic, individual (LayouterCharisma6Allroad -> charisma6_MIBHigh3D.wlc); every other C7 = the 5 standard modes.
  The firmware has NO offroad mode in the allroad scene (offroad only in the generic 7 / 6NoAllroad layouters of the
  S/RS scenes, chosen at run time by the car's CharismaViewOptions), so offroad is not shown.
- **Tested** (headless Chrome over CDP, test server 8798, throwaway profiles deleted after, sandbox route gone):
  ER K3663 A6 allroad 2014: top bar, car panel ("AU572_Allroad_PA_CharismaView_Leftsided"), CAR key -> drive select
  with the allroad car + 6 modes incl. allroad; "Change car setup" -> RS 6 Avant 2017 + aux heating: profile saved,
  emulator reloads, RS 6 Avant car + 5 modes, coding.json ANP_AUXILARY_HEATING=1; new car via wizard on K3341
  (A6 allroad 2016 -> C7.5 from the year), knob to Allroad + press; A6 hybrid -> coding ANP_HYBRID=1, A6-sedan 3D car
  with note. All 12 variants export. 0 JS errors; only console lines = the known 404s of /vu/<car>/cfg/*.conf on a
  stock unit. `node tools/check_install_gates.mjs` 44/44. (check_startup_model.mjs needs an input file from its
  Python test; not touched.)
- **Public release:** `OEMUnlocker_release/app` still has the /sb/ car renderer (issue #1). The fix = copy
  app/lib/carmodels.py, app/tools/export_car_scene.py, app/web/js/car/car_render.js + car_panel.js, the server.py
  /car/ + /api/carmodels routes (release server.py differs: merge by hand), app/lib/project.py, app/lib/coding.py,
  app/lib/vu.py (coding.json), app/web/js/wizard.js + main.js, app/web/js/emu/emulator.js + fw_mmi.js,
  firmware/tools/coding_from_profile.py. Needs numpy + Pillow (already in requirements.txt). Not copied, not pushed.

## 2026-12-11 Emulator: latest DS1 page (v109) + US / ER install check
Backups of every changed file: `<file>.before_v109emu`.
- DS1 page in the emulator = the LATEST page: `lib/ds1sim.py` serves `work/customize/page_v109/ds1ui.html` (read fresh on
  every request, so the other agent's edits show live; fallback `unit/src/.../ds1/ds1ui.html` if missing; that unit copy,
  which the public builder ships, is NOT changed). `GET /ds1/info` says which file is served; the emulator tag reads
  "Latest DS1 page (v109) · simulated data". `/font/audi.ttf`, `/font/audib.ttf` = the extracted firmware's own Audi
  fonts (as Ds1Web serves the unit's; were 404 before).
- Simulated data follow the v109 contract (`work/customize/UNITS_CONTRACT.md`, Ds1Web / Ds1Perf / Ds1Dyno / Ds1Cockpit):
  `knkv` (8 cylinders, mostly 0, cyl 3 + 6 knock more often during the pull, down to about -5 deg; `knk` = mean,
  `knkw` = worst, `knkc` = its cylinder, as Ds1Live.knock()); `/units` (+ `?set=metric|us`, "bad units"), `/data`
  `metric` follows it and its values are converted where Ds1Web.data() converts them (bar/psi, C/F, km/h/mph, kW/hp,
  Nm/lb-ft, L/gal); `/prefs` always has units / launch_hud / cockpit_screen and setting them acts at once; `/perf`
  (metric, auto, launchHud, cur, launch, results with name/shown/trapKmh, best, tests[] per units set + 60 ft,
  speedUnit/trapUnit; arm/disarm/clear/clearhist/save); `/dyno` (two simulated runs with pts [rpm, hp, lb-ft, psi],
  tqUnit, metric, dispPowerUnit/dispTorqueUnit, kwPerHp, nmPerLbft; best/arm/clear/delete); `/cockpit` (avail, on,
  screen, screens [gauges, timers, dyno], launchHud, launchActive, metric; `?screen=`, `?launch_hud=`, do=styles /
  style / presets / preset / custstate / cust / use / list); `/act` answered ok. Every answer `sim: true`.
- Checked in headless Chrome (test server 8795, stopped after): `/ds1/` direct: gauges, US -> metric switch (/data
  metric true, values converted), Timers in both units (0-100 km/h / 201 m / 402 m vs 0-60 mph / 1/8 / 1/4 mile),
  Dyno (hp/lb-ft and kW/Nm), Settings + cockpit screen next (gauges -> timers), 8-cylinder knock gauge with knocking
  cylinders: 0 console errors. Emulator (ER test car): DS1 tile opens the v109 page with the tag; only console lines =
  404 of `/vu/<car>/cfg/pages.json` (no own pages in that plan; was already so, not a JS error).
- Install check (US / ER) panel: Emulator tab, under the "On this screen" chips (`web/js/emu/install_check.js`,
  collapsible). For the car's train: the unit's reported train (K3663 = `<train>_1`, others plain; editable), unit MU
  (from the profile, editable / empty = not readable), the green-menu package.conf (per-train = the fix, the old generic
  `MHI2_US_AU57x_K3341_MU1426`, or custom). Shows 1) per-car plan card: check_tools (no rmdir; "before the fix:
  REFUSED: missing tools: rmdir"), install.sh train check (awk rule: case-insensitive, equal or card train + "_<rev>"),
  the log the car writes (REFUSED: card is for ..., OEMU_INSTALL_REFUSED), and in red: no launch hook (libgal_hook.so
  LD_PRELOAD) -> OEMU_INSTALL_OK but nothing runs; 2) green-menu package: enable_hook.sh gate (substring of "Current
  train" + optional _MU), its exact ERROR / "Package for ..." text, and the route that starts the runtime, car-tested
  US K3341 (owner 2016 RS7, v109) + ER K3663 (2017 RS7, 2026-12-09).
- Self-test `node app/tools/check_install_gates.mjs`: 44/44 pass - JS ports vs expected texts (K3663_1 ok, K36630 /
  K3664 refused, K3341 vs K3663 refused with the exact text, MU gate, no-rmdir tools), the install.sh awk rule run in
  real awk, and the enable_hook.sh gate block (cut read-only from SD_READY/OEMUnlocker_K3663_WORKING_REF) run in bash
  on 9 cases == the JS port. Note shown by the test: the green-menu gate is a substring match, so a K36630 unit would
  pass it (install.sh refuses it).
- About: "What's new (v109)" + "US / ER install fixes" sections.
- shared/hardware_status.json: no item for the train check / K3663 install (generated by audit/tools/gen_truth.py with
  an items_sha256), so it was not changed; the confirmed ER result is in the Install check panel and About only.

## Startup animation editor (2026-12-08)
- 2026-12-12: cards with a startup change now also write the boot copy the car really plays (/mnt/persist/var/splash.canim, installer op BOOTSPLASH, installer/PLAN_OPS.md section 15); before this the new animation showed only after a startup-screen coding change. Builder refuses animations the car's player cannot play (more than 64 sprites incl. video frames, 64 easing curves, pixels 16 MB+); limits.pixel_bytes is now 16 MB. The emulator's virtual unit seeds the boot copy from the model's stock animation. NOT car-tested.
- Tab "Startup" (`web/js/startup/editor.js` + `model.js`): start from any stock animation of the car's train (kept
  exactly: every stock layer is editable / hideable) or black; add Photo, Vector (SVG, drawn to PNG; "re-draw at this
  size"), Text (MMI fonts of the car's own firmware), Video (cut into PNG frames in the browser: from / length / fps /
  width, memory estimate). Stage: drag move, corner resize (Shift = keep shape), rotate handle, snap to centre, arrows
  nudge. Timeline: per-layer keys, expandable position/size/rotation/opacity rows, drag keys to retime, Del removes,
  ruler scrub, Ctrl+wheel zoom. Keyframe-at-playhead or move-all-keys mode, eases, fade in/out, undo/redo, autosave
  (one change, kind startup, key "startup"). "Card preview" = `/api/startup/compile` with the builder's own code;
  plays those bytes.
- Export: the full update includes it when checked; "Export startup only" = `/api/export {only:"startup"}` ->
  `export.addon_plan`: plan with only the startup change, options.addon = "startup", no green menu / migration:
  installs on top of the car and keeps every other OEMUnlocker change (installer PLAN_OPS.md section 13).
- Tested: installer/tests/test_startup.py; JS model == Python model (tools/check_startup_model.mjs, diff 0); Chrome
  on test server 8791 (copy of a profile): load, drag -> key, text, SVG, 10-frame video, card preview of all.
  NOT on a car: hw status mod.startup_screen = BUILT_UNTESTED.

## Done
- Shell: launcher, stdlib server, splash + About with credit, tabs Emulator / Edit / Available mods / Export /
  Patchers / About, footer lists stubbed dependencies.
- Wizard + profiles (`profiles/<VIN>.json`, oemu.profile/1): MMI version (3G+ and A8/S8 listed "coming later"), VIN
  optional (decoded year/model; never locked to, never in a package), model, year -> body, Audi connect, smartphone
  interface, HUD, heated wheel, air suspension, optional DS1 + its Wi-Fi SSID/password (section 8: only onto that
  user's own exported card; Export warns). Edit/delete existing cars (delete also removes the car's pictures).
- Change model -> plan: `lib/planner.py` translates checked app changes into the installer's oemu.plan/1
  (text edits with `expect` = stock text, pictures -> unit image paths, carlook recipes, runtime config files +
  jar). Checksum via installer/lib/oemuplan.py; `oemuplan.verify_plan` passes. Changes that cannot be planned
  (FEC = separate M.I.B. card, no recipe, unknown text id) are left out of BOTH plan and
  preview, with the reason in Export.
- Virtual unit (`lib/vu.py`) = the REAL pipeline, no overlay: planner plan -> `installer/builder/build_card.py`
  (full card without the owner's DS1 Wi-Fi) -> `virtual_install.make_virtual_unit` (plan targets copied from
  firmware/<TRAIN>/unit, the extraction's other inputs hard-linked) -> `virtual_install.py install` ->
  `extract_emulator_data.py` (seeded from the stock run: unchanged parts skipped) -> `tools/make_hmi_side.py`.
  Cached in cache/vu/<TRAIN>/<checksum[:20]>_<coding>/ (6 newest per train; ~40 s per new plan on K3341). While it
  runs or if a step fails the emulator shows the STOCK unit, labelled, with the tool outputs (`/api/vu` result).
  Each job: private `<dir>.part-<pid>-<rand>` + `<dir>.lock` (O_EXCL; freed when its owner process is gone or after
  2 h): tested with two processes on one K3663 car (one extraction, one virtual unit, de_DE text edit shown).
- Stock per train: cache/emu/<TRAIN>/fw (extraction), /hmi (`tools/make_hmi_side.py`: MENU layouts from the
  unit's WizardLayoutConfigurations, wizard icons from its content.kzb, hard keys from its lsd.jxe SMEvent*
  constants), /c_<h>/fw (car coding). No sandbox data in the emulator any more.
- Per-car coding (`lib/coding.py`) = `firmware/tools/coding_from_profile.py` on the car facts only (no VIN);
  cache/coding/<h>.json shared by cars with the same facts.
- Export (`lib/export.py`): `build_card.py plan.json --out card --profile car.json [--ds1-ssid S --ds1-password -]`
  (password via stdin) then `check_card.py card [--vin]`; both outputs shown in Export + export_log.txt (outside
  the card); signed logo in card/oemunlocker/logo.png. Test export (S7 K3341: text, paint, touch pad, DS1 + Wi-Fi,
  jar) -> check_card "card OK"; Wi-Fi only in conf/ds1.conf; test outputs deleted.
- Planner: jar change = `{}` (builder default unit/out/OEMUnlocker.jar -> /mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar),
  left out with the reason when the jar is missing or its .json does not match; config targets
  /mnt/app/eso/oemunlocker/conf/; changes the builder would refuse (registry status) are left out first; paint ->
  builder `paint` {rgb}; MENU-icon pictures -> `kzb_png` {name = kzb path}; rim finish / trim left out (no builder
  recipe). DS1 SSID/password never in the plan.
- API: vin-required endpoints return 400 without vin (`/api/mods` was 500).
- MMI language (wizard): list from the train's lang_data.zip (K3663: 17); texts served in that language, text edits
  carry the language and their stock `expect` in it.
- Hardware status (`lib/hw.py`): shared/hardware_status.json (audit registry) with per-car resolution (RS7/S6/S7
  evidence) and profile-driven issues: heated wheel -> issue.star_heated_wheel, DS1 button -> mod.launch_button,
  MENU tile without Audi connect, touch pad popup BROKEN_ON_CAR. Badges + red issue boxes in Mods, Export, emulator.
- Emulator (web/js/emu/): fw_mmi port reading only /vu/, MENU wizard by profile coding, controls (knob, joystick,
  corner keys, hard keys, touch pad, star press/hold), reload-in-place on every save, config-driven runtime features,
  car-truth rules (popup drawn struck-through + flagged, no ESC text, no DS1 tile without Audi connect).
- Edit mode (web/js/emu/edit.js): text (firmware text ids), picture (fitted to original size), add page / lines on
  our pages, "add a button" on stock screens shown not possible with reason, not-editable areas greyed with reason.
- Car editor (web/js/car/): own WebGL renderer of the STOCK kzb car (no three.js, no RS7/SF10 defaults); Paint,
  Rim finish, Trim (RS) as byte recipes on content.kzb (`paint`, `rim_finish`, `trim`: params target, stock_sha256,
  sets[{off, old, new}]); others not editable with reason; `window.__oemuCar` canvas for the emulator.
- Available mods, FEC (patchers/FEC.json Audi C7 offer per train + prerequisite), Patchers page (CATALOG.json +
  LICENSES/index.json, M.I.B. linked not bundled, licence texts viewable).
- Watermark: header in every source file; MARK in plan checksum, config magic line, char-code checks; LSB copy in
  web/img/logo*.png and each package's oemunlocker/logo.png (`lib/mark.py`).

## Stubbed / next
1. (done 2026-12-11) Car panel renders the car's own variant from the virtual unit's content.kzb (/car/<VIN>/).
   Its preview still applies the carlook byte sets itself on top; the card's paint is the builder's recipe.
2. Rim finish / trim choices are left out (builder has no recipe). Startup screen and FEC stay out of the card.
3. Not emulated: guarded transitions (named entry states used), live data (except the DS1 page's SIMULATED values).
4. hardkeys.json from make_hmi_side has 33 HK_/SK_ ids (SMEvent* classes); the old sandbox file had 90 (others came
   from other classes); every key the emulator uses is present.

## Emulator look pass (2026-12-05, from the user's car photos)
Done (compare: `previews/compare_photo_vs_emulator.png`; before_*.png / after_*.png in `previews/`):
- Background black on every 2D screen (was a blue gradient). MENU = black + the unit's ring picture 8243, the lit ring
  segment under the focused tile (8242's ellipse, width from the wlc), the wizard's own focus box 8229-8231 + notch 8235.
- Framed screens (BorderWidgetD4): white frame with the tab under the active top key (Setup MMI family = "Setup MMI"
  tab, top right), title centred at the top, "crumb <8117> title" heading + line 8118, list from the MenuWidget rect
  (79,73 main / 79,123 sub-pages), focus = white rounded box with glow, curved scroll line 8094-8097 at the left.
  Settings screens show their "Time" key (skNWLabel) as on the car.
- CAR key = Audi drive select over the 3D car (CarScreenBag9.charismaMain3D): modes at the unit's
  charisma<N>_MIBHigh3D.wlc positions (offroad/allroad only on allroad models), active mode lit on the ring (wlc
  highlight angle; touch pad / star actions move it), knob focus in the red wizard box, red title + red key lines,
  Owner's man. / Car systems / Set individual keys (firmware texts, so "Set RS Mode" with the rename).
- Status bar: clock with small AM/PM, BT / signal / SIM marks; "REC" when the logging toggle is on.
- DS1 app: launch key labelled "DS1" (Ds1Menu.LAUNCH_LABEL; button mode, flagged red: mod.launch_button BROKEN_ON_CAR)
  or the "Dyno Spectrum" MENU tile in the Audi connect slot (app mode, unit's own icon); Setup MMI gets "Dyno Spectrum"
  and "Wi-Fi" lines (Ds1Setup). Opening it shows the REAL page (`/ds1/` = unit/src/.../ds1/ds1ui.html) full screen in an
  iframe; its requests (/data /prefs /preset /log /map /codes /wifi /cockpit ...) are answered by `lib/ds1sim.py` with
  SIMULATED values (marked "simulated data" above the screen; flash/dyno/ops jobs answered idle). Corner keys = the
  page's four screens, BACK = up one level, touch pad = cursor, MENU leaves. Unchecking DS1 removes key, tile, lines and
  closes the page.
- New data file: hmi/wizard_layouts.json (all .wlc of the unit; make_hmi_side.py writes it, vu.get makes it on the fly
  for older caches).

Mod toggles checked in the emulator: touch pad 1-6 (actions run; drive mode shown on drive select; popup drawn
struck-through = car truth), star press/hold (same), text edits (shown), own pages + lines (shown in the stock look),
RS Mode name (drive select + Set RS Mode), DS1 (above). Paint/carlook = the car panel's preview on the shared 3D car
(not re-verified in this pass).
Cannot be shown: cockpit gauges (virtual cockpit not emulated), startup screen (SANDBOX_ONLY, not on the card), FEC
(separate patcher card), DS1 Wi-Fi join / live values (need the DS1; page values simulated), rim finish / trim (no
builder recipe).
Still differs from the car: Car systems list shows lines the RS7 hides (Charge, e-tron statistics, Aux. heating: no
per-car coding source); MENU ring a little brighter than on the photos; frame/tab geometry is drawn (the 9-slice
pieces 8010-8045 are not assembled); status bar icons are generic; 3D car paint = stock kzb (the user's black RS7
paint only with a paint change).

## 2026-12-06 (user's car facts, round 2)
- Statuses: DS1 app + MENU tile VERIFIED_ON_CAR (also without Audi connect); only the MENU label POSITIONS on
  no-connect cars are BROKEN_ON_CAR, with the card's .wlc twin fix BUILT_UNTESTED (shown as "fix: untested" on the
  issue, never lowering the DS1 app). Star button VERIFIED; heated-wheel button + teach BUILT_UNTESTED; touch pad
  fields + popup VERIFIED (popup drawn normally, the struck-through drawing is gone).
- Wizard: "Audi connect: Yes / No" (radio). No = the plan adds the MENU label-layout files for the DS1 tile
  automatically (planner.menu_tile_changes); Yes = skipped.
- Preview build progress: GET /api/vu/progress (step n of 5, elapsed, time left from cache/vu/<TRAIN>/timings.json,
  percent, error); progress bar above the emulator + indicator in the top bar, polled every second.
- Faster preview: vu._fast_fw makes the extraction output directly when lsd.jxe and lang_data.zip are unchanged
  (byte-identical to the tool's output, checked file by file). K3341 S7 plan: 56 s -> 13 s.
- Cockpit gauges in Export (no cockpit/READY gate): available with the DS1 app, badge BUILT_UNTESTED
  (registry `mod.cockpit_own_path`, hw.ALIAS cockpit), note "Built, not tested on a car yet. Needs the virtual cockpit
  with map in the cluster already coded; shows on the NAV/map tab." Planner adds `conf/cockpit.conf`
  (COCKPIT_GAUGES=1, COCKPIT_STYLE=stock, FPS=5) and a `font` change (cockpit_font.bin from the train's own fonts;
  left out with the reason if the fonts or Pillow are missing); cockpit without the DS1 app is left out with the
  reason. The old-system cards' gauges work on RS7/S6/S7 (`mod.cockpit_gauges` VERIFIED_ON_CAR, user 2026-12-06).
  Test: throwaway K3341 profile, export on -> check_card OK, conf+font+jar on the card, virtual install + uninstall =
  stock; export off -> none of them; profile and exports deleted.

## 2026-12-07 stale server fix (RS7 K3663 card)
- The launcher reused a server started before planner/configs changed ("server already running"), so the first RS7
  export missed conf/cockpit.conf and the cockpit font. `lib/codever.py` fingerprints the loaded code; the launcher
  stops a python server on 8777 that runs older code and starts a fresh one; `export.run` refuses while stale;
  /api/info returns `code` + `stale`; export_log.txt lists every plan change and the code fingerprint.
- `export.run(vin, label, note)`: label goes into the folder name (e.g. `_V2_`), note into the card README
  (builder `--card-note`).

## Contract questions
1. Installer: `virtual_install.py` refuses a `--plan-only` card ("no oemunlocker/sha256.awk"), so the preview
   installs the full card (no Wi-Fi). Fine for us; say if plan-only should be installable.
2. Unit: LAUNCH_MODE=app without Audi connect; exact "Touch pad & buttons" texts; popup texts.

## Needs approval
- none

## 2026-12-12 universal mods (every car, not only the profiles we worked on)
User: "regardless of the car selected all the mods should work the same ... it should be universal"; A-series cars get a
warning on the DS1 app (made for 4.0T cars running DS1 tunes), never a block.
- Cause found: a car whose coding was never applied waited ~9-11 min ("Applying this car's coding to the stock screens")
  on the STOCK screens, no DS logo / app / mods; and a failed preview (e.g. WinError 5 on the final rename) was never
  retried until the app restarted. The planner and mod list were already the same for every model.
- lib/vu.py (backup vu.py.before_universal): state() builds the preview on the train's default-coding screens while the
  car's own coding is applied (s["coding_pending"]), rebuilt with the coding when that is done; failed jobs retried after
  20 s (max 3); final tmp -> dir move retried (_move_into_place). Dry-run checked with jobs stubbed; needs an app restart.
- web/js/mods.js (backup mods.js.before_universal): DS1 app card shows the 4.0T warning for models matching /^A\d/.
- Still model-gated ON PURPOSE: RealSlow.7 body + SF10 (RS 7 Sportback mesh only, opt-in).

## 2026-12-12 statuses, launch route, Cluster screen, Edit the car
- User rule: untested on car = works on car unless the user reported a problem or it is being fixed. audit/tools/gen_truth.py
  USER_WORKS block (16 items -> VERIFIED_ON_CAR, incl. issue.menu_labels_shifted_no_connect = fixed); audit/ + shared/
  hardware_status.json regenerated (only those statuses changed); data/hw_fallback.json 12 kind/mod entries. Kept: every
  BROKEN_ON_CAR / NOT_POSSIBLE / SANDBOX_ONLY, cockpit own path, heated-wheel button + teach, auto-run, startup, 3G+.
- Install check: the "Launch hook missing" box was wrong. The plan card starts the runtime through LSDJAR (lsd.sh
  BOOTCLASSPATH + our copies of the stock activators, unit/DESIGN.md 3.1 A), not libgal_hook. Box + chip corrected; 44/44.
- One "Cluster screen" mod (data/mods.json) replaces Cockpit gauges + Cockpit timers: DS1 gauges / CarPlay-AA map / rear
  camera + "starts with". planner.expand_cluster_screen -> cockpit + cockpit_timers; cockpit.conf CLUSTER_SOURCES /
  CLUSTER_DEFAULT (unknown keys ignored by older runtimes). CarPlay + camera are listed as "being built" (not exported).
- Edit the car: new groups Brake calipers, Grille, Seats / steering wheel / interior, Brake discs (carlook_data.json,
  sites from the stock kzb), Steering wheel button picture (upload, kzb_png). Builder recipe "sets" (checked byte writes);
  the planner now also exports Rim finish and RS trim (they were skipped before). Still not editable: model swap and
  wheel model swap (scene links not mapped by us yet). Needs an app restart.

## 2026-12-12 Default mods
- `lib/project.py` DEFAULT_MODS: `carlook_setup` (Customize Car in Setup MMI) is added once to every MHI2 car's changes on load (`defaults` list in <car>.changes.json records it; save_changes keeps that list, so removing the mod sticks). Applied to all 5 saved profiles; throwaway-profile test: new car gets it, removal persists. Backup project.py.before_defaultmods.

## 2026-12-12 Customize Car: Car model, Rims, Rim finish (custmenu; NOT car-tested)
User: "customize car should have car model to select from, as well as rims, and rim finish".
- Setup MMI > Customize Car groups now (lib/planner.py carlook_menu_params(inp, variant, sf10); form toggles model / rims /
  rim_finish in web/js/mods.js, default on, so every saved profile gets them with its next export):
  - **Car model**: the 8 other C7 3D cars of content.kzb (A6 sedan, S6 sedan, A6 Avant, S6 Avant, RS 6 Avant, A6 allroad,
    A7 Sportback, S7 Sportback, RS 7 Sportback minus the car's own). Written: the 4-byte node reference of every
    Interior/Exterior/Reflection placeholder of the car's drive select (CharismaView L/R) and car menu (CarMenu L/R) scenes
    -> the model's geometry nodes, plus the model's template nodes' translation moved onto the car's wheel centres (only
    the A7 frame differs from the others: S7 into the A7 scenes = (-0.253, 0, 0.319), the old Car look table's value).
    The placeholder Transformations (Car angle) are not touched, so angle + model combine. NOT offered on the A6 allroad:
    its drive select scene carries its own copy of the body (no Exterior placeholder to point elsewhere).
  - **Rims**: A7, S7, RS 7, S6 (S6 sedan = S6 Avant vertex data), RS 6 (5 Y-spoke), A6 (10-spoke; A6 sedan / Avant /
    allroad wheels are one shape), 20-spoke (BBS style) = the e-tron energy-flow scene wheels; Stance SF10 only when the
    RS 7 opt-in stance_sf10 is in the plan (the planner strips it otherwise, the builder refuses it without the kzb_set).
    Written on every wheel node of the shown car AND of every Car model choice (so the wheels follow a swapped model):
    mesh reference + Transformation fitted per slot (centre, diameter; pairs / reflections per axis). Single-wheel
    designs on cars with one rear-pair node: rear node = left rear, reflection node = right rear (floor reflection of the
    wheels gone), as the owner's SF10. SF10 itself = the stance_sf10 json's RS 7 node bytes (other models keep theirs).
  - **Rim finish**: carlook_data.json rim_finish (Black, Gunmetal grey, Graphite, Bronze, Gold, Hyper silver, Red, Blue;
    SF10 Grey with SF10) as builder recipe "sets" (all 9 alloy materials).
  - Paint, Brake calipers, Car angle as before. Group order: Car model, Paint, Rims, Rim finish, Brake calipers, Car angle.
- Builder: installer/builder/payloads/_carscene.py (new, stdlib) + carlook.py recipes `model`, `rims`; menu groups may write
  different places per choice (union of places, stock bytes where a choice writes nothing); a named choice equal to the
  card's bytes is shown by name instead of "As exported"; identical rows once. KINDS.md / CONFIG_FORMATS 5b updated.
  Menu size: about 100 KB (RS 7 / A7 / A6), 45 KB on the allroad (limit 256 KB).
- Tests: installer/tests/test_custmenu.py (menu per variant on all 3 trains, every group pair x every choice + random full
  combinations under the runtime's refuse rule, all Factory = stock byte for byte; geometry of every design on every car;
  SF10 rules; real card -> check_card -> virtual install -> car writes a choice in every group -> uninstall = stock).
  Java: the real CarLookSetup.parse/readCurrent/write on the A7 menu and a stock kzb copy: every group written and back
  to Factory = stock. Throwaway RS 7 (+SF10) and A6 allroad profiles: export -> check_card OK, virtual install +
  uninstall = stock; profiles + exports deleted.
- Emulator: the Customize Car page shows the new groups (read from the virtual unit's carlook_menu.conf). Its 3D preview
  does NOT follow the choice: a model / wheel swap needs the other cars' meshes exported into the car view (export_car_scene
  exports only the shown scene) - not cheap, left out.
- Car panel NOT_EDITABLE: model swap / wheel swap now point to the on-car menu (not baked into the card from the panel).
- Finding: the "Car look Model header bytes" (owner car 405 = A7 vs 410 = RS 7, MODEL_HDRS 16399359 / 16418151) are the
  paint-material reference of a cluster of the /Mesh Data/AU573_RS7_PA_Exterior mesh (which *_PA_Paint material colours
  the body), not a model selector; the old Car look table pointed every body at one paint material that way.
- Note: Car angle (scope AU573) turns only the A7/S7/RS7 drive select scenes, so on A6/S6/RS6 cars it shows no change.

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
