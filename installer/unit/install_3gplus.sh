#!/bin/sh
# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR
# On-unit installer for the MMI 3G+ (Harman HN+/HN+R, K0942) platform. See installer/CARD_3GPLUS.md (card3g/1).
#
# Runs from the SWDL finalScript (ksh on the unit) OR by hand from the green engineering menu / copie_scr.sh.
#   install_3gplus.sh probe       reads version/variant, lists files, writes a card log, CHANGES NOTHING
#   install_3gplus.sh install     applies oemunlocker/plan3g.txt (backs up every file it changes)
#   install_3gplus.sh uninstall   restores every backed-up file, removes OEMUnlocker state
# With no argument the mode is picked from the card: a file named UNINSTALL* -> uninstall, PROBE*/STATUS* -> probe,
# else install.
#
# QNX 6.3 note: /bin/sh is a busybox-like ash on some units, ksh on others. We stay POSIX: no set -e reliance
# (every failure is `if ! cmd`), if/then/fi only (never `[ x ] && cmd`), no tr/stat/cmp/sha256sum/mktemp/local,
# absolute paths only. Size = `ls -l` field 5. The 3G+ flash filesystems mount read-only; /HBpersistence is the
# writable persistence partition, so state and backups live there.

MARK=7.wolslaeR
R="$OEMU_ROOT"                 # empty on the car; a fake root in the PC tests
STATE="$R/HBpersistence/oemunlocker"
PERSIST="$R/HBpersistence"

# ---- find the card: the folder that holds oemunlocker/plan3g.txt (or this script) ----
find_card() {
    for C in "$CARD" "$R/fs/sd0" "$R/fs/sd1" "$R/fs/sda0" "$R/fs/usb0" "$R/fs/cd0"; do
        if [ -n "$C" ]; then
            if [ -f "$C/oemunlocker/plan3g.txt" ]; then echo "$C"; return 0; fi
            if [ -f "$C/oemunlocker/install_3gplus.sh" ]; then echo "$C"; return 0; fi
        fi
    done
    return 1
}

now() { date 2>/dev/null || echo "(no clock)"; }
LOGFILE=""
log() {
    echo "$1"
    if [ -n "$LOGFILE" ]; then echo "$1" >> "$LOGFILE"; fi
}

# size of a file in bytes, "" if missing (ls -l field 5)
fsize() {
    if [ ! -f "$1" ]; then echo ""; return 0; fi
    set -- `ls -l "$1"`
    echo "$5"
}

mount_rw() {   # mount a path writable; harmless if already writable or if mount is absent
    if command -v mount >/dev/null 2>&1; then mount -uw "$1" >/dev/null 2>&1; fi
    return 0
}
mount_ro() {
    if command -v mount >/dev/null 2>&1; then mount -ur "$1" >/dev/null 2>&1; fi
    return 0
}

read_unit_train() {
    # the unit's release/version string (format/path is unproven on 3G+; the probe reports what it finds)
    for VF in "$R/net/rcc/dev/shmem/version.txt" "$R/dev/shmem/version.txt" \
              "$PERSIST/SWDL/MainUnit-version2.txt" "$PERSIST/SWDL/update.txt"; do
        if [ -f "$VF" ]; then
            T=`awk '{ if (match($0,/HN\+?R?_[A-Za-z0-9_+.-]*K[0-9]+_[0-9]+/)) { print substr($0,RSTART,RLENGTH); exit } }' "$VF"`
            if [ -z "$T" ]; then T=`awk '/[Rr]elease|SWVersion|SW_VERSION/ { if (match($0,/K[0-9]+_[0-9]+/)) { print substr($0,RSTART,RLENGTH); exit } }' "$VF"`; fi
            if [ -n "$T" ]; then echo "$T"; return 0; fi
        fi
    done
    echo ""
    return 0
}

ktoken() {   # the K<digits> token of a release/train string, e.g. K0942
    echo "$1" | awk '{ if (match($0,/K[0-9]+/)) print substr($0,RSTART,RLENGTH); else print "" }'
}

# 0 = compatible (same K-token, or the unit string is unknown); 1 = clearly different
release_ok() {   # $1 = unit string, $2 = card RELEASE
    UK=`ktoken "$1"`; CK=`ktoken "$2"`
    if [ -z "$1" ] || [ -z "$UK" ]; then return 0; fi   # unknown unit string: do not refuse (untested platform)
    if [ "$UK" = "$CK" ]; then return 0; fi
    return 1
}

# ---- SUM check (sum3g.awk) ----
verify_sum() {
    if [ ! -f "$OD/sum3g.awk" ]; then ERR="no oemunlocker/sum3g.awk on the card"; return 1; fi
    CK=`awk -f "$OD/sum3g.awk" "$PLAN" 2>&1`
    case "$CK" in
        "OK "*) return 0 ;;
        *) ERR="plan3g.txt SUM check failed ($CK)"; return 1 ;;
    esac
}

