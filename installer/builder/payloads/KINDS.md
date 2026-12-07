# Payload kinds (inputs and what the builder makes)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Interface: `__init__.py` (`make(changes, ctx)` per kind). Every maker starts from the STOCK file of the plan's train
(`ctx.fw.path`), writes only under `ctx.work_dir/payload_<kind>/<unit path>`, is byte-for-byte deterministic and
raises `PayloadError` with a clear message when an input cannot be applied. Plan numbers are integers only
(canonical JSON, PLAN_OPS.md section 1), so every colour / angle parameter below is an integer.
Tests: `installer/tests/test_payloads.py` (real stock files; text, carlook and font on K3341, K3324 and K3663; plain `py -3 tests/test_payloads.py` works without pytest).

## text -> ONE `/mnt/app/eso/hmi/lsd/jars/lang_data.zip` (644)

```json
{"edits": [{"table": "HMICarMIBHigh3D", "id": 226, "text": "RS", "expect": "Dynamic"},
           {"table": "HMICarMIBHigh3D", "lang": "*", "id": 1414, "text": {"fr_CA": "RS", "*": "RS Mode"},
            "expect": {"en_US": "Dynamic"}}]}
```
- By CONTENT only (ARCHITECTURE.md section 8): `table` = folder in `resources/`, `id` = index in
  `strings_<lang>.data` (HMI text id = module * 10000 + index), looked up in THIS train's own lang_data.zip. No byte
  offsets, nothing carried from one train to another (K3324's entries sit at other offsets, K3663 has 17 languages).
- `lang`: `"*"` (default) = every `strings_*.data` of the table in this train (K3341/K3324: en_US es_MX fr_CA;
  K3663: ar_SA cs_CZ de_DE en_GB en_SA en_US es_ES es_MX fr_FR it_IT nl_NL pl_PL pt_BR pt_PT ru_RU sv_SE tr_TR),
  or one `xx_YY`.
- `text`: a string (all those languages) or a `{lang: text}` map with optional `"*"` fallback; a language with no
  value in the map is left unchanged (reported as "not given"). The given text is written as is.
- `expect` (optional): string or `{lang: text}` map (`"*"` fallback), compared case-insensitively with the stock text
  (K3663 en_GB #226 is `dynamic`, K3341 fr_CA too); a mismatch in any language refuses the change.
- Report: `work_dir/text_report.json` (`oemu.textreport/1`): one line per change/table/language/id with stock text,
  new text and status `changed` / `same as stock` / `not given`.
- All text changes of the plan are merged; the same (table, lang, id) set to two different texts = refused.
- New zip: stock entry order, untouched entries copied RAW (byte-exact local header + data), edited entries keep
  their stock local header fields except CRC/sizes, same compression method (deflate level 9, raw), central
  directory and EOCD from stock with new offsets. Edits equal to stock leave the entry raw (output == stock).
- `checksum_lang_data.md5` is never touched: the HMI integrity checker in lsd.jxe compares that entry with its
  built-in md5 (`version.properties` `checksum_lang_data`, strings "lang_data.zip MD5 differs from builtin MD5"),
  not the data files; the old in-place rename (build_lang_patch.py) passed on the car the same way.
- Verified after writing: zip CRCs, entry list and metadata, every other entry identical, only wanted strings differ.

## picture -> the stock picture file (644)

```json
{"target": "/mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/8702.png", "file": "icons/ds1_menu.png"}
```
- DS1 MENU tile (2026-12-06): the app planner adds 8702 (normal), 8703 (dark, grey+alpha stock) and 8704 (selected)
  from `shared/art/ds1_tile_870x.png` (our DS mark, 75x62 = the stock size on K3341/K3324/K3663) when the plan has the
  DS1 app with launch_mode=app. These ids are shared with Audi connect, so its globe is replaced wherever it shows.
- HMI pictures are plain PNG files `/mnt/app/eso/hmi/lsd/images/<Skin>/<id>.png`. K3341 evidence: all 3459 are
  8-bit non-interlaced, colour type 0 grey (1491), 4 grey+alpha (1097), 6 RGBA (866), 2 RGB (5); 3150 have only
  IHDR/IDAT/IEND.
- Input: an 8-bit non-interlaced PNG (grey, RGB, palette, grey+alpha, RGBA). 16-bit, 1/2/4-bit and Adam7 inputs are
  refused ("save as 8-bit non-interlaced RGBA").
- Output: same width/height and colour type as the stock file; IHDR + one IDAT + IEND (stdlib encoder `_png.py`).
- Refused on purpose: other width/height (no resize rule), colour into a grey stock picture, transparency into a
  stock picture without alpha, a target that is not a stock `.png` under `images/`, two changes for one target.

## carlook -> ONE `/mnt/app/eso/content.kzb` (644)

```json
{"recipe": "angle", "params": {"deg": 8}}
```
All recipes write IN PLACE on a copy of the stock kzb (same size, same directory; checked after writing).
Overlapping writes with different bytes from two changes are refused. Runs in < 1 s.

| recipe | params | writes | source / evidence |
|---|---|---|---|
| `angle` | `deg` int -180..180, not 0; `scope` `"AU573"` (default: A7/S7/RS7, 6 scenes, 18 nodes) or `"all"` (18 scenes) | `Transformation` of every CarLocator placeholder in the CharismaView scenes = R_y(deg) x stock 3x3, translation kept | build_angle_patch.py; output for deg 8 equals its set lines byte for byte (checked) |
| `paint` | `rgb` [r,g,b] 0..255; `ambient_pct` (default 15); `materials` optional list of `*_PA_Paint` names (default all 9) | Diffuse = rgb/255, Ambient = rgb/255 x pct%, alpha kept | old Car look CarLook.diffuse()/ambient() (PAINT sites = these materials' Diffuse/Ambient) |
| `caliper` | `rgb`; `ambient_pct` (default 30) | material `A3RubberNew` Diffuse / Ambient (callipers of the 20-spoke and twin-spoke wheels, and anything else using that material) | old CarLookTable group 4 sites 297553 / 297521 = this material's Diffuse / Ambient |
| `material_colour` | `material` (unique material name), `prop` Ambient/Diffuse/SpecularColor, `rgb`, `alpha` optional 0..255 | that one 4-float property | generic form of the two above |
| `kzb_png` | `name` (kzb path of a PNG resource, e.g. `/Resource Files/Images/WizardIcons/Main Wizard/MWOnline.png`), `file` (PC PNG, same size) | the PNG, re-encoded in the stock colour type and padded to the stock byte size with a private `prVt` chunk; too big = refused | build_ds1_icon_patch.py / build_overlay_patch.py (note: the 3D MENU tiles are filled at run time from HMI pictures 8702-8704, so MWOnline itself does not show on the car) |

Unknown recipe = PayloadError. Not ported (needs more than an in-place value write, or relies on the old
ClusterMap jar's tables): rim finish choices, seat/steering tint (`carpaint -t`), livery atlas (ETC1), body/rim
mesh swaps. All three trains' stock content.kzb are identical (same bytes), so offsets hold for K3341/K3324/K3663.

## jar -> `/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar` (644, LSDJAR)

`{}` or `{"file": "...", "target": "/mnt/app/eso/....jar"}`. Default file `oemunlocker/unit/out/OEMUnlocker.jar`.
Copied byte for byte. Refused: not a zip; any entry path containing `clustermap` (any case; covers
`local/clustermap/*` and `ClusterMapGate*`), `libgal_hook`, `gal_dualscreen`, `stream-player`, `enable_hook.sh`,
`disable_hook.sh`, `lsd_jar.sh`; `MenuFactory`/`SetupPage`/`DriveSelect` classes under `local/`; a sidecar
`<jar>.json` whose `sha256` does not match (stale build) or whose `mark` is not `7.wolslaeR`.

## config -> `/mnt/app/eso/oemunlocker/conf/<name>` (644)

```json
{"name": "touchpad.conf", "content": {"FIELD1": "rsfocus", "SWIPES": true, "BTN_STAR_CODES": [50, 51]}}
```
Location from `unit/CONFIG_FORMATS.md` section 1 ("Installed location (unit)"); `target` may override.
Exactly one of `content` / `file`.
- `*.conf` + object: KV lines `KEY=value` in sorted key order; keys `[A-Z0-9_]+`; true/false -> 1/0; lists ->
  blank-separated; no line breaks in values.
- `*.json` + object/array: JSON (sorted keys, indent 1, UTF-8) after the magic line; must parse.
- string or file: taken as text.
Always: first line `7.wolslaeR` (added unless already there), UTF-8 without BOM, LF, final LF, <= 256 KiB.

## font -> `/mnt/app/eso/oemunlocker/cockpit_font.bin` (644)

`{}` or `{"target": "/mnt/app/..."}`. The cockpit font is never shipped (ARCHITECTURE.md section 8): it is made at
build time from THIS train's own `/mnt/app/eso/hmi/fonts` (Audi Type ttf files in the firmware profile) by
`<python> -I oemunlocker/cockpit/tools/mkfont.py <fonts dir> <out>` (format: see that tool). PayloadError when
Pillow is missing (named in the message), the tool or the fonts are missing, or the tool fails.
Deterministic for one Pillow/FreeType version (checked by the test); another Pillow version may rasterise differently.
The app planner (2026-12-06) adds one font change (`{"target": "/mnt/app/eso/oemunlocker/cockpit_font.bin"}`) when the
plan has the cockpit gauges and this train's profile has both Audi Type ttf files and Pillow is installed; else it
leaves the font out with the reason (the runtime then draws with PlainFont).

## file -> any unit path

`{"file": "...", "target": "/mnt/app/...", "mode": "644"}` (mode default 644, 3-4 octal digits). Raw copy.
A `.sh` target with CR bytes is refused (unit shell needs LF).

`{"stock": "/mnt/app/...", "target": "/mnt/app/..."}` (2026-12-06): instead of a PC file, the bytes of ANOTHER stock
file of this plan's own train (`ctx.fw`). Used for the MENU label fix on cars without Audi connect: the with-online
twin `.wlc` is PUT over the NoOnline `.wlc` in `/mnt/app/eso/hmi/lsd/WizardLayoutConfigurations/` (normal PUT with
backup, so uninstall restores stock). When source and target are both `.wlc` files there, their serialized
`numberOfItems` must match (K3341/K3324/K3663: 9/9 for mainGroups7NoOnline->8, 6NoTelNoOnline->7NoTel,
6NoNaviNoOnline->7NoNavi, 7NoOnlineWiInfo->8NoChargeWiInfo; 13/13 for 7NoAsiaNoOnlineASI->8NoAsiaASI), else refused.

## Common refusals
Unit paths must match PLAN_OPS.md section 2 (`/mnt/app/...`, no `..`, `//`, trailing `/`) and are never inside
`/mnt/app/oemunlocker/`. Unknown input members are refused (strict). Two changes making the same target are refused.
