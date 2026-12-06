<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker unit runtime — design (v1, 2026-12-05)

Our own on-car Java, package `com.realslow7.oemunlocker`, in our own jar `OEMUnlocker.jar`. Zero mib-cluster-map code:
it hooks only STOCK firmware classes (evidence: `notes/STOCK_HOOKS.md`; replacement of every upstream item:
`INVENTORY.md`). Config formats: `CONFIG_FORMATS.md`.

## 1. Principles
1. **Stock first, minimal hooks.** We add to the stock HMI at a handful of documented points (section 3); everything
   else is stock code running unchanged. Every hook falls back to the stock behaviour on any problem.
2. **Never throw into stock code.** Every entry from stock code into ours is wrapped in `try { } catch (Throwable)`;
   a failing feature logs (when logs are on) and is skipped, the HMI carries on stock.
3. **Config drives behaviour.** The runtime only does what `conf/features.conf` turns on. No file = nothing
   (the jar loads, logs, and changes nothing). Same files, same meaning in the emulator.
4. **Reversible.** Everything we add on the unit lives in our jar and in `/mnt/app/eso/oemunlocker/`. The installer's
   uninstall puts back every stock file; our runtime never edits a stock file.
5. **Quiet.** No trace files unless `DEBUG_LOGS.txt` is on a card at HMI start (`core.Log`).
6. **No VIN lock, no licence check, no network calls** other than the DS1 link the user configured.

## 2. Files on the unit

| Path | Who writes | What |
|---|---|---|
| `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar` | installer (`PUT` + `LSDJAR`) | this runtime + the cockpit team's package (built as `unit/out/OEMUnlocker.jar`) |
| `/mnt/app/eso/oemunlocker/cockpit_font.bin` | installer (`PUT`) | the cockpit renderer's font |
| `/mnt/app/eso/oemunlocker/conf/*.conf`, `pages.json` | installer (`PUT`) | the plan's config (read only at run time) |
| `/mnt/app/eso/oemunlocker/state/*.conf` | runtime (`core.Files.writeUnit`, mount -uw/-ur around the write) | choices the user makes on the car |
| `/mnt/app/eso/hmi/lsd/lsd.sh` | installer (`LSDJAR`) | one added `BOOTCLASSPATH=...:/eso/hmi/lsd/jars/oemu_runtime.jar` line before the lsd.jxe line |
| `/mnt/app/eso/oemunlocker/conf/bundles.properties` | installer (`PUT`) | only with boot variant C (v2): our bundle list named by `-Dlsd.bundles` |
| `/tmp/oemunlocker-*.log` | runtime, only with `DEBUG_LOGS.txt` | trace logs (RAM) |

`/mnt/app/oemunlocker/` (no `eso`) is the INSTALLER's reserved state folder (backups); the runtime never touches it.

## 3. Hooks into the stock HMI

