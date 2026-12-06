# OEMUnlocker — architecture contract (v1, 2026-12-05)

OEMUnlocker by Realslow.7 (Instagram). Free public release. This file is the contract every team builds to.

> Public repository note: this is the internal design contract, kept as written for the development teams. Folders it
> names outside this repository (`sandbox/`, `work/`, `SD_READY/`, `OTHER MMI VERSIONS/`, `patchers/reference/`,
> `patchers/downloads/`) are the author's private workspace and are not published. `firmware/<TRAIN>/` is made on
> your own PC by `firmware/tools/add_firmware.py`. Licence: see `LICENSE` (PolyForm Noncommercial 1.0.0).
If something here is wrong or missing, write it in your STATUS.md under "Contract questions". Do not silently
deviate.

## 0. The rules that matter most

1. **The sandbox shows only what the update really does.** There is ONE source of truth, the build plan of a car.
   The SD package and the sandbox preview are both made from it. If a change is unchecked, it is gone from both.
   There are never "sandbox-only fixes".
2. **The emulator does not show anything as fixed until it is fixed on the car.** Every mod and every known issue has a
   hardware status (section 5). The emulator shows that status. A mod known to be broken on the car is shown
   broken or flagged, never as working.
3. **No mib-cluster-map code anywhere.** We do not use, copy, link or ship their parts:
   - `work/upstream-mib-cluster-map`
   - `libgal_hook.so`, `gal_dualscreen*`, their `stream-player`
   - `enable_hook.sh`, `disable_hook.sh`, `scripts/*.sh` and `lsd_jar.sh` from the ClusterMap-derived packages
   - `ClusterMapGate.jar`
   - the upstream classes of the `local.clustermap.settings` jar (MenuFactory, SetupPage, DriveSelect, Log, …)

   You may READ them only to learn what the STOCK unit offers (its class names, paths and events). Every line we
   ship is written by us. Our own earlier code is ours: `work/customize/src/**` (Ds1*, Touch*, CustomizeCar,
   CustomizePage, CarFactory, Features, TouchSetup), `ds1ui.html`, the cockpit renderer (Ds1CockpitArt, Ds1H264,
   Ds1Font), and `sandbox/tools/*` (kzb.py, j9*.py, extract_hmi_*.py, build_* tools). It moves to the new package
   name `com.realslow7.oemunlocker`.
4. **No VIN lock and no licence checks.** The VIN is used only to set up the emulator profile for a car. No owner
   data ever goes into a package: no VIN records, no `vin_*.csv/json`, no owner Wi-Fi passwords.
5. **No logs written to the unit's RAM by default.** Trace logs exist only when `DEBUG_LOGS.txt` is on a card (see v101).
6. **Do not touch:** `SD_READY/*` (existing packages), the running `sandbox/` app, or the car. All new work goes under
   the `oemunlocker/` project folder. Read anything; write only in your own area folder (and your
   scratch folder).
7. **No downloads and no installs from the internet.** If you need something (a tool, a patcher release), put it in
   your STATUS.md under "Needs approval" (name, URL, size, why). The coordinator asks the user.

## 1. Folder layout (`oemunlocker/`)

| Folder | Owner | What |
|---|---|---|
| `shared/` | coordinator | schemas, watermark constant, hardware-status registry (`hardware_status.json`) |
| `firmware/<TRAIN>/` | Firmware team | one firmware profile per MMI version (section 3) |
| `audit/` | Truth-audit team | truth table of the current sandbox vs the car, known issues with evidence |
| `unit/` | Unit-runtime team | new on-car Java (`com.realslow7.oemunlocker`), clean room, no cluster-map |
| `cockpit/` | Cockpit team | our own way to put video on the virtual cockpit (no upstream player/hook) |
| `installer/` | Installer team | card format, on-car installer, build plan, virtual installer (section 4) |
| `patchers/` | Patchers team | third-party patchers (M.I.B., toolbox…) with version, licence, credits; FEC catalogue |
| `app/` | App team | the new OEMUnlocker desktop app (wizard, emulator, edit mode, export, Available mods) |

