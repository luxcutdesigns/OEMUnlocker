<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Testing OEMUnlocker on your car safely

Every card made by this public release is still a test, even for mods marked **Verified** (they were verified with
an earlier private package; the runtime and installer were rebuilt for this release). Your reports decide what
becomes Verified. Thank you for helping.

## Before you start

- Only your own car. Engine running or a battery charger on (an install can take several minutes).
- Know how to get back: read [GUIDE.md section 10](GUIDE.md#10-uninstall--back-to-stock). Keep the card that
  installed the mod: it holds a second copy of every original file (`oemunlocker/backup/`).
- It helps to have the green menu enabled (5F developer mode) before testing, so Status / Uninstall / Save logs are
  reachable even if the normal MMI menus misbehave.
- Write down your MMI version (MENU > Setup MMI > Version information), e.g. `MHI2_US_AU57x_K3341_MU1426`.
- Take a photo of the screens you are going to change **before** the install, so you can compare.

## Test plan (one step at a time)

1. **Status card first.** Export a card with one harmless change (e.g. one text), put an empty `STATUS.txt` in its
   `oemunlocker/` folder and run it. It changes nothing and writes `oemunlocker/logs/status_<n>.txt`. This proves
   the card is accepted by your unit.
2. **One small change.** Remove `STATUS.txt`, install the same card. Check the result line in
   `oemunlocker/logs/install_<n>.txt` (`OEMU_INSTALL_OK`) and check the change on the MMI.
3. **Uninstall once.** Run the same card with `UNINSTALL.txt` in `oemunlocker/` (or green menu > Uninstall). Check
   the MMI is stock again and the log ends with `OEMU_UNINSTALL_OK`. This is the most valuable test right now:
   the uninstall is not yet confirmed on a car.
4. **Then the mod you want**, one mod per card if you can. Untested and Broken mods: only if you are comfortable
   with the uninstall.
5. For runtime problems (DS1 app, touch pad, star key, own pages), repeat with `DEBUG_LOGS.txt` at the card root and
   use green menu > OEMUnlocker > Save logs.

Stop and uninstall if the MMI restarts in a loop, stays black, or a stock function (phone, navigation, radio,
camera, drive select) stops working. Report it as a car test report with the logs.

## What to check for each mod

- Does it show where the emulator showed it? (photo of the car screen next to the emulator)
- Does it survive an MMI restart (hold the MMI power knob ~10 s) and a drive cycle (car off, locked, back on)?
- Do the stock screens around it still work (MENU, Setup MMI, Vehicle settings, drive select, phone, media)?
- With no SD card in the slot: does the MMI behave normally?

## What to report

Use the **Car test report** issue form (see [CONTRIBUTING.md](../CONTRIBUTING.md)). Please give:

| Field | Example |
|---|---|
| Car model | RS7 Sportback |
| Model year | 2016 |
| Body | C7 or C7.5 (C7.5 = facelift, model year 2016+) |
| MMI version / train | `MHI2_US_AU57x_K3341_MU1426` |
| Audi connect | yes / no |
| Options that matter | heated steering wheel, HUD, air suspension, smartphone interface, virtual cockpit |
| OEMUnlocker version | the version on the About tab + the git commit if you know it |
| Which changes were on the card | the Export list, or the card's `oemunlocker/plan.txt` |
| What worked, what did not | per change: worked / did not / partly + what you saw |
| Install route | auto-run / software update / green menu |
| Logs | `oemunlocker/logs/*.txt` from the card, `export_log.txt` |
| Photos | the car screen (no VIN, no plate, no faces) |

## Never post

- your **VIN** (or a photo showing it: windscreen, door sticker, MMI version screen with the VIN line),
- your **DS1 Wi-Fi password** (it is in the card's `oemunlocker/payload/.../ds1.conf` when you entered one: never
  attach that file or a zip of the whole card),
- unit backups (`oemunlocker/backup/`, M.I.B. `backup/` folders: they contain unit-specific data),
- Audi firmware files.

See [SECURITY.md](../SECURITY.md).
