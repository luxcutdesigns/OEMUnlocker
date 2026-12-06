#!/bin/sh
# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR
# On-car installer for card/1 (installer/PLAN_OPS.md is the spec).
#   sh install.sh <card root> [install|uninstall|status|auto]
# Exit: 0 ok, 1 refused (nothing changed), 2 failed and rolled back, 3 failed and undo incomplete.
# OEMU_ROOT: fake root for tests (empty on the car). Unit files are "$R/mnt/app/...". mount is always called
#   on the literal /mnt/app (tests put a stub mount first in PATH; with OEMU_ROOT set the unit PATH is appended,
#   not prepended, so the stub wins).
# OEMU_FAIL_AT (tests): <n> fail before op n, B<n> fail before backing up target n, K<n> stop dead after op n
#   (simulated power loss: no rollback, no remount, exit 9). Ops count from 1 after the 5 header lines.
# Shell rules: no set -e, no "[ ] &&" chains, no tr/stat/cmp/mktemp/local/printf; every result checked.

UNIT_PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin
R=$OEMU_ROOT
if [ -n "$R" ]; then
    PATH=$PATH:$UNIT_PATH
else
    PATH=$UNIT_PATH:$PATH
fi
export PATH

CARD=$1
MODE=$2
if [ -z "$MODE" ]; then MODE=install; fi
MARK=7.wolslaeR
OD=$CARD/oemunlocker
PLAN=$OD/plan.txt
APP=$R/mnt/app
ST=$APP/oemunlocker
BK=$ST/backup
IDX=$ST/backup.idx
JR=$ST/journal
INST=$ST/installed.txt
RT_PARENT=$APP/eso/oemunlocker
RT=$RT_PARENT/state
LSD=/mnt/app/eso/hmi/lsd/lsd.sh
TAB='	'
LOG=
DBG=
MOUNTED=0
ERR=
SZ=

# ---------------------------------------------------------------- helpers

log()
{
    echo "$*"
    if [ -n "$LOG" ]; then echo "$*" >> "$LOG"; fi
    if [ -n "$DBG" ]; then echo "$*" >> "$DBG"; fi
}

# fsize <file>: SZ = size in bytes (ls -l field 5), empty if missing
fsize()
{
    SZ=
    if [ -f "$1" ]; then
        SZ=`ls -l "$1" 2>/dev/null | $AWK '{ print $5 }'`
    fi
}

