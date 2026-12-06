# FEC / SWaP feature codes

<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->

The machine-readable list is `FEC.json` (35 codes). This page explains it and how the codes get onto a unit.
Every code and every fact here comes from the files in M.I.B. 3.6.0 (`reference/M.I.B._More-Incredible-Bash-3.6.0/`) and
3.8.0 (`downloads/github/`), and from the M.I.B. wiki (`downloads/github-wiki/`).
Where we add our own opinion it says **OEMUnlocker note**.

## 1. What a FEC is

A FEC (Feature Enabling Code, VW Group "SWaP") is an 8-digit hex number. The unit unlocks a function (CarPlay,
navigation, lifetime maps …) only when the code is in `FecContainer.fec` **with a valid VW signature** for that unit
(VCRN + VIN). Codes we add cannot be signed by us. They only work on a unit whose signature check is patched.
M.I.B. does that by flashing a pre-patched `ifs-root-stage2` image (its "Patch ifs-root" menu item).

## 2. Codes for Audi C7 / C7.5 (MHI2 AU57x)

These are exactly M.I.B.'s own Audi defaults (`patches/addFec/Audi/US|ER/addFecs.txt`, the green "M.I.B. Standard"
cells in `FEC List.pdf`):

| Code | Function | US K3341 / K3324 | ER K3663 | Extra hardware / 5F |
|---|---|---|---|---|
| 00060800 | Apple CarPlay | yes | yes | not stated in source (see note) |
| 00060900 | Google Automotive Link (Android Auto) | yes | yes | not stated in source (see note) |
| 00070200 | SDS voice control for navigation | yes | yes | not stated |
| 023100EE | Audi NAR Maps - Lifetime | yes | no | no |
| 023000EE | Audi EU Maps - Lifetime | no | yes | no |
| 00030000 | AMI Enable | yes | yes | usually already present |
| 00040100 | Navigation | yes | yes | usually already present |
| 00050000 | Bluetooth Enable | yes | yes | usually already present |

Also marked for Audi in the source but **not offered**: 00060300 Mirror Link (discontinued on Android, footnote 3),
00060B00 Baidu Carlife (China only), 023200EE Audi China maps, 00070400 ICC (expected but untested, needs extra
hardware and a 5F dataset, footnote 1).

**OEMUnlocker note (unverified):** the FEC list does not say whether a C7 that left the factory without the Audi
smartphone interface also needs 5F coding or USB hardware for CarPlay / Android Auto. Until a car proves it, the app shows
the FEC feature as `BUILT_UNTESTED` and says "may also need coding".

Region: the map code must match the train region (US → 023100EE, ER → 023000EE). M.I.B. `apps/settrain` can convert
any AU57x unit to `MHI2_ER_AU57x_K3663`; after that, the EU code applies.

Codes in a factory container that are not in the list (for example a 0231xxxx map code with a different suffix) are
shown as "unknown" by `tools/fec_tool.py`. We do not guess their meaning.

## 3. Where the files live on the unit

(From `apps/addfec`, `apps/fecel`, `apps/restore`, `apps/backup`, `apps/launcher`.)

| Path | What |
|---|---|
| `/net/rcc/mnt/efs-persist/FEC/FecContainer.fec` | live container the unit reads |
| `/net/rcc/mnt/efs-persist/FEC/ExceptionList.txt` | exception list (old patch method) |
| `/net/rcc/mnt/efs-persist/FEC/IllegalFecContainer.fec`, `WithdrawnFecContainer.fec` | rejected codes; the M.I.B. launcher deletes both on install |
| `/net/rcc/mnt/efs-system/backup/FEC/` | factory copy (M.I.B. "FECs from factory") |
| SD: `backup/<MU>-<TRAIN>-<FAZIT>/FEC/` and `.../FEC/backup/` | M.I.B. backup of efs-persist and efs-system copies |

## 4. FecContainer.fec format

