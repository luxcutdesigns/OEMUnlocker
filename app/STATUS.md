<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# App team — STATUS (2026-12-05)

Launch: double-click `app/OEMUnlocker.pyw` (port 8777, Edge/Chrome app window) or `py -3 app/server.py [port]`.
Verified in Chrome (port 8781/8791/8792 test servers): all tabs load, no console errors, emulator draws MENU from the
stock K3341 unit extraction, Export unchecking removes a change from the preview.
Round 3 (port 8793): test car opened, emulator = "this plan installed on a virtual MHI2_US_AU57x_K3341 unit", no
console errors.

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
  (startup = SANDBOX_ONLY, FEC = separate M.I.B. card, no recipe, unknown text id) are left out of BOTH plan and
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
1. Car panel (web/js/car/) still reads the OLD SANDBOX through `/sb/` (the only remaining users; route limited to
   them): `/sb/data/` (stock 3D car export of content.kzb) and `/sb/hmi/carmenu.json`. Its 3D preview applies its
   own byte sets; the card's paint is the builder's recipe (rgb/255, ambient 15 %), rounded slightly differently.
   Next: render from the virtual unit's content.kzb.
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

## Contract questions
1. Installer: `virtual_install.py` refuses a `--plan-only` card ("no oemunlocker/sha256.awk"), so the preview
   installs the full card (no Wi-Fi). Fine for us; say if plan-only should be installable.
2. Unit: LAUNCH_MODE=app without Audi connect; exact "Touch pad & buttons" texts; popup texts.

## Needs approval
- none
