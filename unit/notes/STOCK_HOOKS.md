<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Stock firmware hooks for the OEMUnlocker Java runtime (K3341, MHI2_US_AU57x)

Source of every fact: `work/firmware_extract/mifs2_70/ifs/rom.classes` (J9 ROM of `lsd.jxe`), read with
`sandbox/tools/j9rom.py`, plus the extracted tables in `sandbox/web/hmi/fw/{screens,states,texts}_*.json`
(made from the same ROM by `extract_hmi_*.py`). "pc N" = bytecode offset in the named method.
Scratch helpers and full disassembly dumps: `%TEMP%\claude\s\892895009683\scratchpad\unit\hooks\`
(`cls.py CLASS [method|*]` = modifiers + fields + methods + disasm; `st.py` = state decoder; `act_*.txt` = the six
stock activators fully disassembled; `abs_*.txt`, `abssmm.txt`). K3324 / K3663 profiles did not exist yet in
`oemunlocker/firmware/` → no train comparison done.

Flag: **UNVERIFIED** = reasoned from code, not seen on a car.

---------------------------------------------------------------------------------------------------------------
## 1. Boot entry

### 1.1 Who reads the bundle list
`de/dreisoft/lsd/LSD.initBundleRegistry(BundleRegistry)`:
- pc 0  `System.getProperty("lsd.bundles")`; if set → pc 46 `BundleRegistry.load(File)` (a FILE path, read with
  `java.util.Properties.load`, `BundleRegistry.load(File)` pc 31). Any exception → pc 51.. prints
  "[LSD] Reading … failed!" and **falls back** (no crash).
- pc 85 else / fallback: `LSDPropertiesGenerated.getBundleProperties()` = the list **compiled into the jxe**
  (113 entries; byte-for-byte the same set as `/eso/hmi/lsd/bundles.properties`, diffed: identical).
- pc 102 only if that returns null: `ResourceBundle.getBundle("resources/bundles", GERMANY, loader)`.

`lsd.sh` (app70/eso/hmi/lsd/lsd.sh, lines 1-81) does **not** set `-Dlsd.bundles` (grep: no match). So today the
file `/eso/hmi/lsd/bundles.properties` is NOT read by the HMI; the compiled-in list is used. (`-Dlsd.bundles` is
set only by `/eso/bin/runLSD.sh`, a different process.) `activateReleaseMode.sh:16` copies the file but it is unused
by lsd.sh.

### 1.2 How the activator class is loaded
`de/dreisoft/lsd/BundleRegistry.loadByPropertiesInternal(Properties)` (no `MAX.BUNDLE.ID` → named mode):
every key except `Bundle.Startup.Autostart` and `de.audi.tghu.serviceDelegateConfigurator` becomes
`new BundleInfo(index, name, value)` (pc 104-121). **Any key / any class name is accepted.**
`de/dreisoft/lsd/BundleInfo.start()`:
- pc 7-10 `Class.forName(activatorName)` (1-arg form → caller's loader = BundleInfo's = boot loader → every
  `-Xbootclasspath` entry is searched, so a class only in our jar on the boot class path resolves).
- pc 16-19 `newInstance()` + `checkcast org/osgi/framework/BundleActivator` (needs a public no-arg ctor).
- pc 203 `BundleActivator.start(this)` (BundleInfo is also the BundleContext). Failures → BundleException
  "Bundle X activator not found / invalid / exception starting bundle".

### 1.3 Who starts which bundle
- `LSD.main` pc 13-39: `BundleRegistry.getAutostartBundles()` → `Bundle.start()` in list order.
  `getAutostartBundles` pc 74-128: `StringTokenizer(value, ",")`, each token → `getBundle(String name)`.
  Stock: `Bundle.Startup.Autostart = FwUtilServices,Profiling,Tracing,ATIPImpl` (generated list, same as file).
- `ATIPImpl = de.audi.atip.base.Framework` then starts the app bundles BY NAME from its own compiled table
  `de/audi/atip/base/AppStatusSourceGenerated.readConfigData()`: per app `AppStatusRawData(…, "AppSystem",
  "SMSystem", ["HMISystem",…], deps)` (pc 773-827 for System), plus fixed lists `beforeAudio`, `beforeApp`
  (FwAppMgr, ShowScreen, adaptermanager), `fullStart` (…AppSystemSDIS, AppCarSDIS…), `addon`
  (`PostStartup`, `AppDevelopment`, pc 2144-2152). These names are fixed in code: **a new bundle name is never
  started by the Framework**; only `Bundle.Startup.Autostart` can start a new name.

### 1.4 Stock activators: can we subclass?
| class | mods | super | members |
|---|---|---|---|
| `de/audi/tghu/system/sm/Activator` | public, not final | `de/audi/atip/activator/AbstractSMMActivator` | `public <init>()`, `public init()` |
| `de/audi/tghu/car/sm/Activator` | public, not final | AbstractSMMActivator | same |
| `de/audi/tghu/settings/sm/Activator` | public, not final | AbstractSMMActivator | same |
| `de/audi/tghu/system/hmi/Activator` | public, not final | `de/audi/atip/activator/AbstractHMIActivator` | `private instance:SystemScreenFactory`, `public <init>()`, `protected getScreenFactory()`, `public getPartialPopupStubs(I)`, `public getPartialPopup(II)` |
| `de/audi/tghu/car/hmi/Activator` | same | AbstractHMIActivator | `private instance:CarScreenFactory`, same methods |
| `de/audi/tghu/settings/hmi/Activator` | same | AbstractHMIActivator | `private instance:SettingsScreenFactory`, same methods |

`AbstractActivator` (super of both): `protected bundleContext:BundleContext`, `protected framework:IFrameworkAccess`,
`public final getBundleContext()`, `public final getFramework()`, `public start/stop(BundleContext)`,
`registerService(...)`, `openTracker(Class, ServiceTrackerCustomizer)`.
`AbstractSMMActivator`: `protected smmList:SMModule[]`, `protected reqActionProxies:int[]`, `public abstract init()`;
private: `apTracker`, `smmSvcRegList`, `apRegs`, static `smmInfo`. `start()` pc 32 calls `init()`, then registers
every `smmList[i]` as an SMModule service (pc 155-371).
`AbstractHMIActivator`: ctor `protected <init>(int moduleId, String appName, String skin)`;
`protected abstract getScreenFactory()`; `public getText(I)` = `getScreenFactory().getText(id)` (pc 1-5);
`getScreen(II)`, `getPartialPopup(II)`, `getPartialPopupStubs(I)` public; `start()` registers itself as
`de.audi.atip.hmi.HMIBundle` + `I18NTarget` (pc 59-105).
→ **Yes**: `class SystemSm extends de.audi.tghu.system.sm.Activator` (override `init()`: `super.init()` then wrap /
replace `smmList` entries) and `class SettingsHmi extends de.audi.tghu.settings.hmi.Activator` (override
`protected getScreenFactory()` to return our subclass of `SettingsScreenFactory`; the stock `instance` field is
private, so keep our own cached field) are legal. The stock `getPartialPopup*` do `checkcast SettingsScreenFactory`
— our factory must extend the stock one (it does).

### 1.5 The three ways to get our code in, compared
| hook | stock class touched? | change on unit | evidence | status |
|---|---|---|---|---|
| **A. `-Dlsd.bundles=<our file>`** with `SMSettings=com.realslow7.oemunlocker.boot.SettingsSm` etc. (bundle NAMES unchanged, only class values) | none | one `VMOPTIONS="$VMOPTIONS -Dlsd.bundles=…"` line in lsd.sh + our jar on the boot class path + our properties file (copy of the 113 stock entries) | LSD.initBundleRegistry pc 0-46; BundleInfo.start pc 7-22; fallback pc 51-85 if the file is missing/unreadable | **UNVERIFIED on car** (recommended) |
| B. Shadow the stock class names (`de/audi/tghu/*/sm|hmi/Activator`) in our jar placed BEFORE `lsd.jxe` in `-Xbootclasspath:` | yes (6 stock names replaced) | jar line before lsd.sh:76 | the shipped v101 `OEMUnlocker.jar` carries these 6 class names and its features ran on the car (project memory: v26/v42/v64 car tests); M.I.B. uses the same order trick | proven, fallback |
| C. New bundle in `Bundle.Startup.Autostart` (e.g. `…,ATIPImpl,OEMUnlocker` + `OEMUnlocker=com.realslow7.oemunlocker.boot.Main`) | none | needs A's `-Dlsd.bundles` file anyway (the compiled list cannot be edited) | getAutostartBundles pc 74-128 (comma list, by name, in order) | UNVERIFIED; starts BEFORE the apps exist (ATIPImpl starts them later, async) → only good for a service/watcher that waits (ServiceTracker); cannot replace screen factories by itself |

Autostart syntax (properties file): `Bundle.Startup.Autostart = FwUtilServices,Profiling,Tracing,ATIPImpl,OEMUnlocker`
(comma separated bundle NAMES, no spaces needed; `StringTokenizer(",")` so avoid spaces around commas — the stock
value has none after the `=`) and a line `OEMUnlocker=com.realslow7.oemunlocker.boot.Main`.

Safety of A: if our properties file is missing → stock list (LSD pc 51-85). If our class is missing → that ONE bundle
fails ("activator not found"), so the Settings/System app would be gone: the installer must put jar + file + lsd.sh
line together, and uninstall must remove the lsd.sh line first.

---------------------------------------------------------------------------------------------------------------
## 2. The six stock activators (complete; re-implement exactly or subclass)
Full disassembly: scratch `act_{system,car,settings}_{sm,hmi}.txt`.

SM (system/car/settings identical shape; system has 8 slots + joint use):
```java
public Activator() { super(); }
public void init() {
  smmList = new SettingsSMM[7];               // System: new SystemSMM[8]; Car: new CarSMM[7]
  if (framework.isFrontMU()) {                                   // pc 9-21
    smmList[0] = new SettingsSMM(framework, 0, "main");          // pc 21-37
    if (framework.isDualView())                                  // pc 41-53
      smmList[2] = new SettingsSMM(framework, 2, "frontPassenger");
  } else {                                                       // branch nesting UNVERIFIED (offsets not decoded)
    smmList[3] = new SettingsSMM(framework, 3, "rearSeatLeft");  // pc 76-92
    smmList[4] = new SettingsSMM(framework, 4, "rearSeatRight"); // pc 96-112
  }
  // System only (pc 116-164): if (!Boolean.getBoolean("disableJointMode")) smmList[5] = new JointUseSystemSMM(framework);
  //              smmList[7] = new JointUseDummySMM(framework, 5, "rearSeatJoint", 23, "NotNaviSMM", "DummyTLS");
  reqActionProxies = SettingsSMMActions.REQUIRED_ACTION_PROXY_MODULE_IDS;   // System/Car: their own *SMMActions
}
```
(Slot / terminal ints are the iconst operands in the dumps: iconst_0 at pc 25/34, iconst_2 at 57/66, iconst_3 at
80/89, iconst_4 at 100/109; System iconst_5 at 128/155, bipush 7 at 145. Re-check the if/else jumps in the dump
before re-implementing; subclassing with `super.init()` avoids the question.)

HMI:
```java
public Activator() { super(11, "Settings", System.getProperty("variant.skin", "MIBHigh3D")); instance = null; }
//   System: super(0, "System", …)   Car: super(6, "Car", …)
protected AbstractScreenFactory getScreenFactory() {
  if (instance == null) instance = new SettingsScreenFactory(getFramework());
  return instance; }
public Screen[] getPartialPopupStubs(int t) { return ((SettingsScreenFactory) getScreenFactory()).getPartialPopupStubs(t); }
public Screen getPartialPopup(int id, int t) { SettingsScreenFactory f = (SettingsScreenFactory) getScreenFactory();
                                               return f.getPartialPopup(id, t, f); }
```

---------------------------------------------------------------------------------------------------------------
## 3. Screen factories
`de/audi/atip/hmi/view/AbstractScreenFactory` (abstract, `ID_MULTIPLIER = 10000`, `IMG_ID_OFFSET = 8000`,
`protected moduleID`, `protected currentLanguage`, private `stringResources`, private `framework`):
- `public getScreen(int id, int terminal)` pc 0-44: `if (id / 10000 != moduleID) throw IllegalArgumentException("wrong
  module id")`, else `createScreen(id, terminal)` (no cache here). → **our screen ids must be in the app's module range**
  (Settings 11xxxx, Car 6xxxx, System 0..9999).
- `protected abstract createScreen(II)`, `protected abstract createDefaultScreen(II)`, `public abstract getName()`,
  `public abstract executeCondition(II[HMIView;I)`, `public abstract executePartialPopupCondition(...)`,
  `public getText(I)`, `public final setLanguage(Language)`, `protected getFramework()`.

`SettingsScreenFactory` / `SystemScreenFactory` / `CarScreenFactory` (all `public`, NOT final,
super AbstractScreenFactory, ctor `public <init>(IFrameworkAccess)`):
- `protected createScreen(II)`: `tableswitch` on screen id → `XxxScreenBagN.<name>(factory, terminal)`;
  default → `createDefaultScreen` (an error screen with a LabelWidget "…"+id). Settings: 110000-110122.
- `public executeCondition(II[HMIView;I)`: tableswitch on screen id, default = no-op (Settings pc 1, default 1520).
- `public getRefWidget(int, int, <Factory>)`, `public refWidgets:AbstractWidget[][]` (public field).
- `public getPartialPopupStubs(I)`, `public getPartialPopup(II<Factory>)`, `public static getModel(II)`,
  package-private `getFonts(II)`, `getColorArray(I)`.
→ **Subclass and override `createScreen`: `if (ours(id)) return build(id, t); return super.createScreen(id, t);`**, same
  for `executeCondition` (skip super for our ids) and `getText` (see 7). Upstream did exactly this shape
  (SetupFactory extends SettingsScreenFactory, overriding createScreen/executeCondition/getText — read only).
Screen bags: `de/audi/tghu/{settings,system,car}/hmi/mibhigh3d/{Settings,System,Car}ScreenBagN` (static builders).

---------------------------------------------------------------------------------------------------------------
## 4. Setup MMI
Settings module 11, SMM `de/audi/tghu/settings/sm/SettingsSMM` (public, not final, `protected init()`), state id =
110000 + array index (`AbstractSMM.id2ArrayIdx` = id − moduleID*10000), transition id = 110000 + index. 243 states,
529 transitions, 4 reqExt labels (K3341).

**Setup MMI main list**: screen **110024** (`SettingsScreenBag2.mainSKSetupMain`), state **110055** (super 110004).
Ext label `CAR_SETUP_MAIN` → 110055; `SETUP_MMI_COMP` → 110097 (what System's NE soft key jumps to).
Widget tree: `ScreenWidget(110024)` › `BorderWidgetD4 "border"` › `MenuWidgetD4 "menu" (79,73,607,300, visibleRows 6)` ›
scrollBar, cursorBar, `SubmenuPreviewWidgetD4 language (ev 60217)`, `SubmenuWidget` btRse(110146) units(60098)
sds(60101) smartphone(110238), `RotaryActionWidget displayBrightnessRotary(60093)`, smartDisplay(110212),
wirelessCharging(110233), factorySettings(60099), update(60100), updateMediaDriver(110170), dataEncrypt(60206),
**`version` (SubmenuWidget, labelId 110281, event 60152)**, rseSettings(110147), resetApnList(110252). Then
`LabelWidget title (textId 110005)`, soft keys skNW/skSW/skSE/skNE (listen 9/10/12/11, events 131/133/134/132), StatusBarStub.
SubmenuWidget props: `setLabelId`, `setBitmaps [8047,8260,8109,8110]`, `setBitmapsRtl [8047,9030,9031,9032]`, `setEvent`.
State 110055 transitions (event → trans → target): 60152→110127→110066 (version), 60098→110137→110058 (units),
60099→110130→110053, 60100→110132→110049, … (full list: `st.py settings SettingsSMM 110000 dhs=110024`).
"moveAboveVersion" = insert our SubmenuWidget into `menu` just before the child named `version`.

**Template sub-page to clone: Units of measurement**
- event **60098** from 110055 → trans 110137 → superstate **110058** (flag 1 = composite; ev 1 (entry) → trans 110143 →
  110022 tflag 64; ev 2 → 110055; ev 121 (back) → trans 110145 → 110055)
- leaf state **110022** (flag 0, super 110058, DHS **110032**; ev 121 → 110058 tflag 32; ev 1349 → 110058 tflag 32)
- screen **110032** `SettingsScreenBag2.mainSKSetupUnitsMain`: `ScreenWidget(110032)` › `BorderWidgetD4 border (0,0,800,396)` ›
  `SubtitleWidgetD4 subTitle (0,53,800,75)` › `LabelCellWidget subtitleText (110275)`, `LabelCellWidget breadcrumbText (110821 "Setup MMI")`;
  `MenuWidgetD4 menu (79,123,607,250)` › `ScrollBarWidgetD4 scrollBar (16,114,60,264)`, `CursorBarWidgetD4 cursorBar (41,104,739,285)`,
  rows (stock: ComboBoxWidget; ours: SubmenuWidget / ActionWidget); then `LabelWidget title (250,8,300,50, text 110005 "Menu")`,
  SoftKeyWidgetD4 skNW(16,55)/skSW(16,373)/skSE(587,373)/skNE(587,55), `StatusBarStub (0,431,800,50)`.
  Simpler variants with the same frame: 110020 Display settings (state 110011 under 110052), 110021 Factory settings
  (state 110073 under 110053). No stock Settings page is pure SubmenuWidget rows; Car 60058 `carcarSettingsSeatMain`
  is (4 SubmenuWidgets) if a pure list is wanted.

State flags (AbstractSMM): bit 1 = composite (`isComposite`), bit 8 = has mediator, bit 16 = has history.
Transition flag bit 1 = inter-module (target −k = `reqExtStateLabelList[k]`, `getTrgtExtStateLabels` pc 45-61).
Target flags seen: 0, 32 (return to superstate), 64 (default entry), 8/16 (history variants, UNVERIFIED meaning).

AbstractSMM table fields (all `protected` unless noted) and public setters:
`stateFlagList / setStateFlagList([I)`, `stateSuperstateList`, `stateDHSList`, `stateTriggerEventList ([[I)`,
`stateOutTransList`, `stateMediatorList`, `stateSyncTriggerList`, `stateSyncExitTriggerList`, `stateSyncTargetList`,
`transFlagList`, `transTrgtStateList`, `transTrgtFlagList`, `transIncludeJumpEvent` (setter name
`setTransIncludeJumpTransition([I)`), `mediatorList`, `syncTargetList`; no setters: `extStateIDList`,
`extStateLabelList`, `reqExtStateLabelList`, `popupIDList`, `topLevelStateID` (protected → a subclass writes them
directly); **private**: `reqExtStateIDList`, `stateHistoryList`.
**Important**: the AbstractSMM constructor calls `init()` (pc 191) and only AFTER that derives `reqExtStateIDList` from
`reqExtStateLabelList` (pc 298-324) and sizes `stateHistoryList` from `stateDHSList.length` (pc 353-364). So a
subclass `SettingsSmm extends SettingsSMM` that appends our states / transitions / labels inside
`protected void init() { super.init(); append…; }` gets both private arrays right with no reflection. Appending
after construction (old CustomizeCar/TouchSetup way) needs reflection for `reqExtStateIDList` and must never set
history bit 16 on new states (`getHistory` would index past `stateHistoryList`).
New state ids = 110243…, new transition ids = 110529… (append to the arrays; ids are array indices).

---------------------------------------------------------------------------------------------------------------
## 5. MENU (System app)
- Screen **1** `SystemScreenBag1.mainGroupsWizard` (`ScreenWidget3D`). `BorderWidgetD4 border` › `WizardWidget3D wizard`
  › `ButtonWidget3D` tiles: charge(text 390), car(16, ev **1388**), tel(17, 1390), **online (TextID 23 "Audi connect",
  ev 1467, visible 1)**, info(377, 1803), nav(19, 1387), media(20, 1384), tuner(21, 1385), tone(22, 1391),
  breakdown(460, 1867), smartphone/carPlay/androidAuto(766/801/800, 1909). Soft keys sKNW(131 → `SETTINGS_SK_NW`),
  sKNE(132, "Setup MMI" → `SETUP_MMI_COMP`), title text 13 "Menu".
- SystemSMM (module 0, 257 states, 3557 transitions, 99 reqExt labels). MENU state **34** (DHS 1, ext label
  `MAIN_APPLICATION_WIZARD` → 34), chain 34 → 36 → **26** → 166 → … → 161.
- Tile events are handled in superstate **26**: 1467 → trans 53 → 178 (`SYS_ONLINE_INIT`), 1388 → trans 55 (flag 8)
  → 28 (`SYS_CAR_INIT`), 132 → trans 51 **flag 1 (IM)** → target −34 = `reqExtStateLabelList[34]` = `SETUP_MMI_COMP`,
  131 → trans 52 (IM) → `SETTINGS_SK_NW`.
- Jump pattern for our tile/button: append to System state 26 `(ourEvent → new trans)`, new trans flag 1, target
  `{-k}` with `reqExtStateLabelList[k] = "OEMU_PAGE"`; the target app (Settings/Car SMM) appends `"OEMU_PAGE"` to
  `extStateLabelList` with its state id in `extStateIDList` (the framework resolves label → id across SMMs;
  `registerExternalState(String,int)` is also public on AbstractSMM).

**Free id ranges** (checked against all extracted tables AND a scan of every int constant in rom.classes, i.e. all
values that are J9 constant-pool ints (value, type-word 0)):
- **119000-119999: zero constants anywhere in the ROM**, unused by every table. Settings tables use events
  ≤110255, screens ≤110122, texts ≤110821. Old code's 119904-119927 and upstream's 119901-119950 are inside this
  block and are free in stock. Recommended: events 119000-119499, Settings screens 119500-119799 (screen id must be
  11xxxx), Settings texts 119800-119999 (see 7). (119xxx is also the Settings image-id band 8000+, but image ids are
  given module-local, e.g. 8047, so no clash.)
- Car: 68900-68999 has zero constants (screens must be 6xxxx). Car tables use events ≤60363, screens ≤60263, texts ≤61516.
- System: values < 32768 are mostly `sipush` operands, not constant-pool entries, so a ROM scan cannot prove a System
  screen id free; System screens 1-67 are used. Avoid new System screens; put our pages in Settings/Car and only add
  a System transition. Events are plain ints shared across apps (old code fired 119912 into the System SMM and it
  worked on the car), so use 119xxx events there too.

---------------------------------------------------------------------------------------------------------------
## 6. Keys, touch pad, popups
- `de/audi/atip/hmi/event/EventDispatcherAdmin` (interface): `addEventFilter(de/esolutions/fw/util/commons/job/IJobFilter)`,
  `removeEventFilter(IJobFilter)`, `blockHardkeys()`, … Obtained by
  `framework.getHMIService().getEventDispatcherAdmin()` (`HMIService` interface method).
- `IJobFilter`: `getNext()`, `setNext(IJobFilter)`, `enqueue(Job, int)`, `dump(PrintStream)`.
  `BaseJobFilter` (public class): private `next`; `enqueue(Job,int)` forwards to `next.enqueue` if non-null (pc 0-15).
  Subclass it, call `super.enqueue(job, n)` to pass an event on; not calling it drops the event.
- Stock user: `de/audi/tghu/car/service/DrvSchoolProcessor.<init>(CarMenus)` pc 128-154:
  `new DrvSchoolProcessor$DrvSchoolEventObserverNullFilter(this)` → `frameWork.getHMIService().getEventDispatcherAdmin()
  .addEventFilter(filter)`; the filter class extends BaseJobFilter.
- `de/audi/atip/hmi/event/KeyEvent` constants: KEY_PRESSED 10401, KEY_RELEASED 10402, KEY_TURNED 10403, KEY_MOVED 10404;
  key codes KEY_SK_NW 9, SK_SW 10, SK_NE 11, SK_SE 12, KEY_PREV 13, KEY_NEXT 14, KEY_BACK 15, INC_VOL_ENTER 16,
  **INC_MENU_ENTER 17 (knob press)**, **KEY_STATION_1..6 = 43..48 (touch pad fields)**, KEY_INFO 49, **KEY_JOKER1 50,
  KEY_JOKER2 51**, KEY_TP_ENCODER_X 64, KEY_TP_ENCODER_Y 65; keyboards KBD_TOUCHPAD 9, KBD_REMOTE_FRONT 10.
  Methods `getKeyCode()`, `getKeySource()`, `getTerminalID()`, `consume()`.
- Popups: `de/audi/tghu/fwhmi/FwHMI.showPopup(I)`, `showPopup(II)`, `removePopup(I|II)`, `removeCurrentPopup(I)`,
  `getCurrentPopup()`. Partial popups: `HMITerminal.getPartialPopupManager()` → `IPartialPopupManager.showPopup(I)`,
  `showPopup(I, IPartialPopupListener)`, `hidePopup(I)`, `registerPopup(IPartialPopup)`; the popup screen itself is
  built by the app's `Activator.getPartialPopup(id, terminal)` → `Factory.getPartialPopup(id, t, factory)`; the stub list
  by `getPartialPopupStubs(terminal)` (System/Car factories have real ones, Settings returns a fixed array).

---------------------------------------------------------------------------------------------------------------
## 7. Texts
- `AbstractScreenFactory.getText(int id)` pc 0-30: `stringResources.getString(id - moduleID*10000)`; null → `""`.
  `ByteArrayData.getString(i)`: `i < 0 || i >= cache.length` → null. So any id past the module's string count gives "".
- Strings come from `resources/<getName()>/strings_<hmiCode>.data` via the boot class loader
  (`setLanguage` pc 31-117), i.e. `lang_data.zip` on the boot class path (`resources/HMISettingsMIBHigh3D/strings_en_US.data`;
  Settings `getName()` = "HMISettingsMIBHigh3D"). US languages: en_US, es_MX, fr_CA.
- Widgets ask the module's `AbstractHMIActivator.getText(id)` → `getScreenFactory().getText(id)` (pc 1-5), so a
  factory subclass that overrides `getText` for our ids is the hook (upstream's SetupFactory did this with 119950).
- String counts (K3341, en): System 809, Car 1519, Settings 822 → stock ids end at 809 / 61518 / 110821.
  **Private text range: Settings 119800-119999 (or any 111000-119999), Car 68900-68999**: stock returns "" there,
  so a missing override shows blank, never a wrong stock string.
- Runtime strings without ids: `de/audi/tghu/hmi/view/LabelWidget.setText(String)` exists (used by
  `createDefaultScreen` pc 127).

---------------------------------------------------------------------------------------------------------------
## 8. Data services (DSI)
Pattern: `framework.startDSIService("<interface>", 0)` (`IFrameworkAccess.startDSIService(String,int):boolean`) then
`new ServiceTracker(bundleContext, "<interface>", customizer).open()` (or `bundleContext.getServiceReference(name)`);
listener registration `DSIBase.setNotification(int[] attrs, DSIListener)` (or `AbstractActivator.registerDSIListener`).
- Speed: `org.dsi.ifc.carvehiclestates.DSICarVehicleStates`, attr `ATTR_DYNAMICVEHICLEINFOHIGHFREQUENT = 14`
  (view options 12); listener `DSICarVehicleStatesListener.updateDynamicVehicleInfoHighFrequent(DynamicVehicleInfoHighFrequent, int)`;
  fields `vehicleSpeed` / `realVehicleSpeed` (`org/dsi/ifc/global/CarBCSpeed`: `speedValue:F`, `speedUnit:I`, `speedValueState:I`).
- Drive select: `org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics`: `setCharismaActiveProfile(I)`,
  `setCharismaActiveOperationMode(I)`, attrs `ATTR_CHARISMAVIEWOPTIONS 12`, `ATTR_CHARISMAACTIVEPROFILE 13`,
  `ATTR_CHARISMALISTUPDATEINFO 14`, `ATTR_CHARISMACONTENT 15`; listener `DSICarDrivingCharacteristicsListener`.
- ESC: `org.dsi.ifc.carcomfort.DSICarComfort.setBrakeEscMode(I)`.
- Wi-Fi: `org.dsi.ifc.networking.DSIWLAN` (+ `DSIWLANListener`, `DiscoveredNetwork`, `Profile`, `Node`); our old Ds1.java
  line 85-87 used exactly startDSIService + ServiceTracker (worked on car, v25).
- Car app processors read the same DSIs (e.g. DrvSchoolProcessor holds `DSICarVehicleStates`).

---------------------------------------------------------------------------------------------------------------
## 9. Car look
No stock "Car look" page / text in K3341 (texts search: only "Color profile", Car ids 60387/60403/60982). The old
"Car look" page was our own (CustomizeCar CARLOOK_SCREEN 119905, label "CARLOOK_PAGE"). Related stock Car ids:
drive select screen **60138** `CarScreenBag9.charismaMain3D` (state **60172**, super 60173; 2D 60028), individual 60139,
car settings main 60171 (3D) / 60048. Car SMM ext labels: CAR_MAIN 60099, CAR_MAIN_WIZARD 60100, CAR_FAS_MAIN 60073,
CAR_HISTORY 60097, CarTLS 60000. Car SMM: 306 states, 676 transitions, 7 reqExt labels.