Worked out from `apps/addfec` (parser `ParseFecs` / `ParseSingleFec` / `ParseMultiFec`, builder `BuildFec`) and
checked against one real factory file (structure only; that file is private and is not copied anywhere).
All offsets in bytes.

```
header   u32 LE  number of entries (M.I.B. allows up to 254)
entry*   u32 LE  signed_len  (171 = 0xAB for type 1102; 35 + 4n + 128 for type 1107)
         signed part (signed_len bytes):
           type 1102 (one code):                     type 1107 (n codes, factory style):
             2  11 02                                  2  11 07
             4  code, big endian                       4  FF FF FF FF (meaning unknown)
             6  VCRN                                   6  VCRN
            17  VIN (ASCII, space padded)             17  VIN
             1  00                                     1  00
             4  date, unix time, big endian            4  date, unix time, big endian
             9  00 …                                   1  n
           128  RSA signature                       4*n  codes, big endian
                                                     128  RSA signature
         trailer (not signed):
             u32 LE number of codes (1 or n), each code as u32 LE, then 01000000 03000000 FF000000
```

An entry M.I.B. adds has VCRN `03FFFFFFFFFF`, the VIN copied from the first entry (or from the car), the unit's
`date -t` time, and a signature of 128 × `FF`. That is why it only works on a patched unit.

## 5. How a code is added safely (the M.I.B. method)

1. **Back up first.** M.I.B. does a backup on install and in "Patch ifs-root" (`apps/backup -a`). Patch refuses to run
   if the EEPROM and RCC backups are missing. Keep the whole `backup/` folder of the card on the PC. It contains the
   unit's FEC folder, EEPROM, datasets and the stock `ifs-root-part2` image. It is the user's private data. It is
   never put into an OEMUnlocker package.
2. **Patch the ifs-root** with the pre-patched image for the exact train + MU (`patches/<TRAIN>_<MU>_PATCH/`).
   It is not in the M.I.B. bundle (see STATUS "Needs approval"). M.I.B. checks the stage-2 header size and refuses
   unknown or already-patched images.
3. **Write `patches/<TRAIN>_<MU>_PATCH/addFecs.txt`**, one 8-hex code per line, LF (`tools/fec_tool.py addfecs`
   writes it and only allows codes from FEC.json).
4. GEM → M.I.B. → "Add new Fecs to FecContainer.fec" (`esd/scripts/fecel.sh`). This lists the codes, then
   `addfec -a`. That reads the container (backup copy first, then efs-persist, then efs-system), keeps every original
   entry byte for byte, appends one new 1102 entry per code that is not there yet, and fixes the count. It copies the
   result to efs-persist, re-copies the ExceptionList (see below), then lists the codes again.
   "Patch ifs-root" also runs this step at the end.
5. Never edit the container with WhatTheFec or any tool that rewrites it. The M.I.B. README says that breaks the
   signatures of the factory entries.

**ExceptionList landmine** (wiki page "ExceptionList BUG", saved in `downloads/github-wiki/`): units patched before
April 2021 often used the ExceptionList method. Mainly on Audi, the unit then freezes after a cold boot and reboots
every 60 s. Wiki quick fix over telnet/UART within ~50 s of boot: `rm /mnt/efs-persist/FEC/mmx_fec_ids.bin`.
Permanent fix: run "Add new Fecs to FecContainer.fec". It puts the stock EL back and moves the unit to the
FecContainer method.
- In 3.6.0, `fecel -el` copied `ExceptionList.txt` from the patch folder if one was there, otherwise from the unit
  backup.
- In 3.8.0, `fecel -el` checks the unit's EL against two stock SHA1s. If the EL is custom, it puts back the stock
  `patches/EL/ExceptionList_RSDB.txt` (MHI2) and ignores the patch folder.

**OEMUnlocker rule:** never put an `ExceptionList.txt` in the patch folder.

## 6. How to undo