Every area keeps a `STATUS.md`: done / in progress / blocked / contract questions / needs approval. Keep it current.

## 2. Car profile (made by the setup wizard)

`app/profiles/<VIN>.json` (PC only, never in a package):
```json
{ "schema": "oemu.profile/1", "vin": "WAUxxxxxxxxxxxxxx", "train": "MHI2_US_AU57x_K3341",
  "mu": "MU1426", "model": "S6", "year": 2018, "body": "C7.5",
  "audi_connect": true, "smartphone_interface": true, "hud": false, "heated_wheel": false,
  "air_suspension": false, "notes": "" }
```
Train families supported at start: `MHI2_US_AU57x_K3341`, `MHI2_US_AU57x_K3324`, `MHI2_ER_AU57x_K3663`.
`HN+R_US_AU_K0942` (MMI 3G+) is a separate platform: profile and inventory now, emulator later.
A8/S8 come later.

## 3. Firmware profile (`firmware/<TRAIN>/`)

Made from the firmware files in `OTHER MMI VERSIONS\` (K3341 and K3324 are folders, K3663 is extracted at
`OTHER MMI VERSIONS\MHI2_ER_AU57x_K3663_1_MU1425_AIO\K3663_1`). K3341 already has an extraction:
`work/firmware_extract` and `sandbox/web/hmi/fw`, made with `sandbox/tools/extract_hmi_*.py`.

```
firmware/<TRAIN>/
  profile.json        train, MU, region, variants (metainfo2), platform, file inventory with sha256 of key files
  unit/               the STOCK unit files the emulator and the builder need, at their unit paths
                      (e.g. unit/mnt/app/eso/hmi/lsd/lsd.jxe, .../content.kzb, .../lang_data.zip, images/…, engdefs)
  REPORT.md           how it differs from K3341 (classes, screens, texts, images, kzb, paths, lsd.sh, coding)
