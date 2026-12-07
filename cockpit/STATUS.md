# Cockpit team status

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

**Nothing in this area has been tested on a car.** Every "works" below means on the PC, or read from the firmware.

## Done
- **FINDINGS:**
  - The stream-player is upstream, not stock (proven: absent from all 3 trains' file lists).
  - The stock chain is displaymanager → display 4 → hardware H.264 → MOST (proven from strings and json).
  - The image-displayable DSI API exists in native code and Java on K3341, K3324 and K3663 (proven).
  - The resource is a plain path (proven).
  - Contexts 73/74/75 on display 4, session 9876; context 70 is free (proven).
- **Renderer ported** to `com.realslow7.oemunlocker.cockpit`. Pixels identical to the old Ds1CockpitArt on 320 pictures. H.264 bytes identical apart from the added SEI (it carries MARK).
- **Font:** `cockpit_font.bin` removed from the source tree. `tools/mkfont.py` builds it from the car's own firmware fonts (output byte-identical to the old file on K3341). The built-in `PlainFont` is the fallback.
- **Output code:** `CockpitOutput`, `DisplayableOutput` (options A/B), `BmpFrame` (round-trip max diff 0), `Dmdt`. All Java 1.2 class files.
- **PC tools:** `build.sh` (FONT_DIR / none), `Preview`, `check_stream.py`, `sb_patch.py`, `mkfont.py`. Decode check 11/11 PASS with each font, worst PSNR at least 38.7 dB, exact YUV parser 0 bytes different.

## Assumed (needs a car)
- A DT_BACKGROUND image displayable is drawn when it is in a display-4 context.
- Response arguments are (did, result) in some order, with 0 = ok. The code accepts either order.
- `activeContext` arguments are (context, display, session).
- The fps reachable with one 1.15 MB BMP per frame (target 5).
- The navigation's update rate stays above 0 while the NAV tab shows.
- `declareContexts` with one context adds or replaces only that context, not the whole table. If not, set `dmdtContexts = true`.
- Displayable id 99 is accepted.
- The window size: the layout is fitted to the RS7's 800x480 picture; the A7 C7.5 window 33 is 800x298 (*upstream doc*).

- **In the export (2026-12-06):** the app offers "Cockpit gauges" (with the DS1 app) as `BUILT_UNTESTED`
  (`mod.cockpit_own_path`); no READY file gate any more. A card with it carries `oemu_runtime.jar` (Ds1Cockpit +
  this package), `conf/features.conf` `DS1_COCKPIT=1`, `conf/cockpit.conf` (`COCKPIT_GAUGES=1`, `FPS=5`) and
  `cockpit_font.bin` made from the car's own firmware fonts (installer `font` kind). Checked: K3341 export, check_card OK,
  virtual install + uninstall back to stock; an export without it has none of these files.
- Old-system cards (third-party player, not ours): cockpit gauges work on the RS7, S6 and S7 (user 2026-12-06).

## In progress / next
- A car test of our own path (section 7 of DESIGN).

## Blocked
- A car test (section 7 of DESIGN).

## Contract questions
- **Resolved:** frame files in /tmp are allowed (at most 2, about 2.5 MB, deleted on stop).
- **Resolved:** `cockpit_font.bin` is never shipped; it is built per car.

## Needs approval
- Only if options A and B fail: use of the existing WSL Docker image `qnx65-armv7-toolchain:8.5` for a native option C. No download.