# mkdirs <dir>: make missing folders one level at a time (no -p)
mkdirs()
{
    MK_L=
    MK_D=$1
    while [ ! -d "$MK_D" ]; do
        if [ -z "$MK_D" ]; then return 1; fi
        MK_L="$MK_D $MK_L"
        MK_D=${MK_D%/*}
    done
    for MK_D in $MK_L; do
        if ! mkdir "$MK_D" 2>/dev/null; then
            if [ ! -d "$MK_D" ]; then return 1; fi
        fi
    done
    return 0
}

# copy_checked <src> <dst> <size> <keep mode 0|1>: via <dst>.oemu_tmp, size check, mv -f
copy_checked()
{
    rm -f "$2.oemu_tmp"
    if [ "$4" = 1 ]; then
        if ! cp -p "$1" "$2.oemu_tmp"; then ERR="copy failed: $1"; rm -f "$2.oemu_tmp"; return 1; fi
    else
        if ! cp "$1" "$2.oemu_tmp"; then ERR="copy failed: $1"; rm -f "$2.oemu_tmp"; return 1; fi
    fi
    fsize "$2.oemu_tmp"
    if [ "$SZ" != "$3" ]; then ERR="short copy: $2 ($SZ, want $3)"; rm -f "$2.oemu_tmp"; return 1; fi
    if ! mv -f "$2.oemu_tmp" "$2"; then ERR="mv failed: $2"; rm -f "$2.oemu_tmp"; return 1; fi
    return 0
}

mount_rw()
{
    if mount -uw /mnt/app; then MOUNTED=1; return 0; fi
    return 1
}

mount_ro()
{
    if [ "$MOUNTED" = 1 ]; then
        sync
        if ! mount -ur /mnt/app; then log "warning: mount -ur /mnt/app failed"; fi
        MOUNTED=0
    fi
}

# idx_get <path>: IK = FILE|ABSENT|DIR or empty, IS = size
idx_get()
{
    IK=
    IS=
    if [ -f "$IDX" ]; then
        while read -r G_K G_P G_S; do
            if [ "$G_P" = "$1" ]; then IK=$G_K; IS=$G_S; fi
        done < "$IDX"
    fi
}

idx_add()
{
    if ! echo "$1$TAB$2$TAB$3" >> "$IDX"; then ERR="cannot write backup.idx"; return 1; fi
    return 0
}

# fault <tag>: test hook, returns 0 when OEMU_FAIL_AT asks for a failure here
fault()
{
    if [ -n "$OEMU_FAIL_AT" ]; then
        if [ "$OEMU_FAIL_AT" = "$1" ]; then ERR="injected failure at $1"; return 0; fi
    fi
    return 1
}

# rmdirs_up <dir> <stop>: remove empty folders upward, never <stop> itself
rmdirs_up()
{
    RU_D=$1
    while [ "$RU_D" != "$2" ]; do
        if [ -z "$RU_D" ]; then return 0; fi
        if ! rmdir "$RU_D" 2>/dev/null; then return 0; fi
        RU_D=${RU_D%/*}
    done
    return 0
}

# ---------------------------------------------------------------- undo

# restore_entry <kind> <path> <size>: put one backup.idx entry back (FILE / ABSENT)
restore_entry()
{
    rm -f "$R$2.oemu_tmp"
    if [ "$1" = FILE ]; then
        if [ ! -f "$BK$2" ]; then ERR="backup missing: $2"; return 1; fi
        if ! copy_checked "$BK$2" "$R$2" "$3" 1; then return 1; fi
        log "restored $2"
    fi
    if [ "$1" = ABSENT ]; then
        rm -f "$R$2"
        if [ -f "$R$2" ]; then ERR="cannot remove $2"; return 1; fi
        log "removed $2"
    fi
    return 0
}

# undo_all: every backup.idx entry back, last to first (files first, then folders), then the state folder goes
undo_all()
{
    if [ ! -d "$ST" ]; then return 0; fi
    UNDO_OK=1
    REV=
    if [ -f "$IDX" ]; then
        while read -r U_K U_P U_S; do
            REV="$U_K|$U_P|$U_S $REV"
        done < "$IDX"
    fi
    for U_E in $REV; do
        U_K=${U_E%%|*}
        U_R=${U_E#*|}
        U_P=${U_R%%|*}
        U_S=${U_R#*|}
        if [ "$U_K" != DIR ]; then
            if ! restore_entry "$U_K" "$U_P" "$U_S"; then
                log "UNDO ERROR: $ERR"
                UNDO_OK=0
            fi
        fi
    done
    for U_E in $REV; do
        U_K=${U_E%%|*}
        U_R=${U_E#*|}
        U_P=${U_R%%|*}
        if [ "$U_K" = DIR ]; then
            if [ -d "$R$U_P" ]; then
                if rmdir "$R$U_P" 2>/dev/null; then
                    log "removed folder $U_P"
                else
                    log "folder left (not empty): $U_P"
                fi
            fi
        fi
    done
    if [ "$UNDO_OK" = 1 ]; then
        rm -r "$ST"
        if [ -d "$ST" ]; then log "UNDO ERROR: cannot remove $ST"; return 1; fi
        return 0
    fi
    return 1
}

# ---------------------------------------------------------------- plan

VAL_AWK='
function upath(p) {
    if (substr(p, 1, 9) != "/mnt/app/") return 0
    if (p ~ /\/\//) return 0
    if (p ~ /\/\.\.?\//) return 0
    if (p ~ /\/\.\.?$/) return 0
    if (p ~ /\/$/) return 0
    if (p == "/mnt/app/oemunlocker") return 0
    if (substr(p, 1, 21) == "/mnt/app/oemunlocker/") return 0
    return 1
}
function bad(m) { if (err == "") err = "line " NR ": " m }
function mpath(p) {
    if (substr(p, 1, 31) == "/mnt/system/etc/eso/production/") p = "/mnt/app/x/" substr(p, 32)
    if (p == "/mnt/app/eso") return 0
    if (p == "/mnt/app/eso/hmi") return 0
    if (p == "/mnt/app/eso/lib") return 0
    return upath(p)
}
BEGIN {
    FS = "\t"; split("OEMU MARK TRAIN PLAN BUILD", HK, " ")
    MF["MIGRESTORE"] = 3; MF["MIGLSD"] = 1; MF["MIGDEL"] = 1; MF["MIGGLOB"] = 2; MF["MIGRMDIR"] = 2; MF["MIGSTOCK"] = 3
}
{
    if (sum) { bad("text after SUM"); next }
    for (i = 1; i <= NF; i++) if ($i !~ /^[A-Za-z0-9._\/+=:,-]+$/) bad("bad field")
    if (NR <= 5) {
        if ($1 != HK[NR]) bad("header " HK[NR] " expected")
        if (NF != 2) bad("header needs 1 field")
        if (NR == 1) if ($2 != "card/1") bad("not card/1")
        if (NR == 2) if ($2 != "7.wolslaeR") bad("bad MARK")
        next
    }
    if ($1 == "SUM") { sum = 1; if (NF != 2) bad("SUM"); next }
    if ($1 == "EXPECT") {
        if (NF != 4) bad("EXPECT fields")
        if (!upath($2)) bad("bad path")
        if ($3 !~ /^(-1|[0-9]+)$/) bad("EXPECT size")
        if ($4 != "warn") if ($4 != "stop") bad("EXPECT warn|stop")
        next
    }
    if ($1 == "PUT") {
        if (NF != 5) bad("PUT fields")
        if (substr($2, 1, 8) != "payload/") bad("PUT src")
        if ($2 ~ /(^|\/)\.\.(\/|$)/) bad("PUT src ..")
        if (!upath($3)) bad("bad path")
        if ($4 !~ /^[0-7][0-7][0-7][0-7]?$/) bad("PUT mode")
        if ($5 !~ /^[0-9]+$/) bad("PUT size")
        if ($3 in T) bad("path twice")
        T[$3] = 1
        next
    }
    if ($1 == "DEL") {
        if (NF != 2) bad("DEL fields")
        if (!upath($2)) bad("bad path")
        if ($2 in T) bad("path twice")
        T[$2] = 1
        next
    }
    if ($1 == "LSDJAR") {
        if (NF != 2) bad("LSDJAR fields")
        if (!upath($2)) bad("bad path")
        if (substr($2, 1, 13) != "/mnt/app/eso/") bad("LSDJAR not under /mnt/app/eso/")
        lsd = 1
        next
    }
    if ($1 ~ /^MIG(RESTORE|DEL|GLOB|RMDIR|STOCK|LSD)$/) {
        if (NF != 1 + MF[$1]) bad($1 " fields")
        if ($1 == "MIGLSD") { if ($2 !~ /^[^\/]+\.jar$/) bad("MIGLSD jar name"); next }
        if (!mpath($2)) bad("bad migration path")
        if ($1 == "MIGRESTORE") if (!mpath($3)) bad("bad migration path")
        if ($1 == "MIGRMDIR") if ($3 != "-") if (!mpath($3)) bad("bad guard path")
        if ($1 == "MIGSTOCK") if (substr($3, 1, 14) != "payload/stock/") bad("MIGSTOCK src")
        if ($1 == "MIGSTOCK") if ($4 !~ /^[0-9]+$/) bad("MIGSTOCK size")
        next
    }
    bad("unknown op " $1)
}
END {
    if (!sum) bad("no SUM line")
    if (lsd) if ("/mnt/app/eso/hmi/lsd/lsd.sh" in T) bad("lsd.sh is PUT/DEL with LSDJAR")
    print err
}'

# load_plan: OPS = "OP|f1|f2|f3|f4" words, TARGETS = " p1 p2 ... ", LSD_ENTS = class path entries
load_plan()
{
    OPS=`$AWK 'BEGIN { FS = "\t" } NR > 5 { if ($1 != "SUM") { s = $1; for (i = 2; i <= NF; i++) s = s "|" $i; print s } }' "$PLAN"`
    P_TRAIN=`$AWK 'BEGIN { FS = "\t" } $1 == "TRAIN" { print $2; exit }' "$PLAN"`
    P_BUILD=`$AWK 'BEGIN { FS = "\t" } $1 == "BUILD" { print $2; exit }' "$PLAN"`
    TARGETS=" "
    LSD_ENTS=
    for O_E in $OPS; do
        split_op "$O_E"
        O_T=
        if [ "$O_OP" = PUT ]; then O_T=$O_2; fi
        if [ "$O_OP" = DEL ]; then O_T=$O_1; fi
        if [ "$O_OP" = LSDJAR ]; then
            O_T=$LSD
            LSD_ENTS="$LSD_ENTS ${O_1#/mnt/app}"
        fi
        if [ -n "$O_T" ]; then
            case "$TARGETS" in
                *" $O_T "*) ;;
                *) TARGETS="$TARGETS$O_T " ;;
            esac
        fi
    done
}

split_op()
{
    O_OP=${1%%|*}
    O_R=${1#*|}
    O_1=${O_R%%|*}; O_R=${O_R#*|}
    O_2=${O_R%%|*}; O_R=${O_R#*|}
    O_3=${O_R%%|*}; O_R=${O_R#*|}
    O_4=${O_R%%|*}
}

read_train()
{
    U_TRAIN=
    for VF in "$R/net/rcc/dev/shmem/version.txt" "$R/dev/shmem/version.txt"; do
        if [ -z "$U_TRAIN" ]; then
            if [ -f "$VF" ]; then
                U_TRAIN=`$AWK '/Current train/ { sub(/^[^=]*=/, ""); gsub(/[^A-Za-z0-9._-]/, ""); print; exit }' "$VF"`
            fi
        fi
    done
}

# ---------------------------------------------------------------- P0 preflight

preflight()
{
    if [ ! -f "$PLAN" ]; then ERR="no oemunlocker/plan.txt on the card"; return 1; fi
    if [ ! -f "$OD/sha256.awk" ]; then ERR="no oemunlocker/sha256.awk on the card"; return 1; fi
    CK=`$AWK -f "$OD/sha256.awk" "$PLAN" 2>&1`
    case "$CK" in
        OK*) log "plan.txt checksum OK" ;;
        *) ERR="plan.txt checksum does not match ($CK)"; return 1 ;;
    esac
    VE=`$AWK "$VAL_AWK" "$PLAN" 2>&1`
    if [ -n "$VE" ]; then ERR="plan.txt invalid: $VE"; return 1; fi
    load_plan
    log "plan build $P_BUILD, train $P_TRAIN"
    read_train
    if [ -z "$U_TRAIN" ]; then ERR="cannot read this unit's train (version.txt)"; return 1; fi
    log "unit train $U_TRAIN"
    if [ "$U_TRAIN" != "$P_TRAIN" ]; then ERR="card is for $P_TRAIN, this unit is $U_TRAIN"; return 1; fi
    if [ -f "$JR" ]; then log "journal found: the last run was interrupted, it is undone first"; fi
    NEED_K=8192
    MAXPUT=0
    for O_E in $OPS; do
        split_op "$O_E"
        if [ "$O_OP" = PUT ]; then
            fsize "$OD/$O_1"
            if [ -z "$SZ" ]; then ERR="payload missing: $O_1"; return 1; fi
            if [ "$SZ" != "$O_4" ]; then ERR="payload $O_1 is $SZ bytes, plan says $O_4"; return 1; fi
            if [ `expr $O_4 \> $MAXPUT` = 1 ]; then MAXPUT=$O_4; fi
        fi
        if [ "$O_OP" = MIGSTOCK ]; then
            fsize "$OD/$O_2"
            if [ "$SZ" != "$O_3" ]; then ERR="stock file $O_2 missing or not $O_3 bytes"; return 1; fi
            if [ `expr $O_3 \> $MAXPUT` = 1 ]; then MAXPUT=$O_3; fi
        fi
        if [ "$O_OP" = EXPECT ]; then
            idx_get "$O_1"
            E_SZ=-1
            if [ "$IK" = FILE ]; then E_SZ=$IS; fi
            if [ -z "$IK" ]; then
                fsize "$R$O_1"
                if [ -n "$SZ" ]; then E_SZ=$SZ; fi
            fi
            if [ "$E_SZ" != "$O_2" ]; then
                if [ "$O_3" = stop ]; then ERR="EXPECT $O_1: size $E_SZ, plan wants $O_2"; return 1; fi
                log "warning: EXPECT $O_1: size $E_SZ, plan wants $O_2"
            fi
        fi
    done
    for T_P in $TARGETS; do
        idx_get "$T_P"
        if [ -z "$IK" ]; then
            if [ -d "$R$T_P" ]; then ERR="target is a folder: $T_P"; return 1; fi
            fsize "$R$T_P"
            if [ -n "$SZ" ]; then NEED_K=`expr $NEED_K + $SZ / 1024 + 1`; fi
        fi
    done
    NEED_K=`expr $NEED_K + $MAXPUT / 1024 + 1`
    FREE_K=`df -k "$APP" 2>/dev/null | $AWK 'NR > 1 { if (NF >= 4) v = $(NF - 2) } END { print v }'`
    case "$FREE_K" in
        ''|*[!0-9]*) log "free space unknown (need about $NEED_K KB)" ;;
        *)
            log "free space $FREE_K KB, need $NEED_K KB"
            if [ `expr $FREE_K \< $NEED_K` = 1 ]; then ERR="not enough free space on /mnt/app"; return 1; fi
            ;;
    esac
    return 0
}

check_tools()
{
    if ! command -v sh >/dev/null 2>&1; then log "tools not checked (no command -v)"; return 0; fi
    MISSING=
    for TL in cp mv rm mkdir rmdir chmod ls mount sync expr; do
        if ! command -v $TL >/dev/null 2>&1; then MISSING="$MISSING $TL"; fi
    done
    if [ -n "$MISSING" ]; then ERR="missing tools:$MISSING"; return 1; fi
    return 0
}

# ---------------------------------------------------------------- P2 reconcile, P3 backup

reconcile()
{
    if [ ! -f "$IDX" ]; then return 0; fi
    ALL=
    while read -r C_K C_P C_S; do
        ALL="$ALL $C_K|$C_P|$C_S"
    done < "$IDX"
    DROPPED=" "
    DROPF=
    for C_E in $ALL; do
        C_K=${C_E%%|*}; C_R=${C_E#*|}; C_P=${C_R%%|*}; C_S=${C_R#*|}
        if [ "$C_K" != DIR ]; then
            case "$TARGETS" in
                *" $C_P "*) ;;
                *)
                    if ! restore_entry "$C_K" "$C_P" "$C_S"; then return 1; fi
                    DROPPED="$DROPPED$C_P "
                    if [ "$C_K" = FILE ]; then DROPF="$DROPF $C_P"; fi
                    ;;
            esac
        fi
    done
    REV=
    for C_E in $ALL; do REV="$C_E $REV"; done
    for C_E in $REV; do
        C_K=${C_E%%|*}; C_R=${C_E#*|}; C_P=${C_R%%|*}
        if [ "$C_K" = DIR ]; then
            if [ ! -d "$R$C_P" ]; then
                DROPPED="$DROPPED$C_P "
            else
                if rmdir "$R$C_P" 2>/dev/null; then
                    log "removed folder $C_P"
                    DROPPED="$DROPPED$C_P "
                fi
            fi
        fi
    done
    rm -f "$IDX.oemu_tmp"
    if ! true > "$IDX.oemu_tmp"; then ERR="cannot write backup.idx"; return 1; fi
    for C_E in $ALL; do
        C_K=${C_E%%|*}; C_R=${C_E#*|}; C_P=${C_R%%|*}; C_S=${C_R#*|}
        case "$DROPPED" in
            *" $C_P "*) ;;
            *)
                if ! echo "$C_K$TAB$C_P$TAB$C_S" >> "$IDX.oemu_tmp"; then ERR="cannot write backup.idx"; return 1; fi
                ;;
        esac
    done
    if ! mv -f "$IDX.oemu_tmp" "$IDX"; then ERR="cannot write backup.idx"; return 1; fi
    for C_P in $DROPF; do
        rm -f "$BK$C_P"
        rmdirs_up "$BK${C_P%/*}" "$BK"
    done
    return 0
}

# card_copy <path> <size>: second copy of an original on the card (skipped when already there with that size)
card_copy()
{
    fsize "$OD/backup$1"
    if [ "$SZ" = "$2" ]; then return 0; fi
    if ! mkdirs "$OD/backup${1%/*}"; then ERR="cannot make card backup folder for $1"; return 1; fi
    if ! copy_checked "$BK$1" "$OD/backup$1" "$2" 0; then ERR="card copy failed: $ERR"; return 1; fi
    return 0
}

backup_targets()
{
    B_N=0
    for T_P in $TARGETS; do
        B_N=`expr $B_N + 1`
        if fault "B$B_N"; then return 1; fi
        idx_get "$T_P"
        if [ -z "$IK" ]; then
            if [ -f "$R$T_P" ]; then
                fsize "$R$T_P"
                B_S=$SZ
                if ! mkdirs "$BK${T_P%/*}"; then ERR="cannot make backup folder for $T_P"; return 1; fi
                if ! copy_checked "$R$T_P" "$BK$T_P" "$B_S" 1; then return 1; fi
                if ! card_copy "$T_P" "$B_S"; then return 1; fi
                if ! idx_add FILE "$T_P" "$B_S"; then return 1; fi
                log "backed up $T_P ($B_S bytes)"
            else
                if [ -d "$R$T_P" ]; then ERR="target is a folder: $T_P"; return 1; fi
                if ! idx_add ABSENT "$T_P" 0; then return 1; fi
                log "new file $T_P"
            fi
        else
            if [ "$IK" = FILE ]; then
                if ! card_copy "$T_P" "$IS"; then return 1; fi
            fi
        fi
    done
    return 0
}

# ---------------------------------------------------------------- P2 migration (PLAN_OPS.md section 9)

MIG_INC=0
ARCHIVED=" "
SYSMOUNTED=0

mig_inc()
{
    MIG_INC=1
    log "MIGRATE_INCOMPLETE $1 $2"
}

# ours <path>: true when the path, or anything below it, is in backup.idx
ours()
{
    if [ ! -f "$IDX" ]; then return 1; fi
    while read -r W_K W_P W_S; do
        if [ "$W_P" = "$1" ]; then return 0; fi
        case "$W_P" in "$1"/*) return 0 ;; esac
    done < "$IDX"
    return 1
}

sys_rw()
{
    case "$1" in /mnt/system/*) ;; *) return 0 ;; esac
    if [ "$SYSMOUNTED" = 1 ]; then return 0; fi
    if mount -uw /mnt/system; then SYSMOUNTED=1; return 0; fi
    return 1
}

has_text()
{
    V_H=`$AWK -v s="$2" 'index($0, s) { print "y"; exit }' "$1" 2>/dev/null`
    if [ -n "$V_H" ]; then return 0; fi
    return 1
}

tree_size()
{
    ls -laR "$1" 2>/dev/null | $AWK '/^-/ { s += $5; n++ } END { print n + 0, s + 0 }'
}

# archive <path>: copy to <card>/oemunlocker/migrated/<path> before it is changed (first copy of a run wins)
archive()
{
    V_C=$OD/migrated$1
    case "$ARCHIVED" in *" $1 "*) return 0 ;; esac
    if ! mkdirs "${V_C%/*}"; then return 1; fi
    if [ -d "$R$1" ]; then
        if [ -d "$V_C" ]; then rm -r "$V_C"; fi
        if ! cp -r "$R$1" "$V_C"; then return 1; fi
        if [ "`tree_size "$R$1"`" != "`tree_size "$V_C"`" ]; then return 1; fi
    else
        fsize "$R$1"
        V_S=$SZ
        fsize "$V_C"
        if [ "$SZ" != "$V_S" ]; then
            if ! copy_checked "$R$1" "$V_C" "$V_S" 0; then return 1; fi
        fi
    fi
    ARCHIVED="$ARCHIVED$1 "
    return 0
}

# mig_prep <path>: skip ours, remount, archive. 0 = go on.
mig_prep()
{
    if ours "$1"; then log "migrate: $1 is ours, skipped"; return 1; fi
    if ! sys_rw "$1"; then mig_inc "$1" "remount failed"; return 1; fi
    if ! archive "$1"; then mig_inc "$1" "archive copy failed"; return 1; fi
    return 0
}

mig_del()
{
    if [ -d "$R$1" ]; then mig_inc "$1" "is a folder"; return 0; fi
    if [ ! -f "$R$1" ]; then return 0; fi
    if ! mig_prep "$1"; then return 0; fi
    rm -f "$R$1"
    if [ -f "$R$1" ]; then mig_inc "$1" "cannot remove"; return 0; fi
    log "migrate: removed $1"
}

mig_glob()
{
    if [ ! -d "$R$1" ]; then return 0; fi
    for V_F in "$R$1"/* "$R$1"/.*; do
        V_N=${V_F##*/}
        case "$V_N" in
            "$2"*) if [ -f "$V_F" ]; then mig_del "$1/$V_N"; fi ;;
        esac
    done
}

