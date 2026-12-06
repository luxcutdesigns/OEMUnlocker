#!/bin/sh
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
#
# Green menu, toolbox route (Custom/GreenMenu/oemunlocker.esd, before anything is installed): @LABEL@.
# Runs the card's installer from the card this script is on. One file per menu entry because a green-menu
# script entry names a file only (no arguments).
MODE=@MODE@
C="${0%/oemunlocker/menu/*}"
if [ "$C" = "$0" ] || [ ! -f "$C/oemunlocker/install.sh" ]; then
    C=""
    for D in /fs/sda0 /fs/sdb0 /fs/usb0 /fs/usb1; do
        if [ -z "$C" ] && [ -f "$D/oemunlocker/install.sh" ]; then
            C="$D"
        fi
    done
fi
if [ -z "$C" ]; then
    echo "OEMUnlocker: no card with oemunlocker/install.sh found"
    exit 1
fi
if ! mount -uw "$C"; then
    echo "OEMUnlocker: card stays read-only, logs may be missing"
fi
exec /bin/sh "$C/oemunlocker/install.sh" "$C" "$MODE"