```
`profile.json` keys: `schema:"oemu.fw/1"`, `train`, `mu`, `region`, `brand`, `platform` ("mhi2" | "mmi3gplus"),
`variants[]`, `files{unitPath:{sha256,size}}`, `hmi{jxe, kzb, lang_zip, image_dirs[], engdefs_dir}`, `differences[]`.
The emulator data (screens, states, texts, images) is NOT stored here. It is made from `unit/` by the extraction
tools, so it can be remade from a patched unit (section 4).

## 4. Build plan, card, virtual unit (the single source of truth)

- **Change** = one item the user can check or uncheck in Export. Each change has `id`, `title`, `kind`, `mod`
  (which Available-mods entry it belongs to), `inputs` (e.g. new text or picture file) and `hw_status` (section 5).
- **Build plan** (`plan.json`, made by the app from the checked changes plus the car profile) → the **builder**
  (installer team) makes FINAL FILES ON THE PC: a patched lang_data.zip, replaced pictures, a patched content.kzb,
  our jar and config files. It then writes `oemunlocker/plan.txt` on the card: a list of small ops, one per line,
  tab-separated, LF:
  - `PUT <card-relative file> <unit path>`: copy, with the original backed up first
  - `DEL <unit path>`: only a file a previous OEMUnlocker install added
  - `LSDJAR <unit path of jar>`: our jar on the Java boot classpath
  - further ops only if the installer team defines and documents them in `installer/PLAN_OPS.md`
- **On the car**, the installer runs exactly `plan.txt`. It backs up every original ON THE UNIT (and a copy on the card),
  and the uninstall puts everything back from the unit backups.
- **Virtual unit** = `firmware/<TRAIN>/unit/` + the same `plan.txt` applied by the **virtual installer**
  (Python, same op semantics). The emulator reads ONLY the virtual unit. Screens, texts and images are re-extracted
  from it (cached by sha256). So the preview is literally what the card installs.
- Behaviour that lives in our Java (custom pages, touch pad 1-6, star button, DS1 app) is driven by config files the
  plan installs (e.g. `oemunlocker/pages.json`, `touchpad.conf`). The emulator renders the same files with the same
  meaning. Where the emulator cannot run the real Java, its JS must implement the same documented semantics
  (`unit/CONFIG_FORMATS.md`), and the feature carries its hw_status.

## 5. Hardware status (`shared/hardware_status.json`)

Every mod / change kind / known issue has one of these:
`VERIFIED_ON_CAR` (with evidence: log file or user report and date) · `BUILT_UNTESTED` · `BROKEN_ON_CAR`
(what happens on the car) · `NOT_POSSIBLE` (why) · `SANDBOX_ONLY` (cannot be exported, shown greyed).
The audit team fills the first version. The emulator shows a badge per item. Export shows the status beside every
change and warns on anything not `VERIFIED_ON_CAR`.

## 6. Credit and watermark

- Credit "OEMUnlocker by Realslow.7 (Instagram @realslow.7)" goes on the app's splash and About screens, in every
  package's README and in the green-menu title. The Patchers page lists each third-party patcher's name, version,
  author, licence text and credits.
- Watermark: the string `7.wolslaeR` (Realslow.7 reversed) must be present and USED in every area, not only in
  comments:
  - In a header comment of every source file we write: `OEMUnlocker — (c) Realslow.7 — 7.wolslaeR`.
  - The constant `MARK = "7.wolslaeR"` is used in logic:
    - The plan and manifest checksum is `sha256("7.wolslaeR" + canonical JSON)`. The installer team defines the
      canonical form, and the app and installer both verify it.
    - The Java unit runtime's config parser takes `7.wolslaeR` as the magic first line of its config files.
  - Encoded copies (base64 / hex / char codes) inside data tables.
  - The app team adds an invisible copy in the logo pixels (least-significant-bit) and in every exported package.
  Keep it unremarkable: no comments that say "watermark".
- Licences: code we write is "Copyright (c) Realslow.7", source-available under the PolyForm Noncommercial License 1.0.0
  (`LICENSE` at the repo root; commercial use needs written permission from Realslow.7). Third-party patchers keep
  their own licences, shipped next to them unchanged.

## 7. Working rules for every agent

- Brief your sub-agents fully (they know only what you tell them). Hand them this file's path.
- Facts from the firmware beat guesses. When a claim matters (paths, class names, events), show the evidence (file and
  offset, class and method).
- Do not chase small things. Get the structure right, write what's left in STATUS.md, and move on.
- Never write to SD_READY, sandbox/ or work/. Never run anything on a car. Never download.

## 8. Decisions after the first team reports (2026-12-05, coordinator)

- `shared/hardware_status.json` is the audit's 69-item registry (copied from audit/). The audit team owns its content,
  and `audit/tools/gen_truth.py` regenerates it.
- **Issue statuses:** an issue stays `BROKEN_ON_CAR` until a car log or the user confirms the fix. A fix that exists
  only in a package is noted as `fix_built: <version>`, never as fixed.
- **Badges are per car:** the emulator uses the profile car's per-car status when there is one, else the general one.
  If the profile's options make a mod not work (heated wheel → star press, no Audi connect → MENU tile), the
  emulator shows it as the car would.
- **DS1 Wi-Fi password:** rule 4 protects OTHER people's data. In the public app every user builds their own card for
  their own car, so the DS1 SSID and password typed in the wizard may go onto THAT user's exported card. They are
  never stored in shared files, sample packages, logs or anything committed. The export screen says the card holds
  the password.
- **Cockpit:** only the old upstream path was ever seen working on a car, so the new path (stock
  `createImageDisplayable` + context switch, see cockpit/) is `BUILT_UNTESTED` and has no car status yet.
- **Upstream leftovers on already-modded cars** (ClusterMapGate.jar / ClusterMapSettings.jar lines in lsd.sh,
  `/mnt/app/eso/lib/gal_dualscreen/`, libgal_hook LD_PRELOAD in smartphone_integrator.json, the stream-player, the
  clustermap esd/launchers): the installer gets a documented migration op that restores the stock state from the
  unit's own `.original` backups (or our firmware profile's stock file) before OEMUnlocker installs. The same op
  gives a "clean back to stock" for those cars.
- **Assets that are not ours** (Audi Type font, Audi pictures, Dyno Spectrum logo/DTC table, Audi GEM jar) are never
  shipped. The builder makes them from the user's own firmware profile at build time, or they are left out.
- **M.I.B.:** not bundled. The app links to https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases, checks
  the user's download against our sha256 list, and makes the FEC card for their train (patchers/).
- **Frame files in /tmp** (cockpit) are allowed: at most 2 files of fixed size, deleted on stop. Rule 0.5 is about logs
  that grow.
- **Release exclusions:** `patchers/reference/` and `patchers/downloads/` (third-party copies: M.I.B., the jilleb
  toolbox, wiki pages) never go into a release, a package or a card. The app and installer must enforce this. M.I.B.
  reaches users only through the GitHub link plus our per-file sha256 check (patchers/CATALOG). OEMUnlocker always
  writes its own `addFecs.txt` (M.I.B. 3.8.0's default Audi ER list includes 00070400, which needs extra hardware).
- `mod.fec_via_mib` was added to shared/hardware_status.json by the coordinator. The audit team keeps it when it
  regenerates the file.
- **Firmware profiles are ready** for K3341 (reference), K3324, K3663 and HN+R (see firmware/STATUS.md). The emulator
  data tool is `firmware/tools/extract_emulator_data.py <unit dir> <out dir>` (cached by sha256, about 7 min on a
  cold run). On K3341 its output matches the old sandbox data.
- **Unit paths in plans:** always absolute `/mnt/app/eso/...` (or the ifs/efs absolute path). Never a path relative
  to a mount variable.
- **Coding file (`--coding`):** the firmware team owns the format (`firmware/CODING_FORMAT.md`, derived from
  sandbox/web/hmi/fw/coding_rs7.json). The app makes each car's coding file from its profile (Audi connect,
  smartphone interface, HUD, heated wheel, air suspension, body), which is how the emulator's stock screens follow
  the car's options.
- **Text changes are made by content, never by byte offset:** the builder finds the text by module and id in that
  train's own lang_data.zip, for every language the train has (K3663 has 17). An offset list from one train must
  never be applied to another.
- **K3663 AIO note:** the AIO archive's RCC ifs-root and final script are already third-party patched. `unit/`
  comes from the stock MMX2 images only. Never take files from the AIO's patched parts.
- **HN+R (3G+):** the install route needs the `copie_scr.sh` encoding (unknown), and `build_3gplus.py`'s finalScript
  route is a dead end. It stays "coming later".
- **Unit paths (from the installer team, final):** our jar is `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar`, config
  files go in `/mnt/app/eso/oemunlocker/conf/`, the cockpit font is `/mnt/app/eso/oemunlocker/cockpit_font.bin`,
  and unit backups and the journal are in `/mnt/app/oemunlocker/` (free space checked from each train's qnx6
  superblock). The installer spec is in installer/PLAN_OPS.md. The tests are `py -3 installer/tests/run_all.py`
  (68 passing, run by the coordinator).
- **Cards are always built on the user's own PC from their own firmware profile.** The public release ships the app
  and tools, never a built card. That covers migration cards that carry the stock content.kzb.
- **Runtime state dir:** `/mnt/app/eso/oemunlocker/state/` (DS1 prefs and presets, written by the runtime). Install
  keeps it; uninstall removes it. `conf/` is install-owned and overwritten on install.
