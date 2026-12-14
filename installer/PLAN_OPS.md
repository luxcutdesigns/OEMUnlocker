# OEMUnlocker card format and plan ops (installer contract, card/1)

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

This is the exact meaning of everything the installer team ships. The on-car installer (`unit/install.sh`), the
virtual installer (`virtual/virtual_install.py`) and the builder (`builder/build_card.py`) implement THIS file. If
two of them disagree, this file wins and the other is a bug. Contract: `../ARCHITECTURE.md` sections 0, 4, 6.

## 1. Two files, two checksums

| File | Made by | Read by | Checksum |
|---|---|---|---|
| `plan.json` (build plan, `oemu.plan/1`) | app (Export) | builder, app | member `checksum` |
| `oemunlocker/plan.txt` (card ops, `oemu.card/1`) | builder | on-car installer, virtual installer | last line `SUM` |

**Canonical JSON** (both): `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
allow_nan=False)`. Rules for other languages (the app's JS): keys sorted by UTF-16 code unit order (= Python's for
ASCII keys; keys must be ASCII), no whitespace, every character outside 0x20..0x7E written as `\uXXXX` with
lowercase hex (surrogate pairs for non-BMP), except `\"` `\\` `\b` `\f` `\n` `\r` `\t` which use the short form;
`/` is NOT escaped. Numbers: integers only (no floats, no exponent, no `-0`). `true`/`false`/`null` as usual.

Reference implementations: `lib/oemuplan.py` and `lib/canonical.js` (for the app; `tests/test_canonical.py`
proves both give the same bytes).

**Checksum** = lowercase hex `sha256( "7.wolslaeR" + canonical )`, bytes = ASCII.

- `plan.json`: canonical of the whole object WITHOUT its top-level `checksum` member. Verified by the app on load,
  by the builder before building (refuses on mismatch), and by `check_card.py`.
- `plan.txt`: every line before the `SUM` line, split on TAB, gives one array of strings. The checksummed object is
  `{"lines":[[f1,f2,...],...],"schema":"oemu.card/1"}` (canonical). Because every field is restricted to the
  charset in section 2, the canonical text is just the fields with `","` and `"],["` between them, so the car
  rebuilds it with a few lines of awk and hashes it with `unit/sha256.awk` (pure gawk, no sha256 tool on the
  unit). The car refuses a card whose `SUM` does not match (nothing is changed).

The car does not hash payload files (53 MB in awk is far too slow); it checks each payload's size. The PC side
(`check_card.py`) checks the sha256 of every payload against `oemunlocker/payload.sha256`.

## 2. plan.txt

LF line ends, UTF-8 = ASCII only, one op per line, fields separated by ONE TAB, no empty lines, no comments.
Every field matches `[A-Za-z0-9._/+=:,-]+` (no spaces, quotes, backslashes, `$`, `*`). The builder refuses anything
else. Unit paths: absolute, start with `/mnt/app/`, no `//`, no `/./`, no `..`, no trailing `/`, and never inside
the reserved state folder `/mnt/app/oemunlocker/`. A unit path appears in at most ONE PUT/DEL op of a plan, and
`lsd.sh` is never the target of PUT/DEL when the plan has LSDJAR.

Header lines (first, in this order; OPT lines optional, any order after BUILD):

```
OEMU    card/1
MARK    7.wolslaeR
TRAIN   MHI2_US_AU57x_K3341          exact train; the car compares with /net/rcc/dev/shmem/version.txt
PLAN    <plan.json checksum>         provenance only
BUILD   <builder version>-<UTC yyyymmddThhmmZ>
```

Op lines (applied in file order):