### 3.1 Boot entry
The stock HMI is an OSGi-style bundle set started from `/eso/hmi/lsd/bundles.properties` (`SMSystem=de.audi.tghu.system.sm.Activator`,
`HMISystem=…hmi.Activator`, `SMCar`, `HMICar`, `SMSettings`, `HMISettings`, …). Each app has a state-machine
activator (`AbstractSMMActivator`: builds `smmList` of generated `*SMM` table machines) and an HMI activator
(`AbstractHMIActivator`: `getScreenFactory()` returns the app's `*ScreenFactory`). We need code to run at three
points: after the System, Settings and Car state machines are built (to add our states/events) and when their screen
factories are made (to add our screens and texts).

`boot.*` classes are ours, one per bundle we touch: `SystemSm`, `SystemHmi`, `SettingsSm`, `SettingsHmi`, `CarSm`,
`CarHmi`. Each extends the stock activator, calls the stock code first (`super.init()`), then `Boot.<app>(smmList,
framework, bundleContext)`; HMI ones return our factory subclass (`hmi.SystemMenuFactory`, `hmi.SetupFactory`,
`hmi.CarFactory`, each `extends` the stock factory and overrides only what section 3.2-3.5 lists).

How the stock loader reaches them (decided by `notes/STOCK_HOOKS.md` evidence; see section 9 for the final pick):
- **A. Class shadowing (what LSDJAR gives today).** LSDJAR puts our jar BEFORE `lsd.jxe` on `-Xbootclasspath`, so a
  class of ours named exactly `de.audi.tghu.system.sm.Activator` is loaded instead of the stock one. Our shadow
  classes are complete re-implementations of the stock activators (decoded from rom.classes, a few dozen lines each,
  written by us) plus the one `Boot` call. No stock file changes beyond lsd.sh.
- **C. `-Dlsd.bundles` (v2).** The stock loader reads a bundle list from the file named by `-Dlsd.bundles` (the on-disk
  bundles.properties is otherwise unused). Our own copy of that list, with the six values pointing at our `boot.*`
  subclasses, plus one lsd.sh option line, means no stock class is shadowed. This needs a new installer op (section 9).

### 3.2 Setup MMI lines and pages (Settings app)
- **Lines** in the Setup MMI main list: `hmi.SetupFactory.createScreen(mainListScreen)` lets the stock factory build the
  screen, then adds our `SubmenuWidget` lines (registered in `hmi.SetupLines` by features: Wi-Fi, Touch pad &
  buttons, custom page entries) to the list widget named `menu`, just above the stock version line. Each line sends
  our own event id.
- **Page states**: `Boot.settings(smmList)` calls `hmi.Sm.addPage(smm, fromState, event, screen)` for every page: a new
  state cloned from a stock template Setup sub-page state (flags, superstate, history, triggers incl. BACK), entered
  by `event` from `fromState`, showing `screen`. Tables are the stock `AbstractSMM` lists (`stateFlagList`,
  `stateSuperstateList`, `stateDHSList`, `stateTriggerEventList`, `stateOutTransList`, `transFlagList`,
  `transTrgtStateList`, `transTrgtFlagList`, `transIncludeJumpEvent`, …) set through the stock setters.
- **Page screens**: `hmi.SetupFactory.createScreen(ourScreen)` = `hmi.Frame.build(templateScreen)`: the stock factory
  builds the template Setup sub-page; we retitle it and replace the lines of its `menu` widget with ours. So every
  page looks exactly like a stock Setup page (fonts, cursor, scroll bar, soft keys) with no geometry of our own.
- **Texts**: our lines show runtime strings. `hmi.Texts` hands out ids in a private range; our factories override
  `getText(int)` to return our strings for those ids and call `super.getText` otherwise.

### 3.3 MENU entry (System app)
Two launch modes for the DS1 app (`ds1.conf LAUNCH_MODE`), unchanged from v91+:
- `app` (default since 2026-12-06): the stock "Audi connect" tile is relabelled and its event replaced. Works on
  cars with Audi connect (user, 2026-12-06). The plan also puts our DS mark in System pictures 8702-8704 (shared with
  Audi connect). On cars WITHOUT Audi connect the tile shows and works, and the plan PUTs each with-online twin `.wlc`
  over its NoOnline `.wlc` so the labels sit on the 8-slot places; `Ds1Menu.aliasLayouts` then sees the files are
  identical and skips its old run-time alias (kept only for a unit without the card fix).
- `button`: a small bottom-left button added to the MENU screen by `hmi.SystemMenuFactory.createScreen`
  (stock widgets), sending our event (BROKEN_ON_CAR, mod.launch_button).
`Boot.system(smmList)` adds our event to the MENU state as a jump to the Car app's external state for the DS1 page
(`reqExtStateLabelList` / `extStateLabelList` of the stock tables).

### 3.4 Key, touch pad and wheel filter
`touch.Touch extends BaseJobFilter`, installed with the stock `EventDispatcherAdmin.addEventFilter` (the stock Car
app's `DrvSchoolProcessor` does the same) once the HMI service exists. It sees every key/touch event first; what it
does not handle goes on unchanged; any exception passes the event on. Fields 1-6 (43..48), star (50/51), swipes,
the DS1 page's knob/corner keys, hiding listed popups.

### 3.5 Popups
Audit (KNOWN_ISSUES): a new popup id is refused (`showPopup` returns 3), and borrowing stock popup 60087 draws
garbled. So in v1 `hmi.Popup` never makes up ids. The touch pad "`<n>. <what it did>`" popup and the DS1 warning
dialog stay off until a stock popup slot is verified on a car (STATUS "To do"). Hiding stock popups (`HIDE_POPUPS`)
works through the event filter and is unaffected.

### 3.5b Lessons from the car (audit) built into the design
- Never reuse a stock screen id (60171 crashed: NPE in Ds1Page line classes; "Tuning" was drawn over Vehicle settings).
  Our screens use only the free ranges in section 9.
- Heap: the S6 had 232 KB free while the DS1 page loaded. Features are created lazily, only when `features.conf`
  has them, and there are no big static buffers at class load.
- ESC is NOT_POSSIBLE: `rsfocus` only sets the drive profile (+ DS1 page).

### 3.6 Car app (Customize Car, DS1 page)
`hmi.CarFactory extends CarScreenFactory`: the DS1 page and Customize Car pages; `Boot.car(smmList)` adds their states
and exports the DS1 page as an external state for the MENU jump. Customize Car's "Car look" data came from upstream
(CarLook/CarLookLines) — see INVENTORY "Features at risk".

### 3.7 Reading config
`core.Conf` (magic line `7.wolslaeR`, KV), `core.Json` (pages.json), `core.Features`. Read once at boot; state files
are re-read after each write. Missing/invalid = defaults (CONFIG_FORMATS).

## 4. Package map
| Package | Classes | Role |
|---|---|---|
| `core` | Mark, Paths, Log, Conf, Json, Files, Features | no stock dependency; PC-testable |
| `boot` | Boot + six activators | entry points (3.1) |
| `hmi` | Sm, Texts, Frame, SetupLines, SetupFactory, SystemMenuFactory, CarFactory, Popup | the only code that touches stock HMI internals |
| `touch` | Touch, TouchSetup | 3.4 + Setup MMI > Touch pad & buttons |
| `ds1` | Ds1*, Ds1Cockpit (driver of the cockpit package) | Dyno Spectrum app |
| `car` | CustomizeCar, CustomizePage | Customize Car |
| `data` | Speed, DriveMode | our listeners on stock DSI services |
| `pages` | Model, Engine, Actions | custom pages (section 6) |
| `cockpit` | (cockpit team) CockpitArt, CockpitData, output.CockpitOutput … | picture on the virtual cockpit |

## 5. Startup order
1. SMSystem init → stock tables → `Boot.system`: MENU event jump.
2. SMSettings init → `Boot.settings`: page states for Wi-Fi, Touch pad & buttons, custom pages (ids from `pages.Engine`).
3. SMCar init → `Boot.car`: DS1 page state, Customize Car states; starts `Touch` filter and the DS1 link (threads,
   low priority, each feature only if `features.conf` has it).
4. HMI activators → our factories; screens are built lazily by the stock HMI when first shown.
`Boot` makes the `pages.Model` once (first caller) so the Settings tables and the Settings factory agree on ids.

## 6. Generic custom pages engine
Input: `conf/pages.json` (CONFIG_FORMATS section 6), only with `PAGES=1`.
1. `pages.Model.build(json, env)` checks the file exactly as the spec says (pure logic, PC-tested in
   `test/PagesModelTest.java`; the emulator implements the same rules) and gives pages in build order.
2. Ids: page `i` (build order) gets screen `PAGE_SCREEN_BASE + i` and enter event `PAGE_EVENT_BASE + i`; a `choice`
   item's option list is one extra screen/event per choice item (`CHOICE_*_BASE + n`). Bases sit in the free range of
   STOCK_HOOKS.md. Nothing outside the runtime depends on them.
3. States (`Boot.settings`): entries' pages are entered from the Setup MMI main state; child pages from their parent
   page's state (`hmi.Sm.addPage(smm, parentState, event, screen)`); BACK returns to the parent (cloned template
   behaviour). Option-list states are children of their page.
4. Screens (`hmi.SetupFactory.createScreen`): `hmi.Frame.build(template)`, title = page title, one stock line per item:
   `page` = SubmenuWidget with the stock "more" bitmaps and the child's enter event; `action`/`toggle`/`choice` =
   SubmenuWidget with plain bitmaps and the item's own event (`ITEM_EVENT_BASE + n`, handled by
   `pages.Engine.onEvent`); `info` = disabled SubmenuWidget.
