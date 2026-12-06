# Third-party patchers — catalogue

<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->

Machine-readable: `CATALOG.json`. Licence page data for the app: `LICENSES/index.json`. Risks: `THIRD_PARTY_RISKS.md`.
**OEMUnlocker bundles no third-party patcher** (user decision 2026-12-05). `reference/` holds unchanged copies for our
own reading only, with sha256 lists. It is never shipped and never put on a card. `downloads/` holds approved downloads
(see `downloads/SOURCES.md`).

| Patcher | Version | Author(s) | Licence | In OEMUnlocker | Patchers page |
|---|---|---|---|---|---|
| M.I.B. - More Incredible Bash | 3.8.0 (latest), 3.6.0 reference | MIBonk, MIB-Wiki (+ Duke, catatonicChimp) | GPL-2.0-or-later | **external link**: user downloads, app verifies + writes addFecs.txt | link + licence + credits |
| MIB2 High toolbox (jilleb) | 4.1A | jilleb / Chillout | MIT | reference only | link + licence |
| Audi-MIB2-Toolbox / MLB_Toolbox | master, MLB 1.12 | superkolos | CC0-1.0 + GPL-2.0 | no | link + licence |
| Dorothy | 0.3.0 | mrfix | none stated → all rights reserved | no | link only |
| MMI Individualisierungen / 3D_IMAGE_CHANGE | ? | ? | none | no | not listed (3G+ only) |

## M.I.B. - More Incredible Bash

- **Download (what the app shows):** https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases. Latest V3.8.0
  "CarPlay Maps VC omonob (QCDWJ) Edition" (2026-10-07). It has no attached assets; use "Source code (zip)".
- **Verify:** `downloads/github/M.I.B._More-Incredible-Bash-V3.8.0.files.sha256` (318 files, made from our approved
  download). The app checks the user's unzipped files against it.
- **Reference:** `reference/M.I.B._More-Incredible-Bash-3.6.0/` (unchanged 3.6.0 from the local zip, without the user's
  private `backup/MU1426-…` data). Not shipped.
- **What:** green-menu (GEM) toolkit for Harman MHI2/MHI2Q (3.8.0 also MHIG). Install via the SWDL update menu (3
  reboots; clear SVM after). Backup, ifs-root patch (CarPlay/FEC), FEC add/list/restore, revert, train/region
  conversion, language, VIM, ambient, subwoofer (5F internal amp only), TMC, SSH, Wi-Fi and more.
- **3.8.0 vs 3.6.0 (for us):**
  - addfec falls back to its own `patches/addFec/MHI2/<BRAND>/<REGION>/addFecs.txt`. For Audi ER that list is longer
    and includes ICC, which needs hardware. So the app always writes its own patch-folder addFecs.txt.
  - `fecel -el` restores the stock ExceptionList when it finds a custom one.
  - New expert-only `patch_prep` (not in the menu).
  - Same FEC list, compatibility table and container format.
- **Trains:** the compatibility table lists `MHI2_US_AU57x_K3341_MU1426`, `MHI2_US_AU57x_K3324_1_MU0925` and
  `MHI2_ER_AU57x_K3663_MU1425`. **No pre-patched ifs-root for any of them is in the release, and the official patch
  collection (mib.mibsolution.one) was down on 2026-12-05 (HTTP 530).**
- **Our cars:** the user's K3341 unit has M.I.B. 3.6.0 installed (2026-11-22). Its ifs-root is not patched.
- **Risks:** bricking on power loss during flash, the ExceptionList boot loop (old method), the install deletes
  Illegal/Withdrawn FEC containers, the card must stay in SD1, the card `backup/` becomes private data.

## MIB2 High toolbox 4.1A (jilleb)

- https://github.com/jilleb/mib2-toolbox. Reference copy `reference/mib2-toolbox-4.1A/` (from local
  `MIB2.Toolbox.V4.1.zip`). MQB-oriented; its `copy_fec.sh` copies a container raw. **Reference only, never shipped.**

## Audi-MIB2-Toolbox / MLB_Toolbox (superkolos)

- https://github.com/superkolos/Audi-MIB2. Legacy: it needs a D-Link root shell + 5F developer mode and bundles
  M.I.B. 1.11 and Audi graphics/sounds. Not copied, not shipped. Link only.

## Dorothy 0.3.0 (mrfix)

- https://github.com/mrfixpl/Dorothy. A PC CLI for `.kzb` / `.canim` / MST2 `.boot` / atlas. Not a unit patcher.
  **No licence**: link only.

## MMI Individualisierungen / MMI 3D_IMAGE_CHANGE

- Unknown author and licence. Appears to target MMI 3G/3G+. Not shipped. Revisit for HN+R.