mig_restore()
{
    if [ ! -f "$R$1" ]; then return 0; fi
    if ! has_text "$R$1" "$3"; then return 0; fi
    if [ ! -f "$R$2" ]; then mig_inc "$1" "no saved original $2"; return 0; fi
    if ! mig_prep "$1"; then return 0; fi
    if ! mig_prep "$2"; then return 0; fi
    fsize "$R$2"
    if ! copy_checked "$R$2" "$R$1" "$SZ" 1; then mig_inc "$1" "$ERR"; return 0; fi
    rm -f "$R$2"
    log "migrate: restored $1 from $2"
}

mig_rmdir()
{
    if [ ! -d "$R$1" ]; then return 0; fi
    if [ "$2" != "-" ]; then
        if has_text "$R$2" "${1#/mnt/app}"; then mig_inc "$1" "still named in $2"; return 0; fi
    fi
    if ! mig_prep "$1"; then return 0; fi
    rm -r "$R$1"
    if [ -d "$R$1" ]; then mig_inc "$1" "cannot remove"; return 0; fi
    log "migrate: removed folder $1"
}

MIGLSD_AWK='
BEGIN {
    a = "BOOTCLASSPATH=\"$BOOTCLASSPATH:/eso/hmi/lsd/jars/" n "\""
    b = "BOOTCLASSPATH=\"$BOOTCLASSPATH -Xbootclasspath/p:$BASE_DIR/lsd/jars/" n "\""
    anc = "BOOTCLASSPATH=\"$BOOTCLASSPATH:$LSD_DIR/lsd.jxe\""; s = "/" n
}
{
    t = $0; sub(/^[ \t]+/, "", t)
    if (t == a) { d++; next }
    if (t == b) { d++; next }
    if (index($0, s "\"")) j++
    else if (index($0, s ":")) j++
    if ($0 == anc) k++
    if (index($0, "-Xbootclasspath:$BOOTCLASSPATH")) x++
    if (w) print
}
END { if (!w) print d + 0, j + 0, k + 0, x + 0 }'

