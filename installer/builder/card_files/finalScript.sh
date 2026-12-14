#!/bin/ksh
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
#
# SWDL final script of an OEMUnlocker card. The update master runs it on the RCC after it has copied the card's
# File entry. Only ksh builtins, `touch` and `on` exist here. $1 = hardware, $2 = update medium as the RCC sees it
# (e.g. /net/mmx.mibhigh.net/fs/sda0). It finds the card, makes it writable, runs oemunlocker/install.sh on the MMX,
# appends install.sh's exit code and result line to the card's trace and ALWAYS ends with
# /tmp/SWDLScript.Result (the update master waits for it).
# No `set -e`, no `[ x ] && cmd`: every branch is if/then/fi.

HW="$1"
MEDIUM="$2"
TRACE="final hw=$HW medium=$MEDIUM"
CARD=""
for C in "$MEDIUM" "/net/mmx$MEDIUM" /net/mmx/fs/sda0 /net/mmx/fs/sdb0 /net/mmx/fs/usb* /fs/sda0 /fs/sdb0 /fs/usb*; do
    if [ -z "$CARD" ] && [ -n "$C" ] && [ -f "$C/oemunlocker/install.sh" ]; then
        CARD="$C"
    fi
done

if [ -z "$CARD" ]; then
    TRACE="$TRACE card=none"
else
    # the MMX names the same card without the /net/<node> prefix
    case "$CARD" in
        /net/*/*)
            REST="${CARD#/net/}"
            MCARD="/${REST#*/}"
            ;;
        *)
            MCARD="$CARD"
            ;;
    esac
    TRACE="$TRACE card=$CARD mmx=$MCARD"
    if on -f mmx /bin/mount -uw "$MCARD"; then
        TRACE="$TRACE rw=yes"
    else
        TRACE="$TRACE rw=failed"
    fi
    if [ ! -d "$CARD/oemunlocker/logs" ]; then
        on -f mmx /bin/mkdir -p "$MCARD/oemunlocker/logs"
    fi
    # a start line first: a run the update master cuts off (FinalScriptMaxTime) shows as "start" with no end line
    echo "final start t=${SECONDS}s hw=$HW medium=$MEDIUM card=$CARD" >> "$CARD/oemunlocker/logs/final_trace.txt"
    # install.sh does the work (and switches auto-run off in auto mode); its last OEMU_* line is the result
    OUT="$CARD/oemunlocker/logs/final_last.txt"
    if echo "" > "$OUT"; then
        on -f mmx /bin/sh "$MCARD/oemunlocker/install.sh" "$MCARD" auto > "$OUT" 2>&1
        RC=$?
    else
        on -f mmx /bin/sh "$MCARD/oemunlocker/install.sh" "$MCARD" auto
        RC=$?
    fi
    RESULT=unknown
    if [ -f "$OUT" ]; then
        while read -r L; do
            case "$L" in
                OEMU_*) RESULT="$L" ;;
            esac
        done < "$OUT"
    fi
    TRACE="$TRACE rc=$RC result=$RESULT t=${SECONDS}s"
    echo "$TRACE" >> "$CARD/oemunlocker/logs/final_trace.txt"
    if [ -f "$CARD/DEBUG_LOGS.txt" ]; then
        echo "$TRACE" >> /tmp/oemunlocker_debug.txt
    fi
fi

touch /tmp/SWDLScript.Result
exit 0
