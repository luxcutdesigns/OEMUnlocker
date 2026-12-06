<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Security and privacy

## Never post these (issues, pull requests, photos, logs)

- **Your VIN**, or anything that shows it: windscreen or door sticker photos, the MMI version screen when it shows
  the VIN, VCDS/OBDeleven scans, M.I.B. backup folders.
- **Your DS1 Wi-Fi password.** If you entered it in the DS1 app settings, the exported card holds it (the
  `ds1.conf` payload). Never attach the whole card, a zip of it, or `ds1.conf`. `plan.json`, `plan.txt` and the
  install logs never contain it.
- **Unit backups**: `oemunlocker/backup/` on the card and M.I.B. `backup/` folders hold data of your unit
  (FAZIT, EEPROM, FEC container, passwords).
- Your number plate, faces, home address or GPS positions in photos or DS1 logs.

If you posted one of these by mistake, edit or delete the post (GitHub keeps edit history: ask the maintainer to
delete the comment/issue for you).

## What OEMUnlocker does with your data

- Everything stays on your PC. The app is a local page (`http://localhost:8777/`, bound to 127.0.0.1 only); it does
  not upload anything.
- The VIN (optional) only fills in the emulator profile in `app/profiles/` on your PC. It is never put on a card;
  the card builder and `check_card.py` refuse cards that contain a VIN.
- The DS1 Wi-Fi name and password are stored in your car's change list in `app/profiles/` (PC only) and written only
  to the card you export.
- `app/profiles/`, `app/exports/`, `app/cache/` and `firmware/<TRAIN>/` are in `.gitignore`. Do not force-add them.

## Reporting a security problem

If you find a problem that could harm users (for example a card that could damage a unit, or data that leaks),
do not open a public issue. Contact Realslow.7 privately (Instagram @realslow.7, or GitHub's private vulnerability
reporting on this repository if it is enabled) with the details.