| Goal | M.I.B. menu item | What it does |
|---|---|---|
| Remove the added codes | "restore FecContainer.fec from backup" (`restore -fecrestore`) | copies `backup/.../FEC/backup/FecContainer.fec`, otherwise the efs-system factory copy, back to efs-persist |
| Remove the patch completely | "Revert to ifs-root-stage2 from backup" (`flash -r`) | flashes the stock stage-2 image from the card backup, then `fecel -b` puts the backed-up FecContainer and ExceptionList back, then reboots |

Both need the card's `backup/` folder from step 1. Keep it.

## 7. Per-train status (2026-12-05)

| Train | Patch folder name | Pre-patched ifs-root available to us | Map code |
|---|---|---|---|
| MHI2_US_AU57x_K3341 (MU1426) | `MHI2_US_AU57x_K3341_MU1426_PATCH` | **no**: not in the M.I.B. release; mib.mibsolution.one down (HTTP 530) | 023100EE |
| MHI2_US_AU57x_K3324 (MU0925) | `MHI2_US_AU57x_K3324_1_MU0925_PATCH` (exact train string to be confirmed on a unit) | **no**, same reason | 023100EE |
| MHI2_ER_AU57x_K3663 (MU1425) | `MHI2_ER_AU57x_K3663_MU1425_PATCH` | **no**, same reason | 023000EE |

All three trains are in M.I.B.'s compatibility table (3.6.0 and 3.8.0 carry the same "v3.3.0" table). M.I.B. 3.8.0 also
has an "EXPERT USE ONLY" `apps/patch_prep -create`. It builds FEC/CP patched stage-2 images from a stock image with
`apps/sbin/patcher` and `mod/patch_pattern/*.pattern`. It is not in any GEM menu, and its database is named for MHIG
(MIB1). We don't use it or recommend it; listed for completeness. Details in `downloads/SOURCES.md`.

## 8. What the user does (steps the app shows)

1. **Download M.I.B.** from https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases (recommended V3.8.0,
   "Source code (zip)"). Unzip it on the PC.
2. **OEMUnlocker checks it**: every file against `downloads/github/M.I.B._More-Incredible-Bash-V3.8.0.files.sha256`.
   If anything differs, it warns and stops.
3. Copy all M.I.B. files to the root of an empty FAT32 card (its own card, not the OEMUnlocker card).
4. Get the patch package for your train + MU from the M.I.B. patch collection (https://mib.mibsolution.one). Put the
   folder at `patches/<TRAIN>_<MU>_PATCH/`. Without it, codes do nothing.
5. **OEMUnlocker writes `patches/<TRAIN>_<MU>_PATCH/addFecs.txt`** for your train (US: CarPlay, Android Auto, SDS-nav,
   023100EE; ER: the same with 023000EE). It never writes an ExceptionList.
6. Car: external power on. Card in SD1. Red menu → Update → "FREE for all - M.I.B. Launcher V1.2" (3 reboots). Then GEM
   → m.i.b → run the SVM fix. If M.I.B. is already installed, skip this step: just insert the new card (wiki "Update").
7. GEM → m.i.b → Patch ifs-root. It makes a full backup first, then flashes and adds the codes. Do not interrupt it.
8. Copy the card's `backup/` folder to the PC and keep it (needed for undo, section 6). It is private: never share or
   upload it.
9. Check the codes with GEM → "List FECs from FecContainer.fec", or in the app with your backup's FecContainer.fec.

## 9. How OEMUnlocker uses this

- OEMUnlocker does **not** bundle M.I.B. The Patchers page links to the GitHub releases page with version, licence and
  credits. The app checks the user's download and writes `addFecs.txt`. Nothing is added to `plan.txt`, and nothing
  about FECs goes into the OEMUnlocker package.
- `tools/fec_tool.py` reads a user's own `FecContainer.fec` on the PC. VIN and VCRN are never shown or stored.
- hw_status: FEC feature `BUILT_UNTESTED`. No code has been added on any of our cars yet. Blocked on patch
  availability.