mig_lsd()
{
    if [ ! -f "$R$LSD" ]; then return 0; fi
    set -- "$1" `$AWK -v n="$1" -v w=0 "$MIGLSD_AWK" "$R$LSD"`
    if [ "$3" != 0 ]; then mig_inc "$LSD" "$1 is joined with other jars"; return 0; fi
    if [ "$2" = 0 ]; then return 0; fi
    if [ "$4" = 0 ]; then mig_inc "$LSD" "anchor line missing"; return 0; fi
    if [ "$5" = 0 ]; then mig_inc "$LSD" "launch line missing"; return 0; fi
    if ! mig_prep "$LSD"; then return 0; fi
    rm -f "$R$LSD.oemu_tmp"
    if ! cp -p "$R$LSD" "$R$LSD.oemu_tmp"; then mig_inc "$LSD" "copy failed"; return 0; fi
    if ! $AWK -v n="$1" -v w=1 "$MIGLSD_AWK" "$R$LSD" > "$R$LSD.oemu_tmp"; then
        rm -f "$R$LSD.oemu_tmp"; mig_inc "$LSD" "write failed"; return 0
    fi
    if ! mv -f "$R$LSD.oemu_tmp" "$R$LSD"; then rm -f "$R$LSD.oemu_tmp"; mig_inc "$LSD" "mv failed"; return 0; fi
    log "migrate: lsd.sh without $1 ($2 lines)"
}

