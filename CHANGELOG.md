<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Changelog

Status words as in the README: **Verified** = seen working on at least one real car, everything else is not
confirmed on a car yet. Most of v1.5 is **built, not tested on a car**.

## v1.5 (2026-12-14)

### Car model: stock or RealSlow.7
- **Car models from your firmware** (fixes issue #1, "CAR preview failed"): the wizard lists the 12 C7/C7.5 models
  your firmware has (A6/S6 sedan, A6 hybrid, A6 L, A6 L e-tron, A6/S6/RS 6 Avant, A6 allroad, A7/S7/RS 7
  Sportback). The car panel and the CAR key / drive select show **your car's own stock 3D car**, exported from your
  own firmware (no old sandbox data any more).
- **Standard RS 7 for stock cars**: Setup MMI > Customize Car > Car model offers the stock **RS 7 Sportback** on
  every car. A stock RS 7 shows the A7 model from the factory, so its menu is built on that scene: **"A7 Sportback
  (Factory)"** first, **"RS 7 Sportback"** to show the RS 7 (same as the customer cards' fix of 2026-12-14).
- **RealSlow.7 options** (car panel, RS 7 only, **off unless you tick them**): the RealSlow.7 RS 7 body and the Stance
  SF10 wheels (+ "SF10 Grey" rim finish). With the body ticked, the RS 7 row in Car model reads "RealSlow.7 RS 7 body".
  The public recipes hold only the new bytes, no Audi bytes: the builder checks your whole stock `content.kzb` first.
  See "Stock car or the RealSlow.7 RS 7" in the README.

### Customize Car (Setup MMI)
- On by default for every MHI2 car: Car model, Paint, Rims, Rim finish, Brake calipers, Brake discs, Grille,
  Exterior trim (RS 7), Interior, Car angle (-8..+45 deg, turns whichever car is shown around its own wheels).

### Startup screen
- Startup animation editor (stock animations of your firmware + your own pictures/video frames).
- The card now also writes the boot copy the display manager really plays (`/mnt/persist/var/splash.canim`, new
  plan op `BOOTSPLASH`); before, only the splashscreen folder was changed and the stock animation kept playing.
- Display-manager limits are checked before a film is accepted (pixels < 16 MB, 64 sprites, program < 64 KB).
  Films are culled: each picture is only on screen while it is visible (the display manager draws every sprite of the
  scene every frame), so long films play at full speed instead of slowly and cut off.

### DS1 (Dyno Spectrum) app
- DS1 page v115: round dial buttons for Timers and Dyno, Settings as MMI setup lists (big rows, BACK key), Fault codes
  page, status-bar choices, map names that fit their circles, boot splash while the page loads.
- Timers and Dyno screens on the cockpit, units switch (metric / imperial), performance fixes.
- Cockpit tab: gauge / virtual-cockpit designer with a live preview; saved designs go onto the card.

### Other
- Emulator: US / ER install check, latest DS1 page, A6 allroad drive select modes.
- MMI 3G+ HN+ K0942 (B8.5 A4/S4/A5/S5/RS5, Q5/SQ5): green engineering menu + startup logo cards (first
  version, not tested on a car); the other mods are not ported to 3G+ yet. HN+R is not offered yet.
- Tests: new suites for Customize Car, RealSlow.7 options, startup screen and boot copy, add-on cards, one-pass
  install. Without your own firmware they skip (run `py -3 installer/tests/run_all.py`).

## v1.0 (2026-12-06)

First public release.
