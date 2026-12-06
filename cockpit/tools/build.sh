#!/bin/sh
# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
# Copyright (c) Realslow.7. PolyForm Noncommercial 1.0.0, see LICENSE.
#
# README: cockpit gauge renderer, PC build + preview (Git Bash on Windows, or any POSIX sh with a JDK).
#
#   sh build.sh [out dir] [frames per run]
#
#   1. compiles cockpit/src (package com.realslow7.oemunlocker.cockpit: CockpitArt, CockpitFont, H264Writer,
#      CockpitStream, CockpitData, MapData) with javac --release 8, the oldest level a current JDK still makes;
#   2. if unit/tools/downgrade_class.py is there, turns the classes into Java 1.2 class files (version 46, no
#      StackMapTable) and refuses anything the unit's J9 cannot run (StringBuilder, invokedynamic, class literals, ...);
#      the unit jar takes those classes ONLY (cockpit_font.bin is never in the jar or the release);
#   2b. makes cockpit_font.bin with tools/mkfont.py from FONT_DIR (the car's own firmware fonts, unit path
#      /mnt/app/eso/hmi/fonts); without it the preview uses the renderer's built-in PlainFont;
#   3. compiles tools/src (Preview: PC only, javax.imageio) against them and renders every built-in style, every
#      cockpit/styles/*.txt and a test layout: PNGs + stream.h264 + frames.txt per run, summary.txt;
#   4. runs check_stream.py: ffmpeg (OpenCV) decode vs the PNGs (PSNR), and an exact parse of the stream vs the PNGs'
#      Y/U/V (must match byte for byte).
#
#   JAVA_BIN   folder with javac / java (default: $JAVA_HOME/bin, else javac on PATH)
#   PYTHON     python with numpy + opencv-python + Pillow (default: python)
#   FONT_DIR   folder with the stock fonts (default: oemunlocker/firmware/MHI2_US_AU57x_K3341/unit/mnt/app/eso/hmi/fonts;
#              FONT_DIR=none = preview with the built-in plain font)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
COCKPIT=$(cd "$HERE/.." && pwd)
OUT=${1:-${TMP:-/tmp}/oemunlocker_cockpit_build}
FRAMES=${2:-5}
if [ -z "$JAVA_BIN" ]; then
  if [ -n "$JAVA_HOME" ]; then JAVA_BIN="$JAVA_HOME/bin"; else JAVA_BIN=$(dirname "$(command -v javac)"); fi
fi
PYTHON=${PYTHON:-python}
DOWNGRADE="$COCKPIT/../unit/tools/downgrade_class.py"
PKG=com/realslow7/oemunlocker/cockpit
FONT_DIR=${FONT_DIR:-"$COCKPIT/../firmware/MHI2_US_AU57x_K3341/unit/mnt/app/eso/hmi/fonts"}

# Windows tools want Windows paths
w() { if command -v cygpath >/dev/null 2>&1; then cygpath -w "$1"; else printf '%s' "$1"; fi; }
SEP=':'; command -v cygpath >/dev/null 2>&1 && SEP=';'

rm -rf "$OUT/classes8" "$OUT/classes" "$OUT/tools" "$OUT/preview" "$OUT/fontres"
mkdir -p "$OUT/classes8" "$OUT/tools" "$OUT/preview"

echo "== javac: $("$JAVA_BIN/javac" -version 2>&1)"
: > "$OUT/sources.txt"                     # an argfile: the paths have spaces
for f in "$COCKPIT/src/$PKG"/*.java; do printf '"%s"\n' "$(w "$f" | sed 's#\\#/#g')" >> "$OUT/sources.txt"; done
"$JAVA_BIN/javac" -encoding UTF-8 -nowarn -Xlint:-options --release 8 -d "$(w "$OUT/classes8")" "@$(w "$OUT/sources.txt")"

if [ -f "$DOWNGRADE" ]; then
    echo "== Java 1.2 class files (downgrade_class.py)"
    "$PYTHON" -I "$(w "$DOWNGRADE")" "$(w "$OUT/classes8")" "$(w "$OUT/classes")" | grep '^ok'
else
    echo "== downgrade_class.py not found: the preview runs on the --release 8 classes"
    cp -r "$OUT/classes8" "$OUT/classes"
fi
mkdir -p "$OUT/fontres/$PKG"
if [ "$FONT_DIR" != none ] && "$PYTHON" -I "$(w "$HERE/mkfont.py")" "$(w "$FONT_DIR")" "$(w "$OUT/fontres/$PKG/cockpit_font.bin")"; then
    echo "== font: cockpit_font.bin from $FONT_DIR (preview only)"
else
    echo "== font: built-in plain font"; rm -f "$OUT/fontres/$PKG/cockpit_font.bin"
fi

echo "== preview"
"$JAVA_BIN/javac" -encoding UTF-8 -nowarn -Xlint:-options --release 8 -cp "$(w "$OUT/classes")" -d "$(w "$OUT/tools")" \
    "$(w "$HERE/src/$PKG/Preview.java")"
"$JAVA_BIN/java" -cp "$(w "$OUT/classes")$SEP$(w "$OUT/fontres")$SEP$(w "$OUT/tools")" com.realslow7.oemunlocker.cockpit.Preview \
    "$(w "$OUT/preview")" "$FRAMES" "$(w "$COCKPIT/styles")"

echo "== check"
"$PYTHON" -I "$(w "$HERE/check_stream.py")" "$(w "$OUT/preview")" 2>/dev/null