mig_stock()
{
    if [ ! -f "$R$1" ]; then return 0; fi
    if [ -f "$ST/migrated.txt" ]; then
        V_H=`$AWK -v s="$1" '$0 == s { print "y"; exit }' "$ST/migrated.txt"`
        if [ -n "$V_H" ]; then return 0; fi
    fi
    if ! mig_prep "$1"; then return 0; fi
    rm -f "$R$1.oemu_tmp"
    if ! cp -p "$R$1" "$R$1.oemu_tmp"; then mig_inc "$1" "copy failed"; return 0; fi
    if ! cp "$OD/$2" "$R$1.oemu_tmp"; then rm -f "$R$1.oemu_tmp"; mig_inc "$1" "copy failed"; return 0; fi
    fsize "$R$1.oemu_tmp"
    if [ "$SZ" != "$3" ]; then rm -f "$R$1.oemu_tmp"; mig_inc "$1" "short copy"; return 0; fi
    if ! mv -f "$R$1.oemu_tmp" "$R$1"; then rm -f "$R$1.oemu_tmp"; mig_inc "$1" "mv failed"; return 0; fi
    if ! echo "$1" >> "$ST/migrated.txt"; then log "warning: cannot write migrated.txt"; fi
    log "migrate: stock $1"
}

run_mig()
{
    for M_E in $OPS; do
        split_op "$M_E"
        case "$O_OP" in
            MIGRESTORE) mig_restore "$O_1" "$O_2" "$O_3" ;;
            MIGLSD) mig_lsd "$O_1" ;;
            MIGDEL) mig_del "$O_1" ;;
            MIGGLOB) mig_glob "$O_1" "$O_2" ;;
            MIGRMDIR) mig_rmdir "$O_1" "$O_2" ;;
            MIGSTOCK) mig_stock "$O_1" "$O_2" "$O_3" ;;
        esac
    done
    if [ "$SYSMOUNTED" = 1 ]; then
        sync
        if ! mount -ur /mnt/system; then log "warning: mount -ur /mnt/system failed"; fi
        SYSMOUNTED=0
    fi
}

