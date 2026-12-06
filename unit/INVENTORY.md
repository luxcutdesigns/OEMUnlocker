<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Unit runtime: upstream dependency inventory (clean-room)

Scope: everything our own Java (`work/customize/src/**`: Ds1*, Touch, TouchSetup, CustomizeCar, CustomizePage,
CarFactory, Features, Log, car/{sm,hmi}/Activator) uses from the upstream `local.clustermap.settings` classes, the
patched upstream activators, and the upstream files / events / install-time behaviours our features rely on.
Source of truth for "what ships": `SD_READY/OEMUnlocker_s6_v101/OEMUnlocker/OEMUnlocker.jar` (read only).
Upstream classes were read (jclass.py) ONLY to learn which STOCK classes, ids and events they touch. Nothing below is
their code; every description is behaviour + stock touch points. Line numbers refer to `work/customize/src/...`
(prefix `L/` = `local/clustermap/settings/`).

Planned packages (all `com.realslow7.oemunlocker.*`): `boot` (SystemSm, SystemHmi, CarSm, CarHmi, SettingsSm,
SettingsHmi), `hmi` (Sm, Texts, Frame, SetupFactory, MenuFactory, CarFactory), `core` (Log, Features, Conf, Prefs),
`data` (Speed, DriveMode), `pages.*`.

Id ranges in use (stock-observed facts; ours keep them unless noted): Settings module base 110000, Car module base
60000 (screens 6xxxx), System base 10000. Our text ids are allocated from 119910 upward and must stay unique across
the Car, Settings and System factories.

## A. Boot / activator hooks

| # | Upstream item | Who uses it (our file:line) / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| A1 | `de/audi/tghu/system/sm/Activator.init` (upstream-replaced stock activator) | Ds1Menu.java:525 `installSystem` (DS1 MENU entry, star-key RS Focus) — wired by build-time patch (A7) | Same as stock System SM activator: builds `SystemSMM` "main" (+ `JointUseSystemSMM`/`JointUseDummySMM` for front-passenger / rear / joint), sets `reqActionProxies = SystemSMMActions.REQUIRED_ACTION_PROXY_MODULE_IDS`; then runs upstream `MenuState.install(smmList)`; our patch appends `Ds1Menu.installSystem(smmList)` | own code: `boot.SystemSm` (re-implemented stock init from `rom.classes`, then our `hmi.Sm` patches) |
| A2 | `de/audi/tghu/system/hmi/Activator.getScreenFactory` | indirect: every System-screen hook (Ds1Menu.menu / menuCondition) | Stock System HMI activator (`AbstractHMIActivator(…,"System", variant.skin)`), but the factory comes from upstream `SetupPage.newMenuFactory` → upstream `MenuFactory` (falls back to stock `SystemScreenFactory`) | own code: `boot.SystemHmi` returning `hmi.MenuFactory` (falls back to stock `SystemScreenFactory`) |
| A3 | `de/audi/tghu/settings/sm/Activator.init` | CustomizeCar.java:397 `exportPage` → Ds1Setup.java:102 `installSettings` → TouchSetup.java:134 (Wi-Fi page, Touch pad page, Car look export) — wired by patch A8 | Stock Settings SM activator (`SettingsSMM` main/frontPassenger/rear, `SettingsSMMActions` proxies), then upstream `SetupState.install`, our `CustomizeCar.exportPage`, upstream `DriveSelect.start`, `Speed.start`, `KomoWatch.start` | own code: `boot.SettingsSm` (stock init + `hmi.Sm.addPage` for our pages; starts `data.DriveMode` only if a feature needs it) |
| A4 | `de/audi/tghu/settings/hmi/Activator.getScreenFactory` | indirect: Ds1Setup.screen / TouchSetup.screen / conditionScreen | Stock Settings HMI activator; factory from upstream `SetupPage.newFactory` → upstream `SetupFactory` (+ starts `MediaWatcher`) | own code: `boot.SettingsHmi` returning `hmi.SetupFactory` |
| A5 | `de/audi/tghu/car/sm/Activator` (ours, already clean: car/sm/Activator.java:1-23) | CustomizeCar.installStates, Ds1.start, Touch.start | Stock Car SM init (`CarSMM`, `CarSMMActions`) + our calls | own code: `boot.CarSm` (move only; package rename) |
| A6 | `de/audi/tghu/car/hmi/Activator` (ours, car/hmi/Activator.java:1-33) | CustomizeCar.newCarFactory, Ds1Popup.stubs/shape | Stock Car HMI activator with our `CarFactory` and popup stubs (`CarScreenFactory.getPartialPopupStubs/getPartialPopup`) | own code: `boot.CarHmi` (move only) |
| A7 | build-time bytecode patch `build_v21.patch_system_activator` | Ds1Menu.installSystem | Inserts a static call to our installer after `MenuState.install` in the replaced System activator | drop: `boot.SystemSm` calls `hmi.Sm` directly (no patching) |
| A8 | build-time patch `add_customize_car.patch_settings_activator` | CustomizeCar.exportPage | Inserts our export call inside the Settings activator's init try block | drop: `boot.SettingsSm` calls it directly |
| A9 | `lsd_jar.sh` / `LSDJAR` jar line (upstream installer script) | how the jar (and the replaced activators) get on the boot classpath | Adds the jar to the Java start-up script so its `de/audi/tghu/*/Activator` classes shadow the stock ones | installer team: plan op `LSDJAR` (contract §4); our jar must carry the 6 `boot.*` activators under the stock activator names (stock class names are fine; their bodies are ours) |