HDR_OK=0
read_header() {
    H1=`awk 'NR==1{print $1" "$2}' "$PLAN"`
    H2=`awk 'NR==2{print $1" "$2}' "$PLAN"`
    P_TRAIN=`awk '$1=="TRAIN"{print $2; exit}' "$PLAN"`
    P_REL=`awk '$1=="RELEASE"{print $2; exit}' "$PLAN"`
    if [ "$H1" != "OEMU card3g/1" ]; then ERR="bad OEMU header"; return 1; fi
    if [ "$H2" != "MARK $MARK" ]; then ERR="bad MARK header"; return 1; fi
    HDR_OK=1
    return 0
}

# ---- state helpers ----
idx_has() { grep -q "	$1	" "$STATE/backup.idx" 2>/dev/null; }

backup_one() {   # $1 = unit abs path (under $R). Record FILE/ABSENT once; also copy to card backup.
    P="$1"
    REL=`echo "$P" | sed "s#^$R##; s#^/##"`
    if idx_has "/$REL"; then return 0; fi
    if [ -f "$P" ]; then
        SZ=`fsize "$P"`
        BDIR="$STATE/backup/`dirname "$REL"`"
        if ! mkdir -p "$BDIR"; then ERR="cannot make $BDIR"; return 1; fi
        if ! cp "$P" "$STATE/backup/$REL.oemu_tmp"; then ERR="backup copy failed $P"; return 1; fi
        if ! mv -f "$STATE/backup/$REL.oemu_tmp" "$STATE/backup/$REL"; then ERR="backup mv failed $P"; return 1; fi
        echo "FILE	/$REL	$SZ" >> "$STATE/backup.idx"
        # card copy (second copy for manual repair)
        CBD="$OD/backup/`dirname "$REL"`"
        if [ ! -f "$OD/backup/$REL" ]; then
            mkdir -p "$CBD" 2>/dev/null
            cp "$P" "$OD/backup/$REL" 2>/dev/null
        fi
    else
        echo "ABSENT	/$REL	0" >> "$STATE/backup.idx"
    fi
    return 0
}

op_put() {   # cardsrc unitpath mode size
    SRC="$OD/$1"; DST="$R$2"; MODE="$3"; WANT="$4"
    if [ ! -f "$SRC" ]; then ERR="payload missing: $1"; return 1; fi
    HAVE=`fsize "$SRC"`
    if [ "$HAVE" != "$WANT" ]; then ERR="payload size $1 is $HAVE not $WANT"; return 1; fi
    mount_rw "$R/HBpersistence"; mount_rw "/"
    if ! backup_one "$DST"; then return 1; fi
    DDIR=`dirname "$DST"`
    if [ ! -d "$DDIR" ]; then
        REL=`echo "$DST" | sed "s#^$R##; s#^/##"`
        echo "DIR	/`dirname "$REL"`	0" >> "$STATE/backup.idx"
        if ! mkdir -p "$DDIR"; then ERR="cannot make $DDIR"; return 1; fi
    fi
    if ! cp "$SRC" "$DST.oemu_tmp"; then ERR="copy failed $2"; return 1; fi
    chmod "$MODE" "$DST.oemu_tmp" 2>/dev/null
    GOT=`fsize "$DST.oemu_tmp"`
    if [ "$GOT" != "$WANT" ]; then rm -f "$DST.oemu_tmp"; ERR="short write $2 ($GOT/$WANT)"; return 1; fi
    if ! mv -f "$DST.oemu_tmp" "$DST"; then ERR="mv failed $2"; return 1; fi
    log "  PUT $2 ($WANT bytes, mode $MODE)"
    return 0
}

op_del() {   # unitpath
    DST="$R$1"
    mount_rw "$R/HBpersistence"; mount_rw "/"
    if ! backup_one "$DST"; then return 1; fi
    rm -f "$DST"
    log "  DEL $1"
    return 0
}

apply_ops() {
    # feed every op line (after the 5-line header, before SUM) as K<TAB>fields...
    awk 'BEGIN{FS="\t"} NR>5 && $1!="SUM" {print}' "$PLAN" > "$STATE/ops.tmp"
    while IFS='	' read -r K A B C D; do
        if [ -z "$K" ]; then continue; fi
        case "$K" in
            PUT) if ! op_put "$A" "$B" "$C" "$D"; then return 1; fi ;;
            DEL) if ! op_del "$A"; then return 1; fi ;;
            *) ERR="unknown op $K"; return 1 ;;
        esac
    done < "$STATE/ops.tmp"
    rm -f "$STATE/ops.tmp"
    return 0
}

undo_all() {
    if [ ! -f "$STATE/backup.idx" ]; then return 0; fi
    mount_rw "$R/HBpersistence"; mount_rw "/"
    # pass 1 (FILE/ABSENT), last to first
    tac "$STATE/backup.idx" 2>/dev/null > "$STATE/rev.tmp" || sed '1!G;h;$!d' "$STATE/backup.idx" > "$STATE/rev.tmp"
    while IFS='	' read -r K P S; do
        case "$K" in
            FILE)
                REL=`echo "$P" | sed 's#^/##'`
                rm -f "$R$P.oemu_tmp"
                if cp "$STATE/backup/$REL" "$R$P.oemu_tmp"; then mv -f "$R$P.oemu_tmp" "$R$P"; else log "  restore FAILED $P"; fi ;;
            ABSENT) rm -f "$R$P.oemu_tmp" "$R$P" ;;
        esac
    done < "$STATE/rev.tmp"
    # pass 2 (DIR), last to first
    while IFS='	' read -r K P S; do
        if [ "$K" = "DIR" ]; then rmdir "$R$P" 2>/dev/null; fi
    done < "$STATE/rev.tmp"
    rm -f "$STATE/rev.tmp"
    return 0
}