5. Item events: `pages.Actions.run(name)` — the same code the touch pad and star key use (`touch.Touch` actions),
   so an action behaves identically from every trigger. `toggle`/`choice` write `state/pages.conf` or
   `state/touchpad.conf` (`Files.writeUnit`) and update the line text through `hmi.Texts.set` + a redraw.
6. Entry lines go to `hmi.SetupLines` after our own lines, in entry order.
Emulator contract: render the same tree with the stock Setup MMI look; action items show their effect only where the
emulator can (drive mode name, toggles), everything carries the pages engine's hw_status (`BUILT_UNTESTED` until a car
log shows it).

## 7. Interface with the cockpit team
The cockpit team owns `com.realslow7.oemunlocker.cockpit` (sources `oemunlocker/cockpit/src`, compiled into OUR jar by
`build_jar.py`; their stubs are merged, ours win on duplicates). Agreed calls (their `output/CockpitOutput.java`):
```
CockpitArt art = CockpitArt.load();             // renderer, 800x480, styles
CockpitOutput out = new DisplayableOutput(bundleContext, config, log);
out.start();                                     // once, non-blocking
art.draw(data, now); out.frame(art.px, CockpitArt.W, CockpitArt.H);   // our thread, cockpit.conf FPS
out.state(); out.stop();                         // stop gives the cluster window back
```
`data` is our `ds1.Ds1Cockpit` implementing their `CockpitData` (DS1 readings, metric flag, live flag, alert line,
drive-mode name from `data.DriveMode`). Their `CockpitOutput.Log` is given a sink that forwards to `core.Log`
channel `cockpit` (nothing written unless logs are on). Anything else they need from the runtime: ask in their STATUS.