# ---------------------------------------------------------------- P4 apply

LSD_AWK='
BEGIN { anc = "BOOTCLASSPATH=\"$BOOTCLASSPATH:$LSD_DIR/lsd.jxe\""; ne = split(ents, E, " ") }
FNR == NR { if ($0 == anc) na++; have[$0] = 1; next }
{
    if ($0 == anc) {
        for (i = 1; i <= ne; i++) {
            l = "BOOTCLASSPATH=\"$BOOTCLASSPATH:" E[i] "\""
            if (!(l in have)) { print l; have[l] = 1 }
        }
    }
    print
}
END { if (na != 1) exit 3 }'

LSD_CHECK_AWK='
BEGIN { anc = "BOOTCLASSPATH=\"$BOOTCLASSPATH:$LSD_DIR/lsd.jxe\""; ne = split(ents, E, " ") }
FNR == NR { no++; have[$0] = 1; next }
{ nn++; if ($0 == anc) a++; if (index($0, "-Xbootclasspath:$BOOTCLASSPATH")) x++ }
END {
    add = 0
    for (i = 1; i <= ne; i++) {
        l = "BOOTCLASSPATH=\"$BOOTCLASSPATH:" E[i] "\""
        if (!(l in have)) { add++; have[l] = 1 }
    }
    if (a == 1) if (x >= 1) if (nn == no + add) { print "OK " add; exit 0 }
    print "BAD lines " nn " want " no + add " anchor " a " launch " x
}'

do_lsd()
{
    idx_get "$LSD"
    if [ "$IK" != FILE ]; then ERR="lsd.sh not on the unit"; return 1; fi
    L_T=$R$LSD.oemu_tmp
    rm -f "$L_T"
    if ! cp -p "$BK$LSD" "$L_T"; then ERR="cannot copy lsd.sh"; return 1; fi
    if ! $AWK -v ents="$LSD_ENTS" "$LSD_AWK" "$BK$LSD" "$BK$LSD" > "$L_T"; then
        ERR="lsd.sh: anchor line not found exactly once"; rm -f "$L_T"; return 1
    fi
    L_C=`$AWK -v ents="$LSD_ENTS" "$LSD_CHECK_AWK" "$BK$LSD" "$L_T"`
    case "$L_C" in
        OK*) ;;
        *) ERR="lsd.sh check failed: $L_C"; rm -f "$L_T"; return 1 ;;
    esac
    if ! mv -f "$L_T" "$R$LSD"; then ERR="cannot replace lsd.sh"; rm -f "$L_T"; return 1; fi
    log "lsd.sh: class path entries$LSD_ENTS (${L_C#OK } added)"
    return 0
}