# =========================================================================== modes
MODE="$1"
CARD=`find_card`
if [ -z "$CARD" ]; then echo "OEMU_NO_CARD"; exit 1; fi
OD="$CARD/oemunlocker"
PLAN="$OD/plan3g.txt"
mkdir -p "$OD/logs" 2>/dev/null

if [ -z "$MODE" ]; then
    MODE=install
    for F in "$OD"/UNINSTALL* "$OD"/uninstall*; do if [ -f "$F" ]; then MODE=uninstall; fi; done
    for F in "$OD"/PROBE* "$OD"/STATUS* "$OD"/probe* "$OD"/status*; do if [ -f "$F" ]; then MODE=probe; fi; done
fi

# next free log number
N=1
while [ -f "$OD/logs/${MODE}_$N.txt" ]; do N=`expr $N + 1`; done
LOGFILE="$OD/logs/${MODE}_$N.txt"
log "OEMUnlocker 3G+ installer card3g/1 - $MARK"
log "mode=$MODE  time=`now`"

UTRAIN=`read_unit_train`
log "unit train/release: ${UTRAIN:-unknown}"

if [ "$MODE" = "probe" ]; then
    log "--- PROBE (reads only, changes nothing) ---"
    log "persistence writable test: (not attempted in probe)"
    log "lsd dir listing:"; ls -l "$R/lsd" 2>/dev/null | sed 's/^/    /' | head -40 >> "$LOGFILE"
    log "engdefs listing:"; ls -l "$PERSIST/engdefs" 2>/dev/null | sed 's/^/    /' | head -40 >> "$LOGFILE"
    log "GEM sqlite present: `[ -f "$PERSIST/sqlite.xml" ] && echo yes || echo no`"
    log "GEM AppDevelopment.jar present: `[ -f "$R/lsd/AppDevelopment.jar" ] && echo yes || echo no`"
    log "DataPST.db present: `[ -f "$PERSIST/DataPST.db" ] && echo yes || echo no`"
    if [ -f "$PLAN" ]; then
        if verify_sum; then log "card plan3g.txt SUM: OK"; else log "card plan3g.txt SUM: $ERR"; fi
        read_header >/dev/null 2>&1
        log "card is built for TRAIN=$P_TRAIN RELEASE=$P_REL"
        if release_ok "$UTRAIN" "$P_REL"; then
            log "release match: OK (unit=${UTRAIN:-unknown} card=$P_REL)"
        else
            log "release match: DIFFERENT (unit=$UTRAIN card=$P_REL) - an install would be REFUSED"
        fi
    fi
    log "OEMU_PROBE_OK"
    exit 0
fi

# install / uninstall both need the plan header verified
if [ ! -f "$PLAN" ]; then log "OEMU_REFUSED (no plan3g.txt)"; exit 1; fi
if ! verify_sum; then log "OEMU_REFUSED ($ERR)"; exit 1; fi
if ! read_header; then log "OEMU_REFUSED ($ERR)"; exit 1; fi
if ! release_ok "$UTRAIN" "$P_REL"; then
    log "OEMU_REFUSED (release mismatch: unit=$UTRAIN card=$P_REL)"; exit 1
fi

if [ "$MODE" = "uninstall" ]; then
    log "--- UNINSTALL ---"
    if [ ! -f "$STATE/backup.idx" ]; then log "not installed; nothing to do"; log "OEMU_UNINSTALL_OK"; exit 0; fi
    echo uninstall > "$STATE/journal"
    undo_all
    if ! rm -rf "$STATE"; then log "OEMU_UNINSTALL_FAILED"; exit 3; fi
    mount_ro "/"
    log "OEMU_UNINSTALL_OK"
    exit 0
fi

# install
log "--- INSTALL (TRAIN=$P_TRAIN RELEASE=$P_REL) ---"
if ! mkdir -p "$STATE/backup"; then log "OEMU_REFUSED (cannot make state dir $STATE)"; exit 1; fi
if [ -f "$STATE/journal" ]; then log "previous run interrupted: undoing first"; undo_all; fi
echo install > "$STATE/journal"
if ! apply_ops; then
    log "install FAILED ($ERR); rolling back"
    undo_all
    rm -f "$STATE/journal"
    log "OEMU_INSTALL_FAILED"
    exit 2
fi
cp "$PLAN" "$STATE/installed.txt" 2>/dev/null
rm -f "$STATE/journal"
if command -v sync >/dev/null 2>&1; then sync; fi
mount_ro "/"
log "OEMU_INSTALL_OK"
exit 0