## 8. Interface with the installer team
- Jar: `PUT payload/... /mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar 644 <size>` + `LSDJAR /mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar` (installer final, ARCHITECTURE 8).
- Cockpit font: `PUT` to `/mnt/app/eso/oemunlocker/cockpit_font.bin` (`core.Paths.COCKPIT_FONT`).
- Config: `PUT` each file of CONFIG_FORMATS into `/mnt/app/eso/oemunlocker/conf/`.
- Uninstall: the runtime's `state/` files are not in the installer's backup index. Contract question (STATUS.md):
  uninstall must also remove `/mnt/app/eso/oemunlocker/state/` (and the folder) so nothing of ours is left.

## 9. Decisions and evidence (from notes/STOCK_HOOKS.md, K3341 rom.classes)

| Decision | Evidence |
|---|---|
| **v1 boot = variant A (shadow activators)**, because LSDJAR (PLAN_OPS.md) already puts our jar before lsd.jxe and the v101 jar used the same mechanism on the car. `build_jar.py` allows exactly the six `de/audi/tghu/{system,settings,car}/{sm,hmi}/Activator` names outside our package. | v101 jar on car; PLAN_OPS LSDJAR |
| `bundles.properties` on disk is NOT read by the stock HMI: `LSD.initBundleRegistry` (pc 0-46) reads the file named by `-Dlsd.bundles` only; without it, it uses the built-in `LSDPropertiesGenerated` list. If the file is missing or unreadable it falls back (pc 51-85). So variant B as first written is replaced by **variant C**: an lsd.sh line `-Dlsd.bundles=/eso/oemunlocker/conf/bundles.properties` + our `boot.*` subclasses. That needs an installer op (contract question). Planned for v2, with no stock class shadowed. | LSD.initBundleRegistry; BundleInfo.start pc 7-22 = `Class.forName` on the boot loader |
| Stock activators and screen factories are public and not final. `init()` is public, `getScreenFactory()` protected, `smmList/framework/bundleContext/reqActionProxies` protected, HMI `instance` private. Subclassing works (variant C). | STOCK_HOOKS §1-3 |
| Setup MMI main list = screen 110024, state 110055, widget `MenuWidgetD4 "menu"`, version line label 110281 / event 60152 | STOCK_HOOKS §4 |
| Page template = "Units of measurement": event 60098 → trans 110137 → superstate 110058 → state 110022 → screen 110032. BACK = event 121. New states from 110243, transitions from 110529. New states never get history flag 16. | STOCK_HOOKS §4 |
| MENU = System screen 1 (`mainGroupsWizard`), state 34. Audi connect tile `ButtonWidget3D "online"` (text 23, event 1467). Cross-app jump pattern: event 132 → trans 51 (flag 1) → target −34 → `reqExtStateLabelList[34]` = `SETUP_MMI_COMP` | STOCK_HOOKS §5 |
| Our ids: Settings events 119000-119499 (pages engine from 119200), screens 119500-119799 (pages from 119600), texts 119800-119999; Car 68900-68999. None of these occur as a constant in rom.classes. Screens stay in Settings/Car, because `getScreen` enforces the module range and no free System screen range is proven. | STOCK_HOOKS §5, §7 |
| Texts: `getText(id)` past the module's string count returns "" (Settings has 822), so the factory override for 119800-119999 is safe. `LabelWidget.setText(String)` exists for runtime strings. | STOCK_HOOKS §7 |
| There is no stock "Car look" page. The old one was upstream's own screen 119905. Drive select = screen 60138, state 60172. | STOCK_HOOKS §9 |

UNVERIFIED (from the notes): meaning of transition target flags 8/16; the Autostart route; the if/else nesting inside
stock SM `init()`. Variant A re-implements init exactly as decoded, so a decode mistake there is the main risk. Diff
our activators against the decode before the first car test.