apply_ops()
{
    A_N=0
    LSD_DONE=0
    for O_E in $OPS; do
        A_N=`expr $A_N + 1`
        if fault "$A_N"; then return 1; fi
        split_op "$O_E"
        if [ "$O_OP" = PUT ]; then
            A_PAR=${O_2%/*}
            A_L=
            A_D=$A_PAR
            while [ ! -d "$R$A_D" ]; do
                if [ -z "$A_D" ]; then ERR="no parent for $O_2"; return 1; fi
                A_L="$A_D $A_L"
                A_D=${A_D%/*}
            done
            for A_D in $A_L; do
                if ! idx_add DIR "$A_D" 0; then return 1; fi
                if ! mkdir "$R$A_D"; then ERR="mkdir failed: $A_D"; return 1; fi
            done
            rm -f "$R$O_2.oemu_tmp"
            if ! cp "$OD/$O_1" "$R$O_2.oemu_tmp"; then ERR="copy failed: $O_1"; rm -f "$R$O_2.oemu_tmp"; return 1; fi
            if ! chmod "$O_3" "$R$O_2.oemu_tmp"; then ERR="chmod failed: $O_2"; rm -f "$R$O_2.oemu_tmp"; return 1; fi
            fsize "$R$O_2.oemu_tmp"
            if [ "$SZ" != "$O_4" ]; then ERR="short copy: $O_2"; rm -f "$R$O_2.oemu_tmp"; return 1; fi
            if ! mv -f "$R$O_2.oemu_tmp" "$R$O_2"; then ERR="mv failed: $O_2"; rm -f "$R$O_2.oemu_tmp"; return 1; fi
            log "PUT $O_2"
        fi
        if [ "$O_OP" = DEL ]; then
            if [ -d "$R$O_1" ]; then ERR="DEL target is a folder: $O_1"; return 1; fi
            if [ -f "$R$O_1" ]; then
                rm -f "$R$O_1"
                if [ -f "$R$O_1" ]; then ERR="cannot remove $O_1"; return 1; fi
                log "DEL $O_1"
            else
                log "DEL $O_1 (not there)"
            fi
        fi
        if [ "$O_OP" = LSDJAR ]; then
            if [ "$LSD_DONE" = 0 ]; then
                if ! do_lsd; then return 1; fi
                LSD_DONE=1
            fi
        fi
        if [ "$OEMU_FAIL_AT" = "K$A_N" ]; then
            log "test: stopped dead after op $A_N"
            exit 9
        fi
    done
    return 0
}

commit()
{
    fsize "$PLAN"
    if ! copy_checked "$PLAN" "$INST" "$SZ" 0; then return 1; fi
    rm -f "$JR"
    if [ -f "$JR" ]; then ERR="cannot remove journal"; return 1; fi
    return 0
}

# ---------------------------------------------------------------- modes

finish()
{
    mount_ro
    log "$1"
    exit "$2"
}

rollback()
{
    log "FAILED: $ERR"
    if undo_all; then
        log "ROLLED BACK"
        finish OEMU_INSTALL_FAILED 2
    fi
    log "UNDO INCOMPLETE: the journal stays, the next run tries again"
    finish OEMU_INSTALL_FAILED 3
}

do_install()
{
    if ! check_tools; then log "REFUSED: $ERR"; finish OEMU_INSTALL_REFUSED 1; fi
    if ! preflight; then log "REFUSED: $ERR"; finish OEMU_INSTALL_REFUSED 1; fi
    if ! mount_rw; then log "REFUSED: mount -uw /mnt/app failed"; finish OEMU_INSTALL_REFUSED 1; fi
    if [ -f "$JR" ]; then
        if ! undo_all; then
            log "undo of the interrupted run is incomplete"
            finish OEMU_INSTALL_FAILED 3
        fi
        log "interrupted run undone"
    fi
    if [ ! -d "$ST" ]; then
        if ! mkdir "$ST"; then ERR="cannot make $ST"; rollback; fi
    fi
    if [ ! -d "$BK" ]; then
        if ! mkdir "$BK"; then ERR="cannot make $BK"; rollback; fi
    fi
    if ! echo install > "$JR"; then ERR="cannot write journal"; rollback; fi
    if [ ! -f "$IDX" ]; then
        if ! true > "$IDX"; then ERR="cannot write backup.idx"; rollback; fi
    fi
    run_mig
    if ! reconcile; then rollback; fi
    if ! backup_targets; then rollback; fi
    if ! apply_ops; then rollback; fi
    if ! commit; then rollback; fi
    if [ "$MIG_INC" = 1 ]; then finish OEMU_INSTALL_OK_MIGRATE_INCOMPLETE 0; fi
    finish OEMU_INSTALL_OK 0
}

# The runtime's own state (DS1 prefs, presets): kept by install/reinstall/rollback, removed only by uninstall.
remove_runtime_state()
{
    if [ -d "$RT" ]; then
        rm -r "$RT"
        if [ -d "$RT" ]; then ERR="cannot remove /mnt/app/eso/oemunlocker/state"; return 1; fi
        log "removed runtime state /mnt/app/eso/oemunlocker/state"
    fi
    rmdir_rt_parent
    return 0
}

rmdir_rt_parent()
{
    if [ -d "$RT_PARENT" ]; then
        if rmdir "$RT_PARENT" 2>/dev/null; then log "removed folder /mnt/app/eso/oemunlocker"; fi
    fi
    return 0
}

do_uninstall()
{
    if [ ! -d "$ST" ]; then
        if [ ! -d "$RT" ]; then
            log "not installed"
            finish OEMU_UNINSTALL_OK 0
        fi
        if ! mount_rw; then log "mount -uw /mnt/app failed"; finish OEMU_UNINSTALL_FAILED 1; fi
        if remove_runtime_state; then finish OEMU_UNINSTALL_OK 0; fi
        log "UNDO ERROR: $ERR"
        finish OEMU_UNINSTALL_FAILED 3
    fi
    if ! mount_rw; then log "mount -uw /mnt/app failed"; finish OEMU_UNINSTALL_FAILED 1; fi
    if ! echo uninstall > "$JR"; then log "cannot write journal"; finish OEMU_UNINSTALL_FAILED 1; fi
    if ! remove_runtime_state; then
        log "UNDO ERROR: $ERR"
        log "UNDO INCOMPLETE: the journal stays, the next run tries again"
        finish OEMU_UNINSTALL_FAILED 3
    fi
    if undo_all; then
        rmdir_rt_parent
        finish OEMU_UNINSTALL_OK 0
    fi
    log "UNDO INCOMPLETE: the journal stays, the next run tries again"
    finish OEMU_UNINSTALL_FAILED 3
}

do_status()
{
    if [ ! -f "$INST" ]; then
        log "not installed"
    else
        log "installed.txt:"
        while read -r S_A S_B; do
            case "$S_A" in
                OEMU|MARK|TRAIN|PLAN|BUILD|SUM) log "  $S_A $S_B" ;;
            esac
        done < "$INST"
        if [ -f "$PLAN" ]; then
            S_C=`$AWK '$1 == "SUM" { print $2 }' "$PLAN"`
            S_I=`$AWK '$1 == "SUM" { print $2 }' "$INST"`
            if [ "$S_C" = "$S_I" ]; then log "card plan.txt = installed plan"; else log "card plan.txt differs from the installed plan"; fi
        fi
    fi
    if [ -f "$JR" ]; then log "journal present: a run was interrupted (the next install or uninstall undoes it)"; fi
    if [ -f "$IDX" ]; then
        log "backup.idx:"
        while read -r S_K S_P S_S; do log "  $S_K $S_P $S_S"; done < "$IDX"
    fi
    if [ -f "$INST" ]; then
        S_OPS=`$AWK 'BEGIN { FS = "\t" } NR > 5 { if ($1 != "SUM") { s = $1; for (i = 2; i <= NF; i++) s = s "|" $i; print s } }' "$INST"`
        for O_E in $S_OPS; do
            split_op "$O_E"
            if [ "$O_OP" = PUT ]; then
                fsize "$R$O_2"
                if [ "$SZ" = "$O_4" ]; then log "MATCH $O_2 ($SZ)"; else log "DIFF  $O_2 (is '$SZ', plan $O_4)"; fi
            fi
            if [ "$O_OP" = DEL ]; then
                if [ -f "$R$O_1" ]; then log "DIFF  $O_1 (should be gone)"; else log "MATCH $O_1 (gone)"; fi
            fi
            if [ "$O_OP" = LSDJAR ]; then
                S_L=`$AWK -v e="${O_1#/mnt/app}" 'BEGIN { l = "BOOTCLASSPATH=\"$BOOTCLASSPATH:" e "\"" } $0 == l { n++ } END { print n + 0 }' "$R$LSD" 2>/dev/null`
                if [ "$S_L" = 1 ]; then log "MATCH lsd.sh has ${O_1#/mnt/app}"; else log "DIFF  lsd.sh has ${O_1#/mnt/app} $S_L times"; fi
            fi
        done
    fi
    log OEMU_STATUS_OK
    exit 0
}

# ---------------------------------------------------------------- main

if [ -z "$CARD" ]; then
    echo "usage: sh install.sh <card root> [install|uninstall|status|auto]"
    exit 1
fi
case "$CARD$R" in
    *" "*) echo "card and root paths must not contain spaces"; exit 1 ;;
esac
AWK=awk
if command -v gawk >/dev/null 2>&1; then AWK=gawk; fi

AUTO=
if [ "$MODE" = auto ]; then
    AUTO=1
    if [ -f "$CARD/Swdlautorun.txt" ]; then
        rm -f "$CARD/_Swdlautorun.txt"
        if mv -f "$CARD/Swdlautorun.txt" "$CARD/_Swdlautorun.txt"; then AUTO="1 (auto-run switched off)"; fi
    fi
    MODE=install
    for M_F in "$OD"/*; do
        M_N=${M_F##*/}
        case "$M_N" in
            *.[sS][hH]) ;;
            [uU][nN][iI][nN][sS][tT][aA][lL][lL]*) MODE=uninstall ;;
        esac
    done
    if [ "$MODE" = install ]; then
        for M_F in "$OD"/*; do
            M_N=${M_F##*/}
            case "$M_N" in
                *.[sS][hH]) ;;
                [sS][tT][aA][tT][uU][sS]*) MODE=status ;;
            esac
        done
    fi
fi
case "$MODE" in
    install|uninstall|status) ;;
    *) echo "unknown mode $MODE"; exit 1 ;;
esac

if [ ! -d "$OD/logs" ]; then mkdir "$OD/logs" 2>/dev/null; fi
if [ -d "$OD/logs" ]; then
    LN=1
    while [ -f "$OD/logs/${MODE}_$LN.txt" ]; do LN=`expr $LN + 1`; done
    LOG=$OD/logs/${MODE}_$LN.txt
    if ! true > "$LOG"; then LOG=; fi
fi
if [ -f "$CARD/DEBUG_LOGS.txt" ]; then DBG=$R/tmp/oemunlocker_debug.txt; fi

log "OEMUnlocker installer card/1 - $MARK"
log "mode $MODE, card $CARD"
if [ -n "$AUTO" ]; then log "auto: $AUTO"; fi
D=`date 2>/dev/null`
if [ -n "$D" ]; then log "date $D"; fi

if [ "$MODE" = install ]; then do_install; fi
if [ "$MODE" = uninstall ]; then do_uninstall; fi
do_status
