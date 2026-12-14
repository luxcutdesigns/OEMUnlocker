<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Firmware profile — HN+_US_AU3G_K0942 (MMI 3G+ High, Harman HN+)

Mark: `7.wolslaeR`. Built from `OTHER MMI VERSIONS\HN+_US_AU3G_K0942_6.rar` (387 MB, extracted to
`OTHER MMI VERSIONS\extract_HN+_K0942_6\`, treated as untrusted data — read only, never executed), the prior
HN+R work (`HNR_K0942_ANALYSIS.md`, `firmware/HN+R_US_AU_K0942/`), and web research (sources cited inline).
Target car: **Audi RS5 2013 (B8.5)**. Evidence is cited as *file @ offset* / *file : line* or a URL.
Everything here is **BUILT_UNTESTED** until the user tests it on a car.

---

## 1. What this unit is — HN+ vs HN+R

| | HN+ (this profile, MU9498) | HN+R (`firmware/HN+R_US_AU_K0942`, MU9411) |
|---|---|---|
| Unit | MMI 3G+ **High**, Harman/Becker, vendor `HBAS` | MMI 3G+ High, Harman/Becker, `HBAS` |
| Cars | A4/S4/A5/S5/**RS5** B8.5, Q5/SQ5 8R | Q3 8U, A6/A7 C7, A8 D4 |
| Main unit | **MU9498** (image layout 41/51/61) | MU9411 (9406–9411, 9425 RSE) |
| Release | `HN+_US_AU3G_K0942_6`, region USA | `HN+R_US_AU_K0942_3`, region USA |
| CPU | **Renesas SH-4** (ELF `e_machine=0x2a=42`), QNX 6.3 | Renesas SH-4, QNX 6 |
| HMI | **IBM J9 2.3**, `de.dreisoft.lsd.LSD`, generation **d4**, `/lsd/lsd.jxe` | identical family |
| Kanzi / 3D | **none** (no `.kzb`, no `kanzi` string in efs-system) | none |
| Display | **800×480** (`EMP_PARAMS xres=800,yres=480` in lsd.sh) | 800×480 |

Evidence (this unit): `extract_HN+_K0942_6/metainfo2.txt` `[common]`; `MU9498/tools/sqlite3`,`showScreen`,`reboot`
are ELF `e_machine=0x2a` (SH-4); `MU9498/efs-system/61/default/efs-system.efs` contains the full `lsd.sh` with
`GEM=/lsd/AppDevelopment.jar`, `TEXT=/lsd/texts.jar`, `-DImageRoot=/lsd/images`, `de.dreisoft.lsd.LSD`,
`xres=800,yres=480`, `DSIWLAN`, `TouchPad*`, and **no** `kanzi`/`.kzb` string.

**HN+ and HN+R are the same platform generation** (Harman SH-4 / QNX / J9-d4 HMI, K0942 train, 800×480, no Kanzi).
They differ only in main-unit variant and the cars they fit. **Our MHI2 runtime jar runs almost nothing here,
plainly:** MHI2 is ARM + Kanzi; these are SH-4 with a Java-only d4 HMI and no 3D scene. Reusable with a port are the
*pure-Java* ideas (DS1 protocol/live/log/codes, feature logic, the builder) and the d4 widget/event class names;
**not** reusable are every native ARM binary (stream-player, libgal_hook.so, libdmdt_flush.so, carpaint, vc_dmdt),
the Kanzi `content.kzb` car-look mods, and the `lang_data.zip` container (3G+ text lives in `/lsd/texts.jar`). How
screens/menus are built: one pre-linked J9 image `/lsd/lsd.jxe` (≈28 MB, last on `-Xbootclasspath`); a mod jar is
loaded by the **`GEM=/lsd/AppDevelopment.jar`** slot in `lsd.sh` *if the file exists* — no lsd.sh edit needed. No
OSGi/DSI container beyond this.

---

## 2. SWDL / metainfo2 on 3G+ — install route, checksums, signatures, recovery

### metainfo2 format and checksums (reproduced byte-exact on this release)
`[common]`: `release`, `vendor`, `variant`, `region`, `finalScript`, `finalScriptName`, `finalScriptCRC`,
`finalScriptMaxTime`, `MetafileChecksum`. Per component: `FileName`, `FileSize`, `CheckSum`, `CheckSum1..N`.

- **`finalScriptCRC`** = **zlib CRC32** of the finalScript bytes, lowercase hex, no leading zeros.
  Verified: `crc32(finalScript) = 11f6fe6a` = the file's `finalScriptCRC`.
- **`MetafileChecksum`** = **zlib CRC32 of metainfo2.txt with the whole `MetafileChecksum` line removed**.
  Verified: strip that line → `crc32 = 2c4174d` = the file's `MetafileChecksum`.
- CRC32 parameters are the standard reflected poly `0xEDB88320`, init/xorout `0xFFFFFFFF` (= Python `zlib.crc32`).
  Confirmed by DrGER2/MMI3G-CRC32Sum and dspl1236/MMI3G-Toolkit `FIRMWARE_UPDATE_FORMAT.md`.
- **Per-file `CheckSum`** = one CRC32 per **512 KB block** (8-digit hex); big files use a larger block. The small
  tools the finalScript checks (sqlite3/showScreen/reboot) use **POSIX `cksum`** (decimal), e.g. the stock
  `sqlite.xml` cksum `2468595212` = the finalScript's `checksum3` (P-build). POSIX cksum is **not** used for the metafile.

Sources: https://github.com/DrGER2/MMI3G-CRC32Sum ·
https://github.com/dspl1236/MMI3G-Toolkit/blob/main/research/FIRMWARE_UPDATE_FORMAT.md ·
https://www.audizine.com/threads/mmi3g-crc32-checksum-calculation-tool.974621/

### Does the unit accept an unsigned custom package? Signatures / error 150
- **The genuine K0942_6 package carries NO cryptographic signature** — no `.sgn`, no cert, no `[Signature]` block at
  the SD root (only `metainfo2.txt` + `finalScript` + component folders). dspl1236's research states plainly
  "firmware images are NOT cryptographically signed"; every SWDL integrity check is CRC32. What *is* signed is **FSC
  feature/nav activation** (RSA + SHA-1), enforced at runtime by `vdev-logvolmgr`/`MMI3GApplication`, **not by the
  flasher** (https://github.com/dspl1236/MMI3G-Toolkit/blob/main/research/FSC_SIGNATURE_BYPASS.md).
- **Re-reading the HN+R "error 150".** The 2026-11-30 HN+R test rejected every hand-made *component* package with
  error 150. Because there is no signature in a genuine package, **error 150 was almost certainly a
  component/variant/known-device/CRC validation failure, not a crypto-signature gate.** The earlier "3G+ enforces
  signatures" conclusion is superseded. No public page documents error 150 specifically.
- **The modified-finalScript idea is plausible but unproven.** dspl1236's doc says if you change finalScript you just
  update `finalScriptCRC`, a "User Defined" (manual component) update mode exists, and a `skipCrc = true` line is
  honoured. **No independent forum report** shows a modified finalScript flashed successfully. The finalScript header
  says *"If MU93xx is updated: this runs after the update"* — so it may run only when a component is flashed; whether a
  **[common]-only package with no component** still runs the finalScript is the single open question.

### The community-standard route (not SWDL): `proc_scriptlauncher` + `copie_scr.sh`
`bin/proc_scriptlauncher` (in ifs-root; strings `/copie_scr.sh`, `Beginne mit decodieren`, `/bin/ksh`, `chmod`) reads an
**encoded `copie_scr.sh`** from an inserted SD card, decodes it, `chmod`s it and runs it as **root** with `/bin/ksh`.
The card goes in **after** the MMI is fully booted (~2–3 min); scripts `mount -uw` (fs start read-only). The decode key
is the gate. Sources: https://audiworld.com/forums/a4-b8-platform-discussion-128/troubleshooting-mmi-3g-3064232/page2 ·
https://github.com/DrGER2/copie_src.sh · https://www.audizine.com/forum/showthread.php/946917 ·
decoder: https://github.com/megusta1337/Copie_scr_Decoder (C + .exe, **no licence shown** — needs user approval).

### Version / variant / region checks
`release`/`variant` (`9498`)/`region` (`USA`) are matched to the unit. Our card carries the genuine release string so
it is recognised, and flashes **no component**, so no per-file CRC/variant check applies.

### Downgrade/upgrade risk & recovery
- No public downgrade-protection data for K0942.
- **Emergency boot:** if the boot header can't find ifs-root/fpga, the unit boots the **Emergency IFS** (`ifs-emg`,
  `fpga-emg` are in the package) to restore the app; if ifs-emg is also dead the screen stays black and recovery is
  serial boot (`boot 780000`, adapter needed). Our cards flash **nothing**, so they cannot corrupt ifs-root/efs.
- Audi TSB (K0942, supersedes K0814): the screen can stay blank for long periods during a real update; blank > 20 min
  → dealer/ODIS (TAC). Flash layout: dspl1236 FIRMWARE_UPDATE_FORMAT.md.

### Enabling the green menu (coding 5F) — the zero-risk alternative
VCDS/OBDeleven on address **5F**: pre-facelift Adaptation channel 6 = 1; C7 facelift Security Access `S12345` →
Adaptation "Developer Mode" = Enabled. No MMI restart, no card, no brick risk.
Source: https://www.vag-coding.net/audi/a6-c7/a6-c7-activate-mmi-3gp-hidden-menu/

---

## 3. What OEMUnlocker mods are realistically possible on 3G+ HN+

| Mod | On 3G+ HN+ | Why / how (evidence) |
|---|---|---|
| **Green engineering menu enable** | **POSSIBLE (built, untested)** | `sqlite.xml` key 4100 (Engineering Menu Activation) / 4103 (CPU-mem statusline), namespace 4, copied to `/HBpersistence` by the update script. Stock = `status="invalid"` value 0. Also via VCDS 5F. `MU9498/tools/sqlite.xml`; `postUpdateScript`; DrGER2/MMI3G-GEM-Enable. |
| Custom start/splash logo | POSSIBLE (semi-manual) | 800×480 PNG imported through the green-menu `carcodingvehicle` screen; our card carries the PNG. vag-coding.net A7 start-logo. |
| Hidden features by coding (VIM, battery/TPMS/suspension/footwell/CD-rip/standby/mic, BT/NAD menus) | POSSIBLE (VCDS/GEM, not our card) | VIM = 5F security code → Adaptation ch 48 = 255; rest via GEM `carcodingvehicle`/`carmenuoperation`. Documented as coding notes, not a file mod. |
| Text / label renames | POSSIBLE later | text is `/lsd/texts.jar` (a jar, not `lang_data.zip`); a 3G+ texts patcher is **not built yet**. |
| Picture / icon replacement | POSSIBLE later | loose files under `/lsd/images` (`-DImageRoot`), a file swap; the 3G+ image step is **not built yet**. |
| Custom scripts on the unit | POSSIBLE (route-dependent) | once any script runs (SWDL finalScript, or copie_scr.sh), it is root ksh. |
| Own pages / buttons, touch-pad 1–6, star button, DS1 app | POSSIBLE only after a Java (d4) port | the d4 class names exist (`TouchPadController`, `WheelButtonEvent`, `SoftKeyWidgetD4`) but our jar must be re-coded against d4; **not built**. `RunnableEvent` (popup suppression) has no 3G+ equivalent yet. |
| **Virtual-cockpit gauges / cockpit video** | **NOT POSSIBLE** | cluster is a text/menu display (DDP2, `CombiMenu`/`CombiTextElement`), not a raster/video surface. No H.264 path. |
| **Customize Car (paint/wheels/3D look)** | **NOT POSSIBLE** | no Kanzi, no `content.kzb`, no 3D car scene to restyle. |
| **FEC / SWaP via our route** | **NOT POSSIBLE (different mechanism)** | 3G+ feature activation is the RSA-signed FSC system (`vdev-logvolmgr`), separate from OEMUnlocker's MHI2 FEC route. |
| HUD free text / MENU-key reassign | NOT POSSIBLE | same hardware/firmware limits as on MHI2. |

---

## 4. Deliverable contents (`firmware/HN+_US_AU3G_K0942/`)

- `profile.json` — schema `oemu.fw/1`, `platform:"mmi3gplus"`, release/variant/region, devices, **`install_route{}`**
  (the metainfo2 CRC algorithms, the engineering-menu sqlite keys, the proc_scriptlauncher note, the honest
  hardware-result note), `hmi{}`, key-file sha256, `differences[]`.
- `unit/` — stock files at their unit paths: `MU9498/{finalScript,preUpdateScript,postUpdateScript}` (genuine Audi
  ksh), `tools/sqlite.xml` (the GEM activator), `lsd/lsd.sh` (string-sliced from efs-system),
  `HBpersistence/engdefs/{System,WLAN,NavEngineering}.esd`.
- `inventory/{files.tsv,images.tsv,ifs-root_list.tsv}`.
- Tool: `firmware/tools/make_profile_3gplus.py <update folder> HN+_US_AU3G_K0942` remakes all of the above.

Open items: `ifs-root.ifs` is LZO-packed (the generic `ifs_extract.table()` found 0 entries — `proc_scriptlauncher`
was not sliced this run; it lives in ifs-root and can be pulled with the HN+R `unifs.py` approach). The `copie_scr.sh`
decode key is still unknown (third-party decoder exists; needs user approval).

---

## 5. Install route chosen for OEMUnlocker, and the card (installer/CARD_3GPLUS.md, card3g/1)

Chosen primary route: **a structurally real SWDL package that flashes no component and whose `finalScript` only runs
`oemunlocker/install_3gplus.sh`.** metainfo2 is `[common]`-only with correct CRC32 `MetafileChecksum`/`finalScriptCRC`.
Lowest-risk route (nothing is flashed, so ifs-root/efs cannot be corrupted) and no third-party code. Its one unknown —
whether a locked unit runs the finalScript with no component — is exactly what the **probe card** tests. If the probe
shows the finalScript does not run, the fallback is the community `copie_scr.sh`/`proc_scriptlauncher` route (needs a
third-party decoder → user approval) or plain VCDS 5F for the green menu.

Three card kinds (`build_3gplus.py`): **probe** (reads version/variant, lists `/lsd` + engdefs, logs to the card,
changes nothing), **install** (`--gem on` enables the green menu via our `sqlite.xml`; `--splash PNG` carries a start
logo; every changed file is backed up on the unit under `/HBpersistence/oemunlocker/backup/` and copied to the card),
**uninstall** (restores every backed-up file, removes OEMUnlocker state). `check_3gplus.py` verifies the card on the PC;
`installer/tests/test_3gplus.py` proves probe-changes-nothing, the GEM round-trip, file backup/restore, SUM-tamper
refusal and release-mismatch refusal on dash + bash. Shell rules kept: no `set -e` with `[ ] && x`; `if/then/fi` only;
absolute paths; busybox/ksh-safe (no `tr`/`stat`/`cmp`/`sha256sum`/`mktemp`); `mount -uw` on the read-only 3G+ fs;
state on the writable `/HBpersistence`.