## B. Screen factories (createScreen / executeCondition / getText hooks)

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| B1 | `MenuFactory` (extends stock `SystemScreenFactory`) | vehicle for Ds1Menu hooks; Ds1Menu.java:100,163,175 text ids shown on System screens | Subclass of the stock System screen factory; constructor also initialises upstream `Lang`; adds its own MENU "A3 style" wizard (`MenuWizard`), the Cluster map corner key (skSE) and follows Setup-MMI readiness | own code: `hmi.MenuFactory extends SystemScreenFactory` (only our hooks; no A3 wizard, no cluster-map key) |
| B2 | `MenuFactory.createScreen(int,int)` + patch `build_v21.patch_menu_factory` | Ds1Menu.java:142 `menu(Screen)` (DS1 tile relabel / launch button on MENU, screen 1) | Calls stock `SystemScreenFactory.createScreen`, applies upstream menu style, then (patched) our `Ds1Menu.menu(screen)` before returning | stock hook: override `SystemScreenFactory.createScreen` in `hmi.MenuFactory`, call super, then our MENU code |
| B3 | `MenuFactory.executeCondition(II[HMIView;I)` + patch `build_v87.patch_menu_condition` | Ds1Menu.java:201 `menuCondition` (re-assert DS1 tile after the System condition hides it) | Calls stock `SystemScreenFactory.executeCondition`, then (patched) our call; also toggles visibility of upstream skSE / sKNE keys | stock hook: override `SystemScreenFactory.executeCondition`, call super then ours |
| B4 | `MenuFactory.addKey` (NOP'd by `build_v59.patch_jar`) | none (removal of upstream Cluster map MENU key) | Upstream added a "Cluster map" corner key on MENU; our build wiped its body | drop (never add it) |
| B5 | `MenuFactory.getText(int)` → `SetupText.get` | Ds1Menu.java:100,175,427 (`SetupText.id(LABEL)` on System widgets) | Serves runtime text ids (≥119910) on the System app, else stock `SystemScreenFactory.getText` | own code: `hmi.Texts` served from `hmi.MenuFactory.getText` override |
| B6 | `SetupFactory` (extends stock `SettingsScreenFactory`) | Ds1Setup / TouchSetup pages | Subclass of the stock Settings factory; ctor initialises `Lang` | own code: `hmi.SetupFactory extends SettingsScreenFactory` |
| B7 | `SetupFactory.createScreen` + patch `build_v29.patch_setup_factory` | Ds1Setup.java:144 `screen(f,id,x)` → Wi-Fi 119920, TouchSetup 119924 / 119926 | (patched first) asks our `Ds1Setup.screen`; else for 119901/119905 builds upstream page via `SetupPage.build`; else stock `SettingsScreenFactory.createScreen`, and for the Setup MMI main list (factory screen 110024) runs `SetupPage.addEntry` | stock hook: override `SettingsScreenFactory.createScreen`: our page ids → `pages.*`/`hmi.Frame`; 110024 → super + add our lines |
| B8 | `SetupFactory.executeCondition` + patches `build_v29` (119920→119901) and `build_v35.patch_condition_screen` (Ds1Setup.conditionScreen) | Ds1Setup.java:190 `conditionScreen` | Our page ids are mapped to 119901, which upstream maps to the STOCK screen 110025, so the stock condition logic of that Setup list screen runs for our pages | stock hook: override `executeCondition`, map our page ids directly to stock 110025 (the template list screen), call super |
| B9 | `SetupFactory.getText` → `SetupText.get` | all `SetupText.id/fresh/set` uses on Settings pages (Ds1Setup.java:63,88,208,259-291,353; TouchSetup.java:120,263-356) | Runtime text table lookup, else stock `SettingsScreenFactory.getText` | own code: `hmi.Texts` via `hmi.SetupFactory.getText` |
| B10 | `SetupPage.newFactory` / `newMenuFactory` | via A2/A4 | Build upstream factory, fall back to stock factory on error; start `MediaWatcher` | own code: `boot.SettingsHmi` / `boot.SystemHmi` (try ours, fall back to stock) |
| B11 | `CarFactory.getText` (ours) → upstream `SetupText.get` | CarFactory.java:137-140, CustomizePage.java:456,477,536,555,590, Ds1Page.java:101,118, CarFactory.java:69 | Car factory serves runtime text ids, else stock `CarScreenFactory.getText` | own code: `hmi.CarFactory` + `hmi.Texts` |

## C. Runtime text table and translations

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| C1 | `SetupText.id(String)` | CarFactory.java:69; CustomizePage.java:456,477,536,555,590; Ds1Menu.java:100,175,427; Ds1Page.java:101,118; Ds1Setup.java:63,88; TouchSetup.java:120 | Interns an English string in a process-wide list and returns 119910 + index (same string → same id) | own code: `hmi.Texts.id` (same semantics, own base constant) |
| C2 | `SetupText.fresh(String)` | Ds1Setup.java:208,259; TouchSetup.java:263,317,347 | Always appends a new slot; returns its id (for lines whose text changes in place) | own code: `hmi.Texts.fresh` |
| C3 | `SetupText.set(int,String)` | Ds1Setup.java:208,260,291,353; TouchSetup.java:264,281,294,302,318,347,356 | Replaces the string in a slot (widgets re-read on repaint / `AbstractLabelWidget.updateText`) | own code: `hmi.Texts.set` |
| C4 | `SetupText.get(int)` → `Lang.tr` | CarFactory.java:139 (+ B5, B9) | Returns slot text, passed through the language table | own code: `hmi.Texts.get` |
| C5 | `Lang` / `LangDe` / `LangRu` | indirect through C4 (our labels show in German/Russian when the MMI language is de/ru and the string is in their table) | Reads the HMI language code by reflection: framework `getLanguageMgr().getCurrentLanguage(LANG_COMPONENT_HMI).getHmiCode()`, rechecked every ~2 s; looks the English string up in a DE or RU table; keeps "[x] "/"[ ] " prefixes | own code: `hmi.Texts` with our own optional translation tables (`core.Conf` file); English-only is acceptable at first |

## D. State-machine helpers (Settings / System / Car SMM tables)

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| D1 | `SetupState.get(AbstractSMM,String)` / `set(…)` | CustomizeCar.java:50-59,98-104,155-168,282-299,404-419; Ds1App.java:63-149; Ds1Menu.java:534-576; Ds1Setup.java:108-123; TouchSetup.java:136,159-193 | Reflection read/write of a named private field on stock `de.audi.atip.statemachine.AbstractSMM` (stateFlagList, stateSuperstateList, stateDHSList, stateHistoryList, stateTriggerEventList, stateOutTransList, stateMediatorList, stateSync{Trigger,ExitTrigger,Target}List, transFlagList, transTrgtStateList, transTrgtFlagList, transIncludeJumpEvent, reqExtState{Label,ID}List, extState{Label,ID}List) | own code: `hmi.Sm.get/set` |
| D2 | `SetupState.append(int[],int)` / `append(int[][],int[])` / `copy(int[])` | same call sites (e.g. CustomizeCar.java:127-136, 218-231, 356-384; Ds1Menu.java:558-576) | Array grow-by-one / clone helpers | own code: `hmi.Sm.append/copy` (trivial) |
| D3 | `SetupState.patch(AbstractSMM,int event,int screen,boolean export)` (called by reflection) | Ds1Setup.java:113-116 (Wi-Fi page 119918→119920), TouchSetup.java:140-143 (Touch pad page 119923→119924) | Finds the Settings SMM's Setup MMI main menu state (DHS 60098, alt 60152), takes the stock "Units" sub-page state reached from it (in the 110000 range) as a template, appends one new state with DHS = `screen` (flags, superstate, mediators/sync lists copied as appropriate), a new transition from the main state on `event` into it, and a way back to the main state; writes via stock `AbstractSMM.setStateFlagList/setStateSuperstateList/setStateDHSList/setStateTriggerEventList/setStateOutTransList/setStateMediatorList/setStateSync*List/setTransFlagList/setTransTrgtStateList/setTransTrgtFlagList/setTransIncludeJumpTransition`; optional export of the state as an external state | own code: `hmi.Sm.addPage(smm, event, dhs, templateDhs)` — clone from a STOCK template state (Units), our own validation and logging |
| D4 | `SetupState.install` (upstream pages 119902→119901 "Cluster map", 119906→119905 "Car look") | CustomizeCar.java:412 (`exportPage` looks for DHS 119905), CustomizeCar.java:83 (CARLOOK_IN_SETUP path) | Adds the two upstream Setup MMI page states via D3; exports 119901 as external state `CLUSTERMAP_PAGE` | own code: `hmi.Sm.addPage` for our own Customize Car Setup page (new ids) — only if the Setup-MMI Customize Car variant is kept |
| D5 | `SetupState.exportPage` (`CLUSTERMAP_PAGE` external state) | indirect (Ds1Menu template, see E1) | Appends label + id (module*10000+state) to `extStateLabelList/extStateIDList` | own code: `hmi.Sm.export(smm, label, state)` (CustomizeCar.exportPage already does this itself) |
| D6 | `MenuState.install` / `patch` + event **119904** + ext state `CLUSTERMAP_PAGE` | Ds1Menu.java:14,550-567 (finds the System state that carries 119904 and clones that transition as the template for our event 119912 → `DS1_PAGE`; also adds 119912 to the hard-key state, :572-577) | On the System SMM: finds the state whose stock transition on key event 132 (top-right key) jumps to the required external state `SETUP_MMI_COMP`; adds event 119904 to that state with a cloned transition to a new required external state `CLUSTERMAP_PAGE` (reqExtStateID -10 = unbound) | own code: `hmi.Sm` locates the MENU state from the STOCK transition (event 132 → `SETUP_MMI_COMP`) and clones it for 119912 → `DS1_PAGE`; no dependence on 119904 |

## E. Page frame, widget lookup, list helpers

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| E1 | `SetupPage.build(SettingsScreenFactory,int x,int 119901)` = the "Cluster map" page frame | Ds1Setup.java:149 (Wi-Fi page), TouchSetup.java:214,234 (Touch pad page, option list) | Builds a Settings list screen from stock widgets: `ScreenWidget` (colour model, fonts, conditions, `setScreenFactory`, `setDefaultSK`, main-wizard preview off) holding `BorderWidgetD4` "border" (stock bitmaps 8010-8031), `SubtitleWidgetD4` "subTitle" with `LabelCellWidget` "subtitleText" + "breadcrumbText" (stock text 110003), `MenuWidgetD4` "menu", `ScrollBarWidgetD4` "scrollBar", `CursorBarWidgetD4` "cursorBar" (8081-8089), and shared soft keys via `SettingsScreenFactory.getRefWidget`; for 119901 it then fills upstream option rows (`ChoiceRow`/`Settings`), for 119905 the Car look lines. Its screen id is 119901 (hence Ds1Setup.ownId rewrite, :168) | own code: `hmi.Frame` — clone a STOCK Setup MMI list screen (`SettingsScreenFactory.createScreen(110025, x)`), empty its "menu", set our subtitle and own screen id; fallback: build from the same stock widget classes and stock bitmap ids |
| E2 | `SetupPage.find(AbstractWidget,String)` | CarFactory.java:62,76,77; CustomizePage.java:259,298,454; Ds1Menu.java:87,163,234; Ds1Page.java:87; Ds1Popup.java:56; Ds1Setup.java:47,220 | Depth-first search of descendants by `AbstractWidget.getWidgetName` via `getChildren` | own code: `hmi.Frame.find` (trivial; include the root itself, see Ds1Menu.selfOrFind) |
| E3 | `SetupPage.moveAboveVersion(menu,line)` (reflection) | Ds1Setup.java:77 (Dyno Spectrum / Wi-Fi line), TouchSetup.java:125 (Touch pad line) | Reorders the private `menuItems` list of stock `MenuWidgetD4` so the new line sits just above the stock line named "version" | own code: `hmi.Frame.moveAboveVersion` |
| E4 | `SetupPage.colors(SettingsScreenFactory,int)` (reflection) | Ds1Setup.java:211 (On/Off key label colours) | Calls the protected stock `SettingsScreenFactory.getColorArray(int)` reflectively | stock hook: `hmi.SetupFactory` is a subclass, call `getColorArray` directly |
| E5 | `SetupPage.addEntry(Screen)` + patch `build_v27.patch_setup_page` + `build_v59` NOP | Ds1Setup.java:44 `addLine` (Dyno Spectrum line, Wi-Fi line, TouchSetup.addLine) | Upstream added "Cluster map mod" and "Customize Car"/Car look lines (gated) to the Setup MMI main list (factory screen 110024); our builds NOP'd that body and appended our `addLine` call | stock hook: `hmi.SetupFactory.createScreen` override: for 110024 call super, then add our lines (`hmi.Frame.find("menu")`, `moveAboveVersion`) |
| E6 | `SetupPage` constant patch `'Car look'`→`'Customize Car'` (`build_pack.customize_car_in_setup`, `add_customize_car.patch_setup_page`) | CARLOOK_IN_SETUP feature (Features.java:60) | Renames the upstream page title / line | own code: our own page title in `hmi.Texts` |
| E7 | `Redraw.line` | indirect (upstream CarLookLines status / restart lines that CustomizePage drives) | Line refresh via stock `SubmenuWidget.setLabelId/processTextReplacementUpdateEvent/setCompositesDirty/triggerRepaint` + `MenuWidgetD4.valueChanged` | own code: `pages.*` (CustomizePage.redraw already does this with stock `MenuWidgetD4.valueChanged(MenuItem)`) |

## F. Customize Car data (Car look)

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| F1 | `CarLook.present()` / `CarLook.read()` (reflection) | CustomizePage.java:114-119 `load` (Customize Car pages) | Checks `/mnt/app/eso/content.kzb` exists; reads it, verifies it is exactly the one known file layout (fixed size + checksummed sites; upstream text calls it "K3663"), and decodes the current choice for each item (model, paint, rims, wheel, finish, calipers, seat / steering colours, trim, grille) from known byte sites | own code: `pages.carlook.Kzb` driven by a per-train site table made by the firmware team from `firmware/<TRAIN>/unit/.../content.kzb` (our kzb tools: kzb.py / kzbobj) |
| F2 | `CarLookTable` (data) | through F1/F3 | Static tables: expected size/checks, byte sites, stock/alt values per choice, paint diffuse/ambient vectors, rim/finish/caliper/colour/trim names, tint RGB | own code: data file per train (`firmware/<TRAIN>/carlook.json`) produced by our tools — must be re-derived, not copied |
| F3 | `CarLookLines(MenuWidgetD4,int[],CarLook)` + `build()` + field `groups` (reflection) | CustomizePage.java:120-136 (hidden instance; its Groups give titles, labels, selected index) | Builds the list of groups (Model, Paint, Rims, Rim finish, Calipers, Seat colour, Steering wheel colour, Steering wheel button picture, Exterior trim, Grille mesh, Menu page) as stock `SubmenuWidget` lines; `Group.selected/select` map to the CarLook fields | own code: `pages.carlook.Groups` (plain data model; no widgets) |
| F4 | `CarLookLines.access$400` = `pick(group,index)` (reflection) | CustomizePage.java:506-515 (every Customize Car choice) | Returns WITHOUT doing anything unless `GateClient.open()` is true; otherwise marks the choice, shows "Saving...", and on a worker thread runs `CarLook.write()` | own code: `pages.carlook.Apply` (no gate) |
| F5 | `CarLook.write()` / `paintLive()` / `tint()` | through F4 | Remounts `/mnt/app` rw (`mount -uw`), writes the chosen values into `content.kzb` at the known sites, `sync`, remount ro; repaints live by running `/mnt/app/eso/lib/gal_dualscreen/carpaint -p <displaymanager pid>`; seat/steering tint via `carpaint -t gal_dualscreen/kzb_tint.txt` with saved stock bytes `/mnt/app/eso/content.kzb.tint`; remembers colours in `gal_dualscreen/carlook_colours.conf` | own code: `pages.carlook.Apply` writing kzb ourselves (Java RandomAccessFile + own site table); live repaint and tint need our own replacement for `carpaint` (binary from the ClusterMap package, not ours) or "applies after restart" |
| F6 | `CarLookLines.access$700` = `restart()` (reflection) | CustomizePage.java:518-524 (Restart MMI line) | After pending writes finish, runs stock script `/eso/hmi/engdefs/scripts/performePersReset.sh` with `/bin/ksh` | own code: `pages.Restart` calling the same STOCK script |
| F7 | `CarLook.MODELS` constant patch `'RealSlow.7'`→`'RS (RS6/RS7)'` (`build_pack.relabel_stock_rs`) | Customize Car > Model | Renames choice 3 | own code: our own name table |
| F8 | Menu page style group (`GAL_MENU_STYLE`, `clustermap_set.sh set`) | CustomizePage.java:131 drops this group | Upstream A3 menu style switch | drop |

## G. Live car data and cockpit-related upstream behaviour

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| G1 | `DriveSelect.instance / subscribed / subscribe() / profile` (reflection) | Ds1Cockpit.java:299-316 `liveProfile` (drive mode name on the DS1 cockpit gauges) | Singleton started from the Settings activator; on subscribe: `IFrameworkAccess.startDSIService("org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics")`, registers itself as `org.dsi.ifc.base.DSIListener` (DEVICE_NAME / DEVICE_INSTANCE props), `ServiceTracker` → `DSIBase.setNotification`; `updateCharismaActiveProfile(profile, valid)` stores the profile (1..8) | own code: `data.DriveMode` (own DSICarDrivingCharacteristics listener, same stock calls) |
| G2 | file `/tmp/clustermap_driveselect` | Ds1Cockpit.java:249,318-330 (fallback) | Upstream DriveSelect writes the profile number there while its card is on | drop (use `data.DriveMode`) |
| G3 | `/mnt/app/eso/lib/gal_dualscreen/clustermap_set.sh get/set` + keys `CLUSTERMAP_SPEED_OVERLAY`, `CLUSTERMAP_DRIVE_SELECT` in `gal_dualscreen.conf` | Ds1Cockpit.java:249-275 `boxesOff` | Switches off the upstream overlay boxes drawn over a player picture | drop (no upstream overlay once the cockpit team's own player ships) |
| G4 | `/mnt/app/navigation/stream-player` | Ds1Cockpit.java:17 | Upstream player used to put our H.264 on the virtual cockpit | cockpit team: own player (contract §0.3); not unit-runtime scope |
| G5 | `Speed` (DSICarVehicleStates) / `/tmp/clustermap_speed` | none of our code | Upstream overlay speed reader | drop; `data.Speed` only if a future feature needs MMI speed (DS1 already supplies it) |
| G6 | "RS Mode" name for drive-select profile 7 | Features.java:63, Touch.java:86, Ds1Cockpit.java:250 | Our Java only chooses the display name; the MMI text itself is a `lang_data.zip` change applied by the (ClusterMap-derived) installer with `carpaint` and `lib/lang_rs_*.txt` | installer team: plan `PUT` of a pre-patched lang_data.zip; Java: `core.Features` |

## H. Files, paths, persistence, logging

| # | Upstream item | Who uses it / feature | What it does (clean-room) | Proposed clean replacement |
|---|---|---|---|---|
| H1 | directory `/mnt/app/eso/lib/gal_dualscreen/` (created by the upstream installer) | Features.java:16,67; Ds1.java:23,427; Ds1Cockpit.java:16; Ds1Prefs.java:10; Touch.java:35; TouchSetup.java:26 | Holds our unit-side config / prefs (pack_features.conf, realslow7_*.conf, realslow7_ds1_networks.txt) | own code: `core.Conf` / `core.Prefs` under our own unit dir (installer team picks, e.g. `/mnt/app/eso/lib/oemunlocker/`), magic first line `7.wolslaeR` |
| H2 | `pack_features.conf` (written by our installer into H1) | Features.java:16-55 | Feature switches | own code: `core.Features` reading `oemunlocker/features.conf` via `core.Conf` |
| H3 | `/tmp/clustermap-settings.log` name (shared with upstream Log) | Log.java:10, Ds1Files.java:23 | Our trace log (only with DEBUG_LOGS.txt) | own code: `core.Log` with an `oemunlocker` file name |
| H4 | upstream `Settings` (gal_dualscreen.conf / owner.conf / clustermap_unit.env / package.conf `CLUSTERMAP_WITHOUT`) | none directly; CARLOOK_IN_SETUP relies on `CLUSTERMAP_WITHOUT` not listing `carlook` (build_pack.customize_car_in_setup) | Upstream option persistence and package feature switches via `clustermap_set.sh` | drop; our switches are `core.Features` |
| H5 | `/eso/hmi/engdefs/scripts/performePersReset.sh` | via F6 | STOCK restart script | stock, keep (call directly) |

## I. Upstream classes our features do NOT need (see "Dead upstream deps")
`GateClient`, `GatedLine`, `ChoiceModel`, `ChoiceRow`, `Settings`, `Settings$Option`, `KomoWatch`, `KomoStreets`,
`MediaWatcher`, `MenuWizard`, `CarPicture`, `Speed`, `SpeedConf`, `DriveSelectConf`, `LangDe`, `LangRu`, upstream `Log`.

## J. Stock classes our own code uses directly — stock, keep

All `de/audi/**` (and runtime platform) classes below come from the unit's firmware; using them is fine.

| Stock class | Our use (examples) |
|---|---|
| `de.audi.atip.activator.AbstractHMIActivator`, `AbstractSMMActivator` | activators (A1-A6) |
| `de.audi.atip.base.IFrameworkAccess` | activators, Ds1, Touch, DSI service start |
| `de.audi.atip.browser.IBrowserHandler` | Ds1 browser page |
| `de.audi.atip.hmi.KbdGenericSettings` | CustomizePage.java:406, Ds1App.java:230 |
| `de.audi.atip.hmi.event.KeyEvent`, `RunnableEvent`, `WheelButtonEvent` | Touch, Ds1Hmi.java:24, Touch.java:720 |
| `de.audi.atip.hmi.view.AbstractScreenFactory`, `HMIView`, `Screen` | factories, conditions |
| `de.audi.atip.interapp.media.IMediaSDSService` | Touch (BT media) |
| `de.audi.atip.statemachine.AbstractSMM`, `SMModule` | all SMM patching |
| `de.audi.atip.sysapp.SysConst` | Ds1Menu.java:463 |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory` (+ `getColorArray`), `CarScreenBag6`, `CarScreenBag8` | CarFactory, Ds1App |
| `de.audi.tghu.car.sm.CarSMM`, `CarSMMActions` | car/sm/Activator |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory`; `de.audi.tghu.settings.sm.SettingsSMM`, `SettingsSMMActions` | Settings pages, SettingsSm |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory`; `de.audi.tghu.system.sm.SystemSMM`, `JointUseSystemSMM`, `SystemSMMActions`; `de.audi.atip.statemachine.JointUseDummySMM` | SystemSm / MenuFactory (needed once we own them) |
| `de.audi.tghu.hmi.view.AbstractWidget`, `ScreenWidget` (`setCacheBehaviour`, `modelIDs`, `eventIDs`, `setDefaultSK`, `hideBorderContent`), `LabelWidget` (`updateText`), `SubmenuWidget`, `MenuItem`, `InitializationContext`, `HWGManager`, `HMITerminalImpl`, `RedrawContext`, `AbstractPartialPopupWidget`, `PartialPopupStub`, `PartialPopupWidget` | pages, popup, canvas |
| `de.audi.tghu.hmi.view.d4.MenuWidgetD4`, `SoftKeyWidgetD4`, `WizardLayoutConfigurationHandler`; `d4.BorderWidgetD4`, `SubtitleWidgetD4`, `ScrollBarWidgetD4`, `CursorBarWidgetD4`, `LabelCellWidget` (for `hmi.Frame` fallback) | pages, Ds1Menu.java:312 |
| `de.audi.tghu.hmi.view.mibhigh.integration3d.MenuWidget3D` | Ds1Menu |
| `de.esolutions.fw.util.commons.job.BaseJobFilter`, `IJobFilter`, `Job` | Touch.java:216 |
| `fi.hybrid.a2dg.*` (Graphics2D, Paint, Path, SolidPaint), `fi.hybrid.hwg.*` (Bitmap, Composite, Drawable, Font, Resource, TextElement) | Ds1Canvas / cockpit renderer |
| `org.dsi.ifc.base.DSIBase`, `DSIListener`; `org.dsi.ifc.networking.*` (DSIWLAN, DSIWLANListener, DiscoveredNetwork, Node, Profile); `org.dsi.ifc.carcomfort.*`; `org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics`; `org.dsi.ifc.global.CarViewOption` | Ds1 Wi-Fi, Touch, data.DriveMode |
| `org.osgi.framework.*`, `org.osgi.util.tracker.*` | service tracking |

Compile stubs for all of these live in `work/customize/stubs` (they are never shipped).

## Features at risk (replacement is non-trivial)

1. **Customize Car (Car look data + write engine)** — F1-F6. Every choice, its current value, the byte sites in
   `content.kzb`, paint vectors and names came from upstream `CarLook`/`CarLookTable`, tied to ONE exact content.kzb
   (fixed size + checksum sites). We must re-derive a per-train site table with our own kzb tools from each firmware
   profile, write the file ourselves, and replace `carpaint` (live repaint, seat/steering tint), which is a ClusterMap
   package binary, not ours. Until then the honest status is "applies after MMI restart" or not exported.
2. **Setup MMI page frame** — E1/D3. Our Wi-Fi and Touch pad pages are the upstream "Cluster map" page frame and its
   state clone. `hmi.Frame` (clone stock screen 110025) and `hmi.Sm.addPage` (clone the stock Units state) must be
   proven on the car; conditions (B8) already run through stock 110025, which is encouraging.
3. **DS1 MENU entry / star-key RS Focus** — D6. The System-SMM patch keys off upstream event 119904. Needs our own
   locate-by-stock-transition (event 132 → `SETUP_MMI_COMP`) before the upstream jar can go.
4. **Drive mode on the cockpit gauges** — G1. Small but needs our own DSI listener (`data.DriveMode`).
5. **Translations** — C5. Our labels lose German/Russian until `hmi.Texts` gets its own tables.
6. **Boot path** — A1-A4/A9. We must ship all six activator re-implementations (decoded from stock `rom.classes`)
   and the installer must put our jar on the LSD classpath without upstream `lsd_jar.sh`.

## Dead upstream deps (drop)

- `GateClient`, `GatedLine` and `local.clustermap.gate.Gate` / `ClusterMapGate.jar`: licence gate. No licence checks
  (contract §0.4).
- `Settings`, `Settings$Option`, `ChoiceModel`, `ChoiceRow`, `SetupPage.addOptions`: Cluster map option rows.
- `MenuFactory` A3 menu style + `MenuWizard`, `/tmp/clustermap_menuview`, `/tmp/clustermap_menulayout`, the skSE key.
- `KomoWatch`, `KomoStreets` (hide street names on the cockpit while a player streams; `/tmp/clustermap_cockpit_stream`).
  The cockpit team may want its own equivalent later.
- `MediaWatcher` (`media_cluster.sh`, `rvc_cluster.sh`).
- `CarPicture` (drive-select car screenshot to `menucar.png`): not started by anything in v101.
- `Speed`, `SpeedConf`, `DriveSelectConf`, `/tmp/clustermap_speed`, `/tmp/clustermap_driveselect`, `clustermap_set.sh`.
- `SetupState.install` pages 119901 (Cluster map) and `CLUSTERMAP_PAGE`, `MenuState` (once D6 is replaced).
- `LangDe`, `LangRu` (unless we choose to write our own tables).
- All build-time bytecode patches into upstream classes: `build_v21.patch_system_activator`, `patch_menu_factory`;
  `build_v27.patch_setup_page`; `build_v29.patch_setup_factory`; `build_v34/v35.patch_condition_screen`;
  `build_v59.patch_jar` (NOPs in `SetupPage.addEntry`, `MenuFactory.addKey`); `build_v87.patch_menu_condition`;
  `add_customize_car.patch_settings_activator` / `patch_setup_page`; `build_pack.customize_car_in_setup`,
  `relabel_stock_rs` (constant-pool renames). With our own factories and activators none are needed.

## Findings for the audit team (evidence)

- **Customize Car picks are no-ops on a car without the seller gate.** `CarLookLines.pick` (reached from
  CustomizePage.java:509 via `access$400`) first calls `GateClient.open()`, which looks up
  `local.clustermap.gate.Gate.unlocked()` by reflection and returns false when the class is missing; `pick` then
  returns before writing anything. v101 ships no `ClusterMapGate.jar` (`package.conf`: `CLUSTERMAP_SELLER_GATE=0`).
  Older packages (e.g. `SD_READY/RS7_READY_v58_GreenMenu/ClusterMap/ClusterMapGate.jar`) did ship it, which may be
  why it worked on the owner's RS7.
- **CARLOOK_IN_SETUP has no Setup MMI entry line in v101.** In v58 `SetupPage.addEntry` added both the "Cluster map
  mod" line (event 119902) and the gated "Customize Car" line (event 119906). `build_v59.patch_jar` NOPs offsets
  23-125 of `addEntry`, removing both; nothing else in the v101 jar sends 119906. The S6 customer v101 feature
  (`CUSTOMIZE_CAR=1`, `CARLOOK_IN_SETUP=1`) is therefore probably unreachable, and greyed/gated even if reached.
- The upstream car-look table is tied to one exact `content.kzb` (its own message calls it "the known K3663 file")
  while the S6 profile is K3341: `CarLook.present()` only checks the file exists; `read()` checks the layout.


## As built (lead, 2026-12-05)
Where this inventory and `notes/STOCK_HOOKS.md` differ, the firmware evidence wins and the code follows it:
- page template = stock Units screen **110032** / state 110022 (not 110025); Setup main list 110024 / state 110055;
- boot = our own re-implementations of the six stock activators, shadowing via LSDJAR (DESIGN 3.1/9);
- our ids: Settings events 119000-119499, screens 119500-119799, texts 119800-119999; Car 68900-68999 (the DS1
  page moved off stock 60171, audit);
- Car look (section F) is NOT ported (skeleton only); popups wait for a verified stock slot; ESC dropped.
Per-train presence of every stock class/method the built jar references: `notes/TRAIN_CHECK.md`
(`tools/check_trains.py`, uses firmware/tools read-only).
