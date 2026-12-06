#!/bin/sh
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
#
# Green menu entry "@LABEL@" of the installed OEMUnlocker screen. A green-menu script entry names a file only
# (no arguments), so each entry has this small file that calls the launcher with its mode.
exec /bin/sh /mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh @MODE@
