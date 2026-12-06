<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Firmware profile — HN+R_US_AU_K0942 (MMI 3G+ High, Harman HN+R)

Mark: `7.wolslaeR`. Built from `OTHER MMI VERSIONS\HN+R_US_AU_K0942_3_(Q3-A6-A7-A8).zip` (part 8R0906961ES),
the existing extract `extract_HNR_K0942\`, and the prior analysis `HNR_K0942_ANALYSIS.md`. Evidence is cited as
*file @ offset* or *file : line*. This is a **different platform from the MHI2 mod base** — a port, not a copy.

## 1. What this platform is
- **MMI 3G+ High, Harman/Becker "HN+R"** (vendor `HBAS`), fitted to **Audi Q3 (8U), A6/A7 (C7), A8 (D4)**.
  Release string `HN+R_US_AU_K0942_3`, region `USA`. Evidence: `metainfo2.txt` `[common]` (lines 7-24).
- **MainUnit MU9411 (HW61)**, image layout variants `9406-9411` + `9425` (RSE). Evidence: `metainfo2.txt`
  `[MU9411]` DeviceDescription `"MainUnit (9411, HW61)"` (line 3307) and `[common]` variant keys.
- **CPU: Renesas SH-4, QNX 6.** `unit/bin/proc_scriptlauncher` is ELF32, little-endian, `e_machine=42` (SH).
  So **no MHI2 (ARM) native binary runs here** - stream-player, libgal_hook.so, libdmdt_flush.so, carpaint,
  hwcheck, vc_dmdt are all ARM.
- **HMI = pure Java, IBM J9 2.3.** `lsd.sh` launches `de.dreisoft.lsd.LSD` (or `-jxe /lsd/lsd.jxe`) with a long
  `VMOPTIONS`/`-Xbootclasspath` (evidence: `unit/lsd/lsd.sh`). Heap is tiny: `-Xmx13312k`.
- **HMI generation "d4".** `lsd.jxe` contains `CarScreenFactory, InfoScreenFactory, MediaScreenFactory,
  NaviScreenFactory, PhoneScreenFactory, CombiScreenFactory, SettingsScreenFactory, SystemScreenFactory,
  TunerScreenFactory, ToneScreenFactory, SWDLScreenFactory, AddressBookScreenFactory` and
  `de/audi/tghu/.../hmi/d4/*` classes (evidence: strings in `extract_HNR_K0942/ifs/mnt/ifs-root/lsd/lsd.jxe`).
- **No Kanzi.** No `.kzb` or `kanzi` string in `lsd.jxe` or `efs-system.efs`. There is no 3D car scene.

## 2. How HMI / resources are organised (all from `unit/lsd/lsd.sh`)
- **The whole HMI is one J9 image: `/lsd/lsd.jxe`** (28 MB, pre-linked). It is the last entry on the boot class path.
- **Mod jar slot (the door for Java mods): `GEM=/lsd/AppDevelopment.jar`.** `lsd.sh`: `if [ -f "$GEM" ]; then
  BOOTCLASSPATH="$BOOTCLASSPATH:$GEM"; fi`. If the file exists it is prepended to `-Xbootclasspath` - **no lsd.sh
  edit is needed** to load a mod, only the ability to write that one file. (An `AppDevelopment.jar` ZIP is already
  present inside `efs-system.efs` - a dev/GEM artifact; `efs-system.efs @ 0x441970` shows its PK + MANIFEST.MF.)
- **Text resources: `TEXT=/lsd/texts.jar`**, also conditionally on the boot class path (`lsd.sh`). This is the 3G+
  equivalent of MHI2's `lang_data.zip` - a different container, same purpose.
- **Images: loose files under `/lsd/images`** (`-DImageRoot=/lsd/images`, `lsd.sh`). Image replacement is a
  file-swap, not a kzb rebuild. (e.g. `/lsd/images/AppNavi...` seen in `efs-system.efs`.)
- **Green engineering menu: `.esd` files under `/HBpersistence/engdefs`**
  (`-Dde.audi.tghu.engineering.base_dir=/HBpersistence/engdefs`, `lsd.sh`). **Same `.esd` text format as MHI2** -
  see `unit/HBpersistence/engdefs/System.esd` (`screen`, `keyValue`, `button`, `choice`, `slider`,
  `value per 3 0x00110013`, `label "..."`). 183 distinct `.esd` names are present in `efs-system.efs`
  (Main, System, Car, CarCoding*, NavEngineering, WLAN, ...). Our OEMUnlocker green-menu screen works once paths are right.
- **Display: 800 x 480**, the only resolution in the image:
  `EMP_PARAMS="xres=800,yres=480,disp=lvds,head=1,edid=/lsd/audi800x480_B2.edid"` (`lsd.sh`). **Same coordinate
  space as MHI2 - screen coordinates carry over 1:1.**
- **Filesystems:** root is `ifs-root.ifs` (QNX IFS, LZO-compressed; decompresses to ~104 MB, 429-entry listing in
  `ifs-root_list.tsv`). `lsd.sh`, the engdefs and `/lsd/images`/`texts.jar` live in `efs-system.efs`
  (QNX **F3S** flash fs, 38 MB - small text files are stored uncompressed, which is how they were sliced out here).
  `/HBpersistence` is the writable persistence partition.

## 3. What the existing MHI2 mods could / could NOT do here
| MHI2 mod | On HN+R 3G+ | Why (evidence) |
|---|---|---|
| Java jar on lsd bootclasspath | **YES, same idea** | `GEM=/lsd/AppDevelopment.jar` slot in `lsd.sh`; must be re-coded against d4 classes |
| `lang_data.zip` text patches | **YES, different container** | text is `/lsd/texts.jar` (`lsd.sh`), not a lang zip |
| HMI image replacement | **YES, easier** | loose files under `/lsd/images` (`-DImageRoot`), not inside a kzb |
| `content.kzb` car models / wheels / lighting / angle | **NO** | no Kanzi/.kzb anywhere; cluster/scene is not 3D |
| Green-menu `.esd` engdefs | **YES** | same `.esd` format; dir `/HBpersistence/engdefs` (`lsd.sh`, `System.esd`) |
| Touch pad / key remaps, soft keys, knob, drive-select | **YES (port)** | `TouchPadController`, `SoftKeyWidgetD4`, `WheelButtonEvent`, `KeyEvent` in `lsd.jxe` |
| Popup suppression (RunnableEvent) | **needs rework** | `RunnableEvent` not found; 3G+ needs an equivalent |
| DS1 Wi-Fi page in browser | **maybe** | `BrowserHandler` (WebKit) + `DSIWLAN` present in `lsd.jxe`; client-join vs hotspot unproven |
| Virtual-cockpit graphical gauges (H.264) | **NO** | cluster is DDP2 text lines (CombiMenu/CombiTextElement); no raster/video path. Only DS1 **text** to cluster DIS |
| Pure Java logic (DS1 proto/live/log/codes, builder, features) | **YES** | no HMI/native dependency |

## 4. Install route
- **SWDL finalScript route = DEAD END on a locked unit.** Hardware test (per `HNR_K0942_ANALYSIS.md`, 2026-11-30)
  returned **error 150** for every hand-made package. The Harman 3G+ SWDL has **no** `skipCheckSignature*` /
  `skipMetaCRC` bypass (none in Audi's own `metainfo2.txt` `[common]`), so an unsigned component is refused. This
  is the opposite of the MHI2/Technisat SWDL that OEMUnlocker exploits. **Note:** `sandbox/tools/build_3gplus.py`
  (read-only, ours) still builds Survey/Install/Uninstall SD packages on the finalScript premise and its header
  calls that route "the same mechanism Audi's own update uses" - that premise is **superseded** by the hardware
  result. Its firmware facts (GEM slot, engdefs dir, 800x480) are correct and match this profile.
- **Real door = the engineering script path `/bin/proc_scriptlauncher`.** Strings in `unit/bin/proc_scriptlauncher`:
  `/copie_scr.sh`, `/HBpersistence/copie_scr.sh`, `copie_scr_.sh`, `Beginne mit decodieren`,
  `In Funktion script_decoder`, `Das Oeffnen der decodierten Scriptdatei...`, `/bin/ksh`, `chmod`,
  `/dev/medialauncher`. So it reads an **encoded** `copie_scr.sh` from the SD card, **decodes** it to a temp script,
  `chmod`s it and runs it with `/bin/ksh`. **Blocker: the decode method/key is unknown** - that is the single gating
  task for this platform. Once *any* script runs on the unit, dropping `AppDevelopment.jar` into `/lsd` needs no
  further unlock (slot is already in `lsd.sh`).

## 5. Region apps / extras (from `lsd.sh` + `lsd.jxe`)
- **Audi connect / online:** `-DMMI3G_MyAudi.properties=/lsd/MMI3G_MyAudi.properties`,
  `myaudiconnect_nodataconnect.jar`, `-Donlineservices.url=http://menu.audi-online.com/menu/template` (`lsd.sh`).
- **Wi-Fi:** `DSIWLAN` / `de/audi/tghu/settings/app/wlan` in `lsd.jxe`. Client-vs-hotspot still unproven (open item).
- **Browser:** `BrowserHandler` (WebKit) in `lsd.jxe`.
- **Google Earth:** `GEMMI` device (`metainfo2.txt`). **Nav:** `NaviScreenFactory`. **HUD:** not identified here.
- **Cluster:** `CombiScreenFactory`, `-Dshowcombi=true` (`lsd.sh`) - text/menu driven (DDP2), not a bitmap surface.

## 6. Deliverable contents
- `profile.json` - full schema `oemu.fw/1`, variants, devices, key-file sha256, `hmi{}`, `install_route{}`,
  `differences[]` vs `MHI2_US_AU57x_K3341`.
- `inventory/images.tsv` - the flash images / archives (kind, size, path).
- `inventory/files.tsv` - extracted files (unitPath, size, sha256, source).
- `unit/` - small stock files at their unit paths: `lsd/lsd.sh`, `bin/proc_scriptlauncher`, `j9/bin/java.properties`,
  `HBpersistence/engdefs/{System,Main,Car}.esd`. (`lsd.jxe` 28 MB and the flash images are hashed but **not** copied.)

## STATUS
**Done**
- Platform identified with evidence: MMI 3G+ High / Harman HN+R, SH-4/QNX, J9 d4 HMI, no Kanzi, 800x480.
- HMI resource map confirmed from the real `lsd.sh`: jxe, GEM mod slot, texts.jar, `/lsd/images`, engdefs dir.
- Green-menu `.esd` format confirmed identical to MHI2 (samples extracted).
- Install route clarified: finalScript dead end; `proc_scriptlauncher` + encoded `copie_scr.sh` is the real door.
- `profile.json`, `inventory/*.tsv`, `unit/` stock files, this report written.

**Open problems**
1. **`copie_scr.sh` decode/key unknown** - the gating blocker for any install on a locked unit. Need to RE
   `proc_scriptlauncher`'s `script_decoder`, or a known-good green-menu activator card as reference.
2. **`efs-system.efs` / `efs-extended.efs` not fully unpacked** (QNX F3S). Only text files were string-sliced
   (lsd.sh, engdefs). `/lsd/images` list, `texts.jar`, full engdefs set, WLAN screens still need a proper F3S unpacker.
3. **`AppDevelopment.jar` inside efs-system** - is it a stock GEM jar (is the GEM slot active on a shipped car?) or a
   dev leftover? Needs extraction + inspection.
4. **Wi-Fi client capability** (DS1 needs a client join) - unproven; needs a real unit or WLAN jar analysis.
5. **Browser full-screen local page** (for the DS1 UI) - unproven.
6. **No `RunnableEvent`** - a 3G+ equivalent for popup suppression must be found in `lsd.jxe`.
7. HMI glue (d4 pages, state machine, MENU tile, Customize Car, Setup MMI) is unbuilt - same product, new code.
8. VIN / software-version read path on 3G+ (no MIB `pc` tool) not yet found.
9. `build_3gplus.py` header premise (finalScript route) is outdated vs the hardware result - flag for the builder team.
