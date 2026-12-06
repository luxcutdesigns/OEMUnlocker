# Third-party items that are not ours — risks

<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->

Rule for every team: **items marked READ-FROM-UNIT are never put in the app installer, the website or a card made
for someone else.** The app and emulator read them from the user's own firmware/unit (`firmware/<TRAIN>/unit/`,
which the setup wizard makes on the user's PC).

| Item | Owner | Where we saw it | Rule |
|---|---|---|---|
| Audi Type fonts (AudiTypeSemiExt, …SemiExtBold), LT Univers Arabic | AUDI AG / foundries | unit `/mnt/app/eso/hmi/fonts/`, `work/firmware_extract/app70/eso/hmi/fonts/` | READ-FROM-UNIT. The app UI uses a free font. |
| Audi HMI pictures, skins, car models, startup screens (.canim), sounds, texts (content.kzb, lang_data.zip) | AUDI AG / Harman / e.solutions | `firmware/<TRAIN>/unit/`, `sandbox/web/hmi/*` | READ-FROM-UNIT. A card may carry a file the builder made from the user's own unit, for that same unit only. |
| Audi rings, model names as logos | AUDI AG (trademarks) | app art | Use names as plain text only ("for Audi C7"); no logos. |
| Dyno Spectrum / DS1 marks, wordmark, wizard images, cockpit picture | Dyno Spectrum (trademark owner) | `shared/art/ds_mark_white.png`, `shared/art/ds1_tile_870x.png`, `shared/art/wiz_dynospectrum_*.png` | PERMITTED: Dyno Spectrum gave Realslow.7 permission (2026-12) to use the DS mark in OEMUnlocker, which is made to work with the DS1. Only for the DS1 app tile/icons; not a licence to reuse it elsewhere. |
| Audi GEM jar (`de.audi.gem`) | AUDI AG / Harman | M.I.B. `mod/gem/GEM412`; jilleb toolbox `Custom/GEM/GEM.jar` | Not shipped by us. Inside the M.I.B. release the user downloads; never passes through us. |
| Harman/QNX tools (sha1sum "Harman Infotainment Division", flashit, flashlock, flashunlock, updatePersistence, dumb_persistence_reader, pc, …) | Harman / QNX | M.I.B. `apps/sbin` | Inside the M.I.B. release the user downloads only. |
| MHI2 password list PDF, compatibility table PDF (root credentials per train) | M.I.B. team (collected) | M.I.B. root | Inside the M.I.B. release only. We do **not** copy passwords into our own data (CATALOG keeps the train names only). |
| VW/Skoda skin deltas (`mod/images/*/images.mcf.delta`), POG11 pictures | VW Group | M.I.B. `mod/images` | Inside the M.I.B. release only. |
| VW/Porsche/Seat splash `.canim`, Seat skins | VW Group / Porsche | jilleb toolbox `Custom/Splashscreen`, `Modifications/Graphics` | Toolbox not shipped. |
| Audi graphics and "heartbeat" sounds | AUDI AG | Audi-MIB2-Toolbox (`Graphics/`, `Heartbeats/`) | Not vendored, not shipped. |
| OpenSSH 5.2 / OpenSSL 1.0.2j binaries | OpenBSD / OpenSSL | jilleb toolbox `Toolbox/apps/sshd` | Old and with known security holes. Not shipped. |
| Dorothy 0.3.0 | mrfix | `Mib Mods/Dorothy-0.3.0` | No licence → do not redistribute. Link only. |
| MMI Individualisierungen / 3D_IMAGE_CHANGE | unknown | `Audi mods/` | Unknown licence → do not redistribute. |
| User's own unit data (VIN, FAZIT, EEPROM, shadow files, FecContainer.fec, datasets) | the car owner | M.I.B. card `backup/` (e.g. `MIB MORE INCREDIBLE BASH 3.6.0 With backup/backup/MU1426-…`) | Never in a package, never in `reference/` or `downloads/`, never in examples. `fec_tool.py` masks VIN/VCRN. |

## The M.I.B. bundle decision

**Decided by the user on 2026-12-05: M.I.B. is not shipped.** The user downloads it from GitHub. The app checks it
against `downloads/github/M.I.B._More-Incredible-Bash-V3.8.0.files.sha256` and writes only `addFecs.txt`. So no OEM
file from the M.I.B. release passes through OEMUnlocker. `reference/` and `downloads/` stay internal and must never go
into an installer, repo or website.