| Op | Fields | Meaning |
|---|---|---|
| `ADDON` | `<name>` | Optional. Makes the card an **add-on card** (section 13): it installs only its own changes and keeps everything else installed (no reconcile, no migration). `<name>` matches `[a-z0-9_-]{1,32}`. Only as the FIRST op line (line 6), at most once; a plan with ADDON has no LSDJAR, no MIG* op and does not PUT/DEL lsd.sh. Covered by `SUM` like every line. |
| `EXPECT` | `<unit path> <size> <warn\|stop>` | The ORIGINAL of that path (its unit backup if one exists, else the file now) must have this size. `-1` = must not exist. Mismatch: `warn` logs and goes on, `stop` refuses the install before anything changes. Checked in preflight. |
| `PUT` | `<card src> <unit path> <mode> <size>` | `<card src>` is relative to `oemunlocker/` and starts with `payload/`. It must exist with exactly `<size>` bytes. The unit file is backed up (first time only), then replaced: copy to `<path>.oemu_tmp`, chmod `<mode>` (3-4 octal digits), size check, `mv -f` over the path. Missing parent folders are made one level at a time and remembered. |
| `DEL` | `<unit path>` | Backed up (first time only) if it exists, then removed. Missing = nothing to do. Use it only for files an earlier OEMUnlocker version left (e.g. migration away from the v101-era files); the builder refuses a path that is in the firmware profile's stock file list. |
| `BOOTSPLASH` | `<unit path>` | Optional, at most once. `<unit path>` = `/mnt/app/eso/hmi/splashscreen/<name>.canim` (`[A-Za-z0-9._-]+`, no sub-folder) that an EARLIER `PUT` of this plan writes. The installer also writes that animation to the display manager's boot copy `/mnt/persist/var/splash.canim` after the commit, only over a stock/folder (or our own) animation and with room on `/mnt/persist`; never fails the install. The only write outside `/mnt/app` and `/mnt/system/etc/eso/production/`; it has its own rules, section 15. Allowed on ADDON cards. |
| `LSDJAR` | `<unit path of jar>` | Puts the jar on the Java boot class path. The jar path starts with `/mnt/app/eso/`; its class-path entry is the path without `/mnt/app` (the unit's lsd.sh names `/eso/...`). lsd.sh = `/mnt/app/eso/hmi/lsd/lsd.sh`, backed up (first time). The edit always starts from the ORIGINAL lsd.sh (the backup), never from the current file, so reinstalling never stacks lines. For each LSDJAR in plan order, the line `BOOTCLASSPATH="$BOOTCLASSPATH:<entry>"` is inserted directly before the anchor line `BOOTCLASSPATH="$BOOTCLASSPATH:$LSD_DIR/lsd.jxe"` (exact line match; must be there exactly once, else the op fails). If the exact line is already in the original, nothing is added. The result must still contain the anchor and the `-Xbootclasspath:$BOOTCLASSPATH` launch line and have (original lines + added lines) lines, else it is not used. Written via `.oemu_tmp` + `mv`. |

Last line: `SUM <hex>`.

Why no more ops: green-menu screens, launchers, configs, pictures, texts and the car look are all whole files the
builder makes on the PC, so they are PUTs (the `.esd` goes to `/mnt/app/eso/hmi/engdefs/`). Patching on the car
(the old `carpaint` lists) is gone: what the car gets is byte-for-byte what the emulator shows.

## 3. Unit state (`/mnt/app/oemunlocker/`)

```
/mnt/app/oemunlocker/
  backup/<unit path without leading />   the ORIGINAL bytes of every file we changed or removed
  backup.idx                              one line per path we touched, in the order first touched:
                                            FILE<TAB><path><TAB><size>   original existed, copy in backup/
                                            ABSENT<TAB><path><TAB>0      did not exist (uninstall removes it)
                                            DIR<TAB><path><TAB>0         folder we made (uninstall rmdirs it if empty)
  installed.txt                           copy of the plan.txt that is installed now
  journal                                 exists only while the unit is being changed
```

**Why on `/mnt/app`** (evidence, qnx6 superblock of the stock `MMX2/app/<v>/default/app.img`, read with
`installer/tests/` tool `qnx6_free.py`, same numbers the unit starts with after a flash):

| Train | app.img variant 70 | free | variant 50 | free |
|---|---|---|---|---|
| K3341 (US) | 1019 MB | 524 MB | 751 MB | 288 MB |
| K3324 (US) | 1019 MB | 525 MB | 751 MB | 289 MB |
| K3663 (ER) | 1019 MB | 383 MB | 751 MB | 195 MB |

The car's mount table (`RS7_card_2026-12-02/run_logs/1/fs_listing.txt`) shows `/mnt/app` = `mnand0t177`, qnx6,
persistent NAND. The biggest original we replace is `content.kzb` (53 MB) and a PUT needs at most original backup +
`.oemu_tmp` = 2 x size at the peak, so ~110 MB worst case, well inside the smallest 195 MB. Earlier versions already
kept full copies there (`OEMUnlocker.jar.before_*`, `content.kzb.tint`). `/mnt/efs-persist` (RCC flash) is only
4-8 MB (`efs-persist.img` in metainfo2), far too small, and holds keys/FEC we must not risk. `/mnt/persist` is a
`flash` fs on the RCC with no size evidence. A firmware flash rewrites `/mnt/app` and so wipes both the mod and its
backups together, which is the consistent outcome. Before writing, the installer runs `df -k /mnt/app` when the
unit has `df` and stops if free space < needed + 8 MB; without `df` it logs "free space unknown" and relies on the
size checks (a short copy is detected, rolled back).

**Card copy**: every original backed up is also copied to `oemunlocker/backup/<unit path without leading />` on the
card (only if that card copy is not already there with the same size). A failed card copy stops the install
before any unit file changes.

## 4. Install (exact order)

```
P0 preflight, nothing on the unit changes:
   parse plan.txt; header OEMU/MARK; SUM matches (sha256.awk); TRAIN equals the unit's train (version.txt
   unreadable or different -> stop); every PUT src exists with its size; tools present (cp mv rm mkdir
   chmod ls sed awk|gawk mount sync expr; rmdir is optional, see section 12); EXPECT checks; MIGSTOCK stock files exist with their size; free space
   (df -k: needed = current size of every target not yet in backup.idx + the biggest PUT/MIGSTOCK + 8 MB; a
   conservative figure, since reconcile only frees space, so the check is done here and refuses cleanly).
P1 mount -uw /mnt/app, up to 3 tries, each checked by writing a test file (fails -> stop)
P2 if journal exists: a previous run was interrupted -> UNDO ALL (section 5) first, then go on.
   write journal ("install").
   RECONCILE: every backup.idx entry whose path is not a target of this plan (targets = PUT/DEL paths, plus lsd.sh
   if the plan has LSDJAR) is restored (FILE: copy back; ABSENT: rm -f) and dropped from backup.idx; then DIR entries
   whose folder is now empty are removed (deepest first) and dropped. Result: the unit holds only this plan's changes.
   Reconcile also deletes the unit backup copies of the dropped FILE entries and the backup/ folders left empty.
P3 BACKUP: for each target in plan order not yet in backup.idx: exists -> copy to backup/<p>.oemu_tmp, size
   check, mv; card copy; append FILE line. Missing -> append ABSENT line. A target already in backup.idx as FILE
   only gets its card copy made if the card lacks it (so every card that installed holds the originals).
   PUT folders: the DIR line is appended BEFORE the mkdir (an interrupted run then never leaves an unknown folder).
P4 APPLY ops in file order (PUT / DEL / LSDJAR as in section 2).
P3b BOOTSPLASH check (section 15; reads only).
P5 on ANY failure in P2-P4: UNDO ALL, log "ROLLED BACK", result OEMU_INSTALL_FAILED.
P6 commit: copy plan.txt -> installed.txt (via .oemu_tmp + mv), rm journal, then the boot copy (section 15, never
   fails the install), sync, mount -ur /mnt/app, log OEMU_INSTALL_OK.
```

Consequences (tested): install(P) twice == install(P) once; install(P2) after install(P1) == install(P2) on stock;
install then uninstall == stock, byte for byte, and `/mnt/app/oemunlocker/` gone.

## 5. Uninstall / UNDO ALL

```
mount -uw; write journal ("uninstall"); then two passes over backup.idx, each LAST to FIRST:
  pass 1, FILE   rm -f <p>.oemu_tmp; copy backup/<p> to <p>.oemu_tmp (cp -p), size check, mv -f over <p>
          ABSENT rm -f <p>.oemu_tmp <p>
  pass 2, DIR    rmdir <p> (left if not empty or missing: logged, not an error)
  (Two passes because a PUT's ABSENT line is written in P3, before its DIR lines in P4: one reverse pass would
  try the folder before the file in it.)
  then the boot copy (section 15): bootsplash.txt present -> the original back on /mnt/persist (a failure = restore failed)
all restored -> rm -r /mnt/app/oemunlocker (backups, idx, installed.txt, journal); sync; mount -ur; OEMU_UNINSTALL_OK
Rollback (P5) is this same UNDO ALL, so a failed install on top of an earlier install ends at STOCK (exit 2),
not at the earlier install.
any restore failed -> keep /mnt/app/oemunlocker as is (journal stays, so the next run retries), OEMU_UNINSTALL_FAILED
```
Nothing in backup.idx = nothing installed: logs "not installed", OK. Uninstall does NOT need the plan.txt that
installed it; it needs only the unit state (the card's `oemunlocker/backup/` is the second copy for a manual repair).

## 6. Card layout

```
<card root>/
  metainfo2.txt                  CRLF. Signed nav-DB head (the public one M.I.B. and the MQB toolbox also use, kept
                                 byte-exact) + our [common] with skip* flags, release, FinalScript*,
                                 FinalScriptMaxTime="600", one File entry (Version = minutes since 2000,
                                 checkUpdate="true" when auto-run is on)
  Swdlautorun.txt | _Swdlautorun.txt   empty; no underscore = auto-run on insert
  README_OEMUnlocker.txt         credit "OEMUnlocker by Realslow.7 (Instagram @realslow.7)", what is included
  DS1_logs/                      empty (DS1 app log folder)
  Custom/GreenMenu/oemunlocker.esd   green-menu screen for the toolbox route before anything is installed
  oemunlocker/
    plan.txt  plan.json  payload.sha256
    install.sh  sha256.awk       the on-car installer (POSIX sh, LF) and its hash helper
    final/finalScript.sh  final/hashes.txt   RCC side, ksh builtins + `on` only; runs install.sh on the MMX
    swdl/stamp.txt               the File entry's source (copied by SWDL to /HBpersistence/SWDL/Log/service/OEMUnlocker,
                                 the same harmless place M.I.B.'s launcher uses; not on /mnt/app)
    payload/...                  the final files
    backup/  logs/               made on the car
```

Mode: `install` unless a file whose name starts with `UNINSTALL` (any case, any extension, not `*.sh`) is in
`oemunlocker/` -> `uninstall`; `STATUS*` -> `status` (reads only). The green-menu screen runs
`/mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh <mode>` (a launcher the plan PUTs; it finds the card under
`/fs/sd*`, `/fs/usb*`) for status / install / uninstall / save logs.

## 7. Logs

Card only: `oemunlocker/logs/<mode>_<n>.txt`, n = first free number (never overwritten), plus
`oemunlocker/logs/final_trace.txt` (appended by finalScript). Nothing in `/tmp` or elsewhere on the unit, unless
`DEBUG_LOGS.txt` is at the card root: then the same text is also written to `/tmp/oemunlocker_debug.txt`.
Result marker lines: `OEMU_INSTALL_OK`, `OEMU_INSTALL_FAILED`, `OEMU_INSTALL_REFUSED` (preflight, nothing changed),
`OEMU_UNINSTALL_OK`, `OEMU_UNINSTALL_FAILED`, `OEMU_STATUS_OK`.

## 8. Shell rules for `unit/*.sh`

POSIX sh that runs on QNX ksh and on dash/bash for the tests. LF only. No `set -e` reliance: every failure is
checked with `if ! cmd; then ...; fi`. Never `[ x ] && cmd` (use `if/then/fi`). No `tr`, no `stat`, no `cmp`,
no `sha256sum`, no `mktemp`, no `readlink -f`, no `local`. Size = `ls -l` field 5. Unit files are always named by
absolute path (`$R/mnt/app/...`, `R` empty on the car, a fake root in tests). PATH adds `/mnt/app/armle/bin`,
`/mnt/app/armle/usr/bin` (gawk and sed live there on K3341).

## 9. Migration from the old (cluster-map based) mod: MIG ops

ARCHITECTURE.md section 8: cars that already carry the old mod (evidence: `audit/KNOWN_ISSUES.md`
`issue.old_jars_left_on_unit`, `issue.native_app_switch_left`; RS7 `run_logs/1/java_patches.txt` lines 8-15 lists
ClusterMapGate.jar, ClusterMapSettings.jar, OEMUnlocker.jar; `gal_config_lines.txt` shows
`"LD_PRELOAD=/eso/lib/gal_dualscreen/libgal_hook.so"` in smartphone_integrator.json) are brought back to STOCK first.

Rules for every MIG op:
- **One-way cleanup to stock.** What a MIG op removes or replaces is NOT put in backup.idx (our uninstall must end at
  stock, not at the old mod). Before anything is removed or overwritten, it is archived on the card under
  `oemunlocker/migrated/<path without leading />` (skipped if an archive copy of the same size is there; within
  one run the FIRST archive copy of a path wins, so the three MIGLSD ops do not overwrite the archived old lsd.sh
  with an already-cleaned one; a folder (MIGRMDIR) is archived with `cp -r` and checked by file count + total size
  from `ls -laR`; a failed archive copy = the op is skipped and logged, never a delete without a copy).
- **Never touches our own install:** a MIG op whose path is in backup.idx does nothing (so reinstalling is a no-op).
- **Conditional and idempotent:** a missing file = nothing to do. Running MIG ops twice = once.
- Absolute paths only. Allowed roots: `/mnt/app/` and `/mnt/system/etc/eso/production/` (remounted `-uw`/`-ur` the
  same way as /mnt/app, only when an op needs it). The builder refuses MIGDEL/MIGGLOB/MIGRMDIR on a stock path.
- Run in P2, after the journal is written and BEFORE reconcile/backup, so the backups our install takes are stock.
  A MIG op that cannot finish logs `MIGRATE_INCOMPLETE <path> <why>` and the install goes on (the old part stays
  exactly as it was); the result line is then `OEMU_INSTALL_OK_MIGRATE_INCOMPLETE` so it is reported truthfully.
  Rollback (P5) does not undo MIG ops.

| Op | Fields | Meaning |
|---|---|---|
| `MIGRESTORE` | `<path> <saved original> <marker>` | If `<path>` contains the text `<marker>` (fixed string): copy `<saved original>` (the old mod's own unit backup, e.g. `smartphone_integrator.json.gal-dualscreen.original`) over it via `.oemu_tmp` + `mv`, then remove the saved original. No saved original -> `MIGRATE_INCOMPLETE`. |
| `MIGLSD` | `<jar file name>` | In `/mnt/app/eso/hmi/lsd/lsd.sh` delete every line that is exactly one class-path entry for that jar: `BOOTCLASSPATH="$BOOTCLASSPATH:/eso/hmi/lsd/jars/<name>"` or `BOOTCLASSPATH="$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/<name>"` (leading blanks allowed). The result must keep the anchor and launch lines, else nothing is written. A line that joins this jar with others -> `MIGRATE_INCOMPLETE`. |
| `MIGDEL` | `<path>` | Archive and `rm -f`. |
| `MIGGLOB` | `<dir> <name prefix>` | MIGDEL every plain file directly in `<dir>` whose name starts with `<prefix>` (e.g. `lsd.sh.before_`, `.aacluster_`, `OEMUnlocker.jar.before_`). |
| `MIGRMDIR` | `<dir> <guard file or ->` | If the guard file mentions the dir's class/library path (the dir without the leading `/mnt/app`, e.g. `/eso/lib/gal_dualscreen`), skip with `MIGRATE_INCOMPLETE` (removing a library a config still LD_PRELOADs breaks Android Auto). Else archive the whole folder (`cp -r`) and `rm -r` it by absolute path. |
| `MIGSTOCK` | `<path> <card src> <size>` | `<card src>` (under `payload/stock/`) is the firmware profile's stock file. If `<path>` exists and is not in backup.idx and is not already listed in `/mnt/app/oemunlocker/migrated.txt`: archive it, put the stock file over it (`.oemu_tmp` + size check + `mv`) and add the path to `migrated.txt`. For files the old mod patched in place without changing their size (content.kzb, lang_data.zip, menu pictures 8702-8704), so a size check cannot tell. |

The builder emits the standard migration list when `options.migrate_clustermap` is true (default true; every op is
conditional, so it is harmless on a clean car):

```
MIGRESTORE /mnt/system/etc/eso/production/smartphone_integrator.json  ...json.gal-dualscreen.original  gal_dualscreen
MIGLSD     ClusterMapGate.jar | ClusterMapSettings.jar | OEMUnlocker.jar
MIGDEL     /mnt/app/eso/hmi/lsd/jars/{ClusterMapGate.jar,ClusterMapSettings.jar,OEMUnlocker.jar}
MIGGLOB    /mnt/app/eso/hmi/lsd/jars  ClusterMapSettings.jar.before_ | OEMUnlocker.jar.before_
MIGGLOB    /mnt/app/eso/hmi/lsd  lsd.sh.before_ | .aacluster_ | .realslow7_
MIGDEL     /mnt/app/eso/lib/gal_dualscreen/realslow7_native_app.conf        (the native-app switch, by absolute path)
MIGRMDIR   /mnt/app/eso/lib/gal_dualscreen  /mnt/system/etc/eso/production/smartphone_integrator.json
MIGDEL     /mnt/app/navigation/stream-player
MIGDEL     /mnt/app/eso/hmi/engdefs/{cluster-map.esd,aa-cluster-map.esd,oemunlocker.esd}   (ours is then PUT fresh)
MIGRMDIR   /mnt/app/eso/hmi/oemunlocker_menu -    and  /mnt/app/eso/hmi/clustermap_menu -
MIGDEL     /mnt/app/eso/content.kzb.tint, /mnt/app/eso/lib/libdmdt_flush.so, /mnt/app/root/vcaa_turn_text,
           /mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/{9900.png,9901.png}  (only those not in the stock list)
MIGSTOCK   /mnt/app/eso/content.kzb, /mnt/app/eso/hmi/lsd/jars/lang_data.zip,
           /mnt/app/eso/hmi/lsd/images/HMISystemMIBHigh3D/{8702,8703,8704,8840,8841,9114}.png,
           /mnt/app/eso/hmi/lsd/images/HMIEarlyAppsMIBHigh3D/{218887,218880}.png  (stock copies from the profile;
           pictures only where the train has them)
```
Not covered (runtime state, not files): the cockpit display route the old mod switched with `dmdt` returns to
stock when the old hook is gone and the unit restarts; this is unverified on a car.

`migrated.txt`: one unit path per line (exact-line match). MIG ops run in plan order. Implementation notes
(install.sh = virtual_install.py): MIGRESTORE archives both the file and the saved original; the marker and the
MIGRMDIR guard are fixed-string matches per line; MIGLSD with a joined line changes nothing for that jar; a
MIGSTOCK keeps the file's mode (`ls -l` mode -> chmod on `.oemu_tmp`; one copy). **Clean-car skip (2026-12-07):**
a MIGSTOCK whose unit file already has the stock size is skipped (and listed in `migrated.txt`) when no other MIG op
of this run found a trace of the old mod (`MIG_SEEN`: a MIG op archived/changed something or hit a problem). A
different size, or any trace of the old mod, still puts the stock file back. Before this a clean K3663 first install
copied 55 MB (content.kzb + lang_data + pictures) to the card archive and again onto /mnt/app. `/mnt/system` is remounted
`-uw` at the first MIG change under it and `-ur` right after the MIG phase.

## 10. Implementation notes and test hooks (installer team)

- `mount` is always called on the literal `/mnt/app` (and `/mnt/system`), also with `OEMU_ROOT` set; tests put a stub
  `mount` first in PATH (with OEMU_ROOT set, the unit PATH is appended instead of prepended).
- The train is read from `$R/net/rcc/dev/shmem/version.txt`, else `$R/dev/shmem/version.txt` (the v101 scripts read
  both); the value after `=` with everything but `[A-Za-z0-9._-]` removed (quotes, CR, blanks).
- `OEMU_FAIL_AT` (tests only, both installers): `<n>` fail before op n (ops count from 1 after the header, all op
  kinds), `B<n>` fail before backing up target n, `K<n>` stop dead after op n (no rollback, no remount, exit 9:
  simulated power loss, leaves the journal).
- Exit codes: 0 ok (also OEMU_INSTALL_OK_MIGRATE_INCOMPLETE), 1 refused (nothing changed), 2 failed and rolled back,
  3 failed and undo incomplete (journal kept).
- Card and root paths must not contain spaces (install.sh refuses; /fs/sda0 never does).
- `DEBUG_LOGS.txt`: the debug copy goes to `$R/tmp/oemunlocker_debug.txt` (`/tmp/...` on the car).

## 11. The runtime's own state (`/mnt/app/eso/oemunlocker/state/`)

ARCHITECTURE.md section 8: the unit runtime writes DS1 prefs and presets in `/mnt/app/eso/oemunlocker/state/`.
- No plan op may target it (`check_unit_path` refuses it). Install, reinstall, reconcile and rollback never touch it.
- **Uninstall** removes it (`rm -r` by absolute path) after writing the journal and before UNDO ALL. Afterwards
  `/mnt/app/eso/oemunlocker` is removed if empty, even when the runtime made it rather than the plan. If only that state
  is left on a unit with nothing installed, uninstall still removes it. A failed removal gives `OEMU_UNINSTALL_FAILED`
  (exit 3) and the journal stays. Install -> runtime writes state -> reinstall -> uninstall = stock, byte for byte
  (`tests/test_runtime_state.py`, on virtual + dash + bash --posix).

## 12. One-pass install (2026-12-07, after the RS7 K3663 "something installed but not everything")

Every card must finish in ONE run; a second run must change nothing (`tests/test_one_pass.py`, K3663, clean car and
old-mod car, virtual + dash).
- **Restart in the same pass.** Our jar (LSDJAR) and the config files are read by the HMI only when it starts. The
  update screen does not always restart the unit (the old packages told the user to restart; work/research
  A_clean_install.md candidate B), while files such as the 8702-8704 pictures can show at once: "half installed"
  until something (often the next card run, which restarts the MMI into the update) restarts it. Now, in `auto` mode
  (final script) after an install or uninstall that changed the unit, install.sh writes `/tmp/oemunlocker_restart.sh`
  and starts it in the background: `sleep 75`, then the stock "reset with persistence" exactly as the firmware's
  `/eso/hmi/engdefs/scripts/performePersReset.sh` (`mount -uw /mnt/system; touch /etc/ooc.allow.reset;
  echo hmi-sys-reset > /dev/ooc/reset`). If the unit restarts by itself first, the helper dies with it. Skipped (and
  logged) without `/dev/ooc/reset` or `sleep`, with a `NORESTART*` file in `oemunlocker/`, and in test roots.
  Green-menu runs only log "restart the MMI now". BUILT_UNTESTED on a car.
- **Green menu on** after an install from a card with green-menu screens: `pc b:0:0xC002000D 1` (as the old
  update_run.sh), so the OEMUnlocker screen is reachable. Logged; never fails the install.
- **No rmdir dependency.** rmdir is in neither the K3341 nor the K3663 image listing; `rmd` removes an EMPTY folder with
  rmdir or, failing that, `rm -r` only when `ls -a` lists just `.` and `..`. `check_tools` no longer requires rmdir.
- **Timing in the logs.** `[t=<SECONDS>s]` lines (preflight, migration, reconcile + backups, apply, end); the final
  script writes `final start t=..` to `final_trace.txt` BEFORE running install.sh and `t=..` on its end line, so a run
  the update master cut off (FinalScriptMaxTime 600) shows as a start line with no end line.
- **check_card one-pass rule.** Every `features.conf` flag must have the config file the runtime reads at its first
  start with no usable default (DS1_COCKPIT -> cockpit.conf: gauges default off; PAGES -> pages.json), and the
  config files need the jar PUT + LSDJAR. The first RS7 card (DS1_COCKPIT=1, no cockpit.conf) fails it.

## 13. Add-on cards (ADDON) (2026-12-08)

A full card RECONCILES (section 4, P2): the unit then holds only that card's changes. An **add-on card** installs a
few changes (first use: a startup animation, `/mnt/app/eso/hmi/splashscreen/<name>.canim`) on top of what is
installed and never removes the other OEMUnlocker changes. Same in `unit/install.sh` and `virtual/virtual_install.py`
(`tests/test_addon.py`, virtual + dash + bash --posix, identical trees).

**Format** (section 2): `ADDON<TAB><name>`, `<name>` = `[a-z0-9_-]{1,32}`, only as line 6 (the first op), at most once.
With ADDON the plan has no `LSDJAR`, no `MIGRESTORE MIGLSD MIGDEL MIGGLOB MIGRMDIR MIGSTOCK`, and no PUT/DEL of
`/mnt/app/eso/hmi/lsd/lsd.sh`. Refused by `oemuplan.validate_lines` and the car's `VAL_AWK` (exit 1, nothing changed).
Plans without ADDON validate as before. `SUM` covers the ADDON line (sha256.awk hashes every line before SUM).

**Unit state** (in addition to section 3):
```
/mnt/app/oemunlocker/
  addons/<name>.txt        copy of the plan.txt of each add-on card installed since the last full card
  addon_prev/<path>        only during an add-on run: the unit's CURRENT file of a target already in backup.idx
  addon_prev.idx           only during an add-on run: PREV<TAB><path><TAB><size> | PREVABSENT<TAB><path><TAB>0
  journal                  "addon<TAB><N>" during an add-on run, N = backup.idx lines before the run (0 if none)
```

**Install of an add-on card:**
```
P0 preflight as section 4; the free-space need also counts the current size of every target that IS in backup.idx.
P1 mount as section 4.
P2 journal at start -> undo the interrupted run as its journal says (below). N = lines of backup.idx (0 if none).
   addon_prev/ and addon_prev.idx cleared; journal "addon<TAB>N". NO migration, NO reconcile.
P3 BACKUP, targets in plan order: not in backup.idx -> exactly as section 4 (FILE/ABSENT line, unit + card copy).
   Already in backup.idx (an earlier card put it there) -> card copy as section 4 for FILE, AND the unit's CURRENT
   file is copied to addon_prev/<path> (.oemu_tmp + size check) with a PREV line; no current file -> PREVABSENT.
P4 APPLY ops in order (EXPECT/PUT/DEL; ADDON itself does nothing but counts as op 1 for OEMU_FAIL_AT).
P6 commit: plan.txt -> addons/<name>.txt (.oemu_tmp + mv; folder made); installed.txt NOT touched; addon_prev/ and
   addon_prev.idx removed; journal removed; log "add-on '<name>' installed; the other installed changes were kept";
   OEMU_INSTALL_OK, exit 0.
P5 any failure in P2-P6 = ADD-ON UNDO (never UNDO ALL), log "ROLLED BACK (add-on only; the earlier install is
   kept)", OEMU_INSTALL_FAILED exit 2; a restore that fails keeps the journal (and backup.idx, addon_prev), exit 3.
```

**ADD-ON UNDO (N):**
1. every PREV line: addon_prev/<path> back over the path (.oemu_tmp + size check + mv); PREVABSENT: `rm -f` the path.
2. backup.idx entries after the first N lines, last to first: FILE restored from backup/ (as UNDO ALL), ABSENT
   `rm -f`; then their DIR entries removed if empty (second pass, as UNDO ALL).
3. any restore failed -> stop here (exit 3, journal kept, the next run retries).
4. backup.idx cut to its first N lines (.oemu_tmp + mv). A DIR of this run that could not be removed (not empty)
   keeps its line (appended after the N lines), so uninstall still tries it later and no unknown folder is left.
   The unit backup copies of the dropped FILE entries are deleted (and backup/ folders left empty).
5. addon_prev/, addon_prev.idx and the journal removed; an empty addons/ is removed.
6. backup.idx now empty AND no installed.txt AND no addons/ -> `rm -r /mnt/app/oemunlocker` (nothing installed).

**Journal-aware undo** at the start of ANY install (full or add-on): journal first word `addon` with a number N ->
ADD-ON UNDO (N); anything else (or a bad N) -> UNDO ALL (section 5). Uninstall always does UNDO ALL (removes the
whole state folder, add-on records and addon_prev/ included).

**Full card after add-ons:** a full install also removes `addons/` in its commit (it defines the whole unit now;
reconcile already restored the add-on targets the full plan does not have). Everything else as section 4.
So: full A, add-on B, full A again == full A on stock.

**STATUS** also lists every `addons/*.txt`: its name, BUILD and SUM lines, and MATCH/DIFF of its PUT/DEL targets.
Without installed.txt but with add-ons it says "no full card installed (add-on cards only)".

**Builder** (`build_card.py`): `options.addon` (schema pattern `^[a-z0-9_-]{1,32}$`) emits `ADDON <name>` right
after the header. Refused (BuildError) unless `options.migrate_clustermap` and `options.green_menu` are explicitly
`false`; refused with a `jar` change or any item with lsdjar (or lsd.sh), with a non-empty `options.migrate`, or with
`uninstall_card`. The README says: "Add-on card: installs only these changes and keeps everything else OEMUnlocker
installed on the car." `check_card.py`: the format rules via parse_card_plan, plus no green-menu PUTs, plan.json
`options.addon` == the ADDON name, the README line; the one-pass rule (section 12) is not applied to add-on cards
(their jar and configs come from the full card already installed).

Consequences (tested): full A + add-on B = A's and B's changes, installed.txt = A; a failed add-on (any B<n> or <n>)
leaves exactly the tree from before it; an interrupted add-on (K<n>) is undone alone by the next install (add-on or
full); add-on twice == once; add-on on stock -> uninstall == stock, state folder gone.

## 14. Card files for the DS1 page (plan kind `card_file`) (2026-12-11)

Plain files written to the CARD, never installed on the unit: no plan.txt op, not in payload/, not in a plan-only
(virtual unit) build, untouched by install / uninstall. The app makes one from a saved gauge / cockpit design
(Cockpit tab, app change kind `gauge_design`). `inputs.files = [{path, text}]` (plan.schema.json `in_card_file`):
- `DS1_presets/gauges_preset1..5.txt`, `custom_preset1..5.txt`, `cockpit.txt`, `cockpit_<name>.txt` (<= 6000 bytes):
  Ds1Prefs.presetDir = `<card>/DS1_presets` on the card the DS1 logs go to (LOG_DIR, default `/fs/sdb0`), else the
  other slot. `cockpit.txt` = the active cockpit layout (Ds1Cockpit reads it), `cockpit_*.txt` = Presets > Cockpit.
- `OEMUnlocker/gauge_styles/<slug>.json` (<= 4000 bytes): Ds1Files.cardDirs reads `/fs/sda0` and `/fs/sdb0`
  `OEMUnlocker/gauge_styles`. Written into this card's package folder `oemunlocker/` (FAT is case-insensitive, so
  `OEMUnlocker/` and `oemunlocker/` are the same folder on the card).
So they work with the update card left in either slot. The builder writes them with LF line ends (every parser on the
unit splits on CR and LF), refuses other paths, oversize files, a path twice and VIN-like text, and lists them in the
README; check_card checks each is on the card byte for byte. Same path on the card already = replaced (as the
website .zip does). BUILT_UNTESTED on a car.

## 15. Boot copy of the startup animation (BOOTSPLASH) (2026-12-12)

**Why.** Replacing `/mnt/app/eso/hmi/splashscreen/<name>.canim` alone never shows on the car (K3341 firmware profile):
the display manager's config (efs-system) has `"startupanimation": {"path": "/var/splash.canim", "use": true}` and plays
the BOOT COPY `/mnt/persist/var/splash.canim` about 2.5 s after power-on, before `/mnt/app` is used. The diagnosis app
(`/eso/bin/apps/diagnosis`, handleUpdateSplashScreen: `cp -f %s /mnt/persist/var/splash.canim`) refreshes that copy
from the folder file StartupImageConfig.txt names ONLY when the startup-screen coding changes. MIB2 Toolbox "Force
replacing of startup screen" (`install_forcedcanim.sh`) writes the boot copy directly (mount -uw /mnt/persist, cp,
mount -ur). `/mnt/persist` is small (~8064 KB, ~7167 KB free on the owner RS7) and also holds the coding and
`var/fw/persistence.sqlite`: it must never be filled.

**Op** `BOOTSPLASH<TAB><splashscreen .canim PUT target>` (section 2). The builder's `startup` kind emits it once, for
its first target (all targets get the same bytes), after the PUTs. Refused by `oemuplan.validate_lines` and VAL_AWK:
not under the splashscreen folder, not `.canim`, a sub-folder, no EARLIER PUT of that path, twice, wrong field count.
`check_card.py`: the payload of the BOOTSPLASH PUT must be inside the display manager's limits
(`payloads/startup.py dm_problems`). Does nothing in P4 (counts as an op for `OEMU_FAIL_AT`).

**Unit state** (in addition to section 3; on /mnt/app, which has room, not on /mnt/persist):
```
/mnt/app/oemunlocker/
  bootsplash.txt            BOOT<TAB><original size><TAB><folder file it matched, or -> (only after a first write)
  bootsplash/orig.canim     the ORIGINAL boot copy (also on the card: oemunlocker/backup/mnt/persist/var/splash.canim)
  bootsplash/wrote.canim    what OEMUnlocker last wrote there
  bootsplash/next.canim     only during a write (an interrupted write is recognised by it)
```

**Install** (full and add-on cards):
```
P3b check, after the backups and BEFORE apply (the folder files still as they were), reads only:
    no /mnt/persist/var/splash.canim                                  -> skip ("no boot copy")
    byte-identical to this plan's animation                           -> already
    bootsplash.txt and = orig / wrote / next.canim                    -> write (ours)
    = any /mnt/app/eso/hmi/splashscreen/*.canim or its backup/ copy   -> write (a stock/folder animation, whatever the
                                                                          coding index; the match is recorded)
    else                                                              -> skip ("not a startup animation of this unit
                                                                          (a third-party or toolbox startup screen?)")
P6b after the commit (journal gone), never fails the install, every outcome logged:
    write: first time: boot copy -> bootsplash/orig.canim (.oemu_tmp + size + mv), card copy, bootsplash.txt (.oemu_tmp
      + mv). Then the installed folder file -> bootsplash/next.canim; then the boot copy itself:
      free KB of /mnt/persist (df -k) >= size/1024 + 256, else "SKIPPED, not enough space" (unknown = skipped too);
      mount -uw /mnt/persist; cp -> splash.canim.oemu_tmp (mode of the old file); size check; byte check against the
      source; mv -f; sync; mount -ur /mnt/persist. OK -> next.canim becomes wrote.canim, "WRITTEN". Any failure: the
      temp file is removed, the boot copy is unchanged, "FAILED (<why>)"; state made in this run is dropped.
    already: "already this animation" (wrote.canim brought up to date when ours).
    skip: "SKIPPED, <why>: left as it is" (the folder file is installed: it shows after a coding change).
    then `ls -l` of the boot copy and `df -k /mnt/persist` in the log.
    A FULL card without BOOTSPLASH while bootsplash.txt exists: the original goes back (as uninstall, below); a failure
    is logged and the state kept (uninstall retries). An add-on card without BOOTSPLASH leaves the boot copy alone.
```
**Restore** (UNDO ALL = uninstall, rollback P5 and journal undo, after the file and folder passes; and the full-card
case above): source = bootsplash/orig.canim, else the card copy, else the (just restored) stock folder file it matched,
each only with the recorded size. Boot copy already the original -> nothing written. Boot copy neither wrote.canim nor
next.canim (changed by something else since, e.g. the toolbox) -> left alone, logged. Else written back with the same
space check / mount / temp / byte check / mv / sync as above. Done -> bootsplash state removed (the card copy stays,
like every card backup). Failed -> UNDO ERROR: the state folder and journal stay, the next run retries (exit 3).

**Status**: per BOOTSPLASH op of installed.txt and add-ons, `MATCH /mnt/persist/var/splash.canim (= <target>)` or
`DIFF ...`; and the bootsplash.txt line when present.

**Shell notes**: the unit has no byte-compare tool (no cmp in the K3341 bin listings), so `same()` compares with gawk
record by record (`LC_ALL=C`, string compare, sizes first): equal size + equal records = equal bytes. Test hooks:
`OEMU_PERSIST_FREE_K` (free KB of /mnt/persist, honoured only with `OEMU_ROOT`), `OEMU_FAIL_AT=BS` (the boot write
fails). `mount` is called on the literal `/mnt/persist`. The virtual unit (`make_virtual_unit`, argument `boot_splash`)
seeds `/mnt/persist/var/splash.canim` with the first splashscreen `.canim` it copies (the planner's default target is
the car model's own animation), else the Generic one for a full copy. Tests: `tests/test_bootsplash.py` (virtual + dash
+ bash --posix, identical trees). BUILT_UNTESTED on a car.
