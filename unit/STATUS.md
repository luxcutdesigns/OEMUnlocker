<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Unit runtime — STATUS

Updated: 2026-12-05 (end of session 1). Nothing has run on a car. Every unit feature is `BUILT_UNTESTED` on the new
runtime, whatever the old jar's status was.

## Done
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
  `DESIGN.md`, `CONFIG_FORMATS.md` v1.2, `tools/check_trains.py` → `notes/TRAIN_CHECK.md` (stock refs per train; the first full run was still going at the end of session 1, so check that file. The firmware team found the hooked classes unchanged on K3324, and K3663 identical except for additions).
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
