# OEMUnlocker MMI 3G+ card format and ops (installer contract, card3g/1)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

The MMI 3G+ platform (Harman HN+/HN+R, K0942, Renesas SH-4 / QNX 6.3 / IBM J9 d4) is NOT the MHI2 platform. It has
no app.img/QNX6 `/mnt/app`, no Kanzi, no `skipCheckSignature` SWDL bypass. This file defines the separate 3G+ card.
Implemented by `builder/build_3gplus.py`, `builder/check_3gplus.py`, `unit/install_3gplus.sh`, `unit/sum3g.awk`.
See `firmware/HN+_US_AU3G_K0942/REPORT.md` for the platform facts and the honest UNTESTED status.

## 1. The card is a real SWDL package that flashes nothing
```
<card root>/
  metainfo2.txt          LF. [common] ONLY: release, vendor, variant, region, finalScript="./finalScript",
                         finalScriptName, finalScriptCRC, finalScriptMaxTime="600", skipEraseOrphanedImageHeaders,
                         MetafileChecksum. NO device/component section -> the unit flashes NOTHING.
  finalScript            our /bin/ksh (LF only). Finds the card, runs oemunlocker/install_3gplus.sh.
  oemunlocker/
    plan3g.txt           header + ops + SUM (schema oemu.card3g/1)
    install_3gplus.sh    the on-unit installer (probe|install|uninstall)
    sum3g.awk            pure-awk sha256 SUM checker (sha256.awk with the card3g/1 schema)
    payload/...          the files PUT by the plan
    backup/ logs/        made on the car
  DS1_logs/              empty (project rule)
  PROBE.txt | UNINSTALL.txt   mode marker (absent = install)
```

## 2. Checksums (VERIFIED against the genuine HN+_US_AU3G_K0942_6 package)
- `finalScriptCRC` = zlib CRC32 of the finalScript bytes (lowercase hex, no leading zeros).
- `MetafileChecksum` = zlib CRC32 of metainfo2.txt with the whole `MetafileChecksum` line removed.
- CRC32 = reflected poly 0xEDB88320, init/xorout 0xFFFFFFFF (= Python zlib.crc32).
- `plan3g.txt` SUM = `sha256("7.wolslaeR" + canonical({"lines":[...],"schema":"oemu.card3g/1"}))`, same canonical
  form as card/1 (`lib/oemuplan.canonical`), checked on the car by `sum3g.awk` and on the PC by `check_3gplus.py`.

## 3. plan3g.txt (LF, ASCII, one op per line, fields TAB-separated, charset `[A-Za-z0-9._/+=:,-]+`)
Header (first 5 lines, in order): `OEMU\tcard3g/1`, `MARK\t7.wolslaeR`, `TRAIN\t<train>`, `RELEASE\t<release>`,
`BUILD\t<builder>-<UTCstamp>`. Last line: `SUM\t<hex>`.

| Op | Fields | Meaning |
|---|---|---|
| `PUT` | `<card src> <unit path> <mode> <size>` | src under `oemunlocker/payload/`; unit path absolute; back up the original (unit + card copy), place via `.oemu_tmp` + size check + `mv`. |
| `DEL` | `<unit path>` | back up then remove (only files a prior OEMUnlocker install added). |

Unit paths are absolute; `/HBpersistence/oemunlocker/` (installer state) is never a target. Green-menu enable is a PUT
of our `sqlite.xml` to `/HBpersistence/sqlite.xml`; a start logo is a PUT of an 800x480 PNG to
`/HBpersistence/custom_startlogo.png`.

## 4. On-unit state and flow (install_3gplus.sh)
State dir `/HBpersistence/oemunlocker/`: `backup/<path>` (originals), `backup.idx` (FILE/ABSENT/DIR, first-touch
order), `installed.txt`, `journal` (while changing). `/HBpersistence` is the writable persistence partition; the 3G+
flash filesystems mount read-only, so the installer `mount -uw` before writing and `mount -ur` after.
- **probe**: read the unit release, list `/lsd` and `/HBpersistence/engdefs`, report GEM state and the card's SUM/
  release match, write `oemunlocker/logs/probe_N.txt`. CHANGES NOTHING.
- **install**: verify SUM + header + release (K-number) match; per op back up then apply; on any failure UNDO ALL and
  roll back to stock; commit = installed.txt + remove journal. Reinstalling the same plan is idempotent.
- **uninstall**: restore every backup.idx entry last-to-first (FILE copy back, ABSENT remove, DIR rmdir), then remove
  the state dir. install -> uninstall = stock, byte for byte.
- Markers: `OEMU_PROBE_OK`, `OEMU_INSTALL_OK`, `OEMU_INSTALL_FAILED`, `OEMU_REFUSED`, `OEMU_UNINSTALL_OK`,
  `OEMU_UNINSTALL_FAILED`.

## 5. Shell rules (QNX 6.3 busybox/ksh)
POSIX sh, LF only. No `set -e` reliance; never `[ x ] && cmd` (if/then/fi only); no `tr`/`stat`/`cmp`/`sha256sum`/
`mktemp`/`local`. Size = `ls -l` field 5. Absolute paths under `$OEMU_ROOT` (`R`; empty on the car, a fake root in
tests). `tac` with a `sed` reverse fallback. `command -v` guards for `mount`/`sync`.

## 6. Status
Everything in this file is **BUILT_UNTESTED** on a car. The probe card is risk-free (no component is flashed; if the
finalScript never runs, nothing happens). The open question (does a locked unit run a [common]-only finalScript?) is
what the probe answers. Fallbacks if it does not: the community `copie_scr.sh`/`proc_scriptlauncher` route (third-party
decoder, user approval) or VCDS 5F for the green menu. PC tests: `installer/tests/test_3gplus.py`.
