#!/bin/sh
# OEMUnlocker - (c) Realslow.7 - 7.wolslaeR
# Green-menu launcher, PUT to /mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh by the builder.
#   oemunlocker.sh <status|install|uninstall|savelogs>
# Finds the first card with oemunlocker/install.sh and runs it. savelogs = a status run, whose log lands in
# <card>/oemunlocker/logs/status_<n>.txt (paths and sizes only, never file contents).
# Tests: OEMU_CARDS = card folders to try instead of /fs/...; OEMU_ROOT is passed on to install.sh.

UNIT_PATH=/proc/boot:/bin:/usr/bin:/sbin:/usr/sbin:/mnt/app/armle/bin:/mnt/app/armle/sbin:/mnt/app/armle/usr/bin
if [ -n "$OEMU_ROOT" ]; then
    PATH=$PATH:$UNIT_PATH
else
    PATH=$UNIT_PATH:$PATH
fi
export PATH

MODE=$1
case "$MODE" in
    status|install|uninstall) ;;
    savelogs) MODE=status ;;
    *) echo "usage: oemunlocker.sh status|install|uninstall|savelogs"; exit 1 ;;
esac

CARDS=$OEMU_CARDS
if [ -z "$CARDS" ]; then
    CARDS="/fs/sda0 /fs/sdb0"
    for C in /fs/sd*0 /fs/usb*; do CARDS="$CARDS $C"; done
fi
FOUND=
for C in $CARDS; do
    if [ -z "$FOUND" ]; then
        if [ -f "$C/oemunlocker/install.sh" ]; then FOUND=$C; fi
    fi
done
if [ -z "$FOUND" ]; then
    echo "OEMUnlocker: no card with oemunlocker/install.sh in an SD slot or USB"
    exit 1
fi
echo "OEMUnlocker by Realslow.7: $MODE from $FOUND"
sh "$FOUND/oemunlocker/install.sh" "$FOUND" "$MODE"
RC=$?
echo "OEMUnlocker: finished, code $RC"
exit $RC
