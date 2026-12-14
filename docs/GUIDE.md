<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker guide

OEMUnlocker by Realslow.7 (Instagram @realslow.7). For the Audi C7 / C7.5 A6, S6, RS6, A7, S7, RS7 with MMI
MIB2 High (MHI2).

> **At your own risk.** OEMUnlocker changes the software of your MMI. Most mods are not verified on a car yet
> (see the status table in the [README](../README.md)). Read [TESTING.md](TESTING.md) before your first install.

Contents: [1 Install on Windows](#1-install-on-windows) · [2 Add your firmware](#2-add-your-firmware) ·
[3 Setup wizard](#3-setup-wizard) · [4 Picking mods](#4-picking-mods-and-editing) · [5 Preview](#5-preview) ·
[6 Export](#6-export) · [7 SD card](#7-copy-to-an-sd-card-fat32) · [8 Install in the car](#8-install-in-the-car) ·
[9 Green menu](#9-green-menu) · [10 Uninstall](#10-uninstall--back-to-stock) · [11 Logs](#11-logs-and-debug_logstxt) ·
[12 Troubleshooting](#12-troubleshooting) · [13 FAQ](#13-faq)

---

## 1. Install on Windows

1. Install **Python 3.10 or newer, 64-bit** from <https://www.python.org/downloads/windows/>.
   In the installer tick **Add python.exe to PATH** and keep **py launcher** ticked. (3.11 is the most tested.
   On 3.12+ everything works too; reading your firmware then takes about 2 minutes longer.)
2. Download OEMUnlocker: on GitHub, green **Code** button > **Download ZIP**, and unzip it to a folder you can
   write to, e.g. `C:\OEMUnlocker` or `Documents\OEMUnlocker`. (Or `git clone` it.)
3. Double-click **`Start OEMUnlocker.bat`**.
   - First start: it finds Python, makes a `.venv` folder next to it and installs the packages from
     `requirements.txt` (needs internet once, takes a minute or two).
   - Then the app opens in its own Edge/Chrome window. It is a local page at `http://localhost:8777/`; nothing is
     sent to the internet.
   - To see messages, start it from a command prompt: `"Start OEMUnlocker.bat" --console`.
4. Closing the app window stops OEMUnlocker.

What you need installed, in short: Windows 10/11 64-bit, Python 3.10+ 64-bit, Edge or Chrome (Edge is part of
Windows). Nothing else is needed to use OEMUnlocker. Developers only: JDK 11+ to rebuild the jar, Git for Windows
and Node.js for the full test suite.

## 2. Add your firmware

OEMUnlocker does not include any Audi files. The emulator and the card builder read the stock files of **your**
MMI version from **your own** MMI firmware update.

1. Find your MMI version: in the car, **MENU > Setup MMI > Version information**. It looks like
   `MHI2_US_AU57x_K3341_MU1426` (train `MHI2_US_AU57x_K3341`, MU version `MU1426`).
2. Get the MMI firmware update (Audi SWDL update) for that train and unpack it. You need the folder that contains
   `metainfo2.txt` and an `MMX2` folder. An all-in-one (AIO) layout with `MMX2` one level down works too.
3. In the app: **Setup** tab > **Add my firmware** > paste the full folder path > **Add**. The log shows the
   progress. When it says `OK: firmware/<train> is ready`, it is done.
   Command line alternative: `.venv\Scripts\python firmware\tools\add_firmware.py "D:\MMI\MHI2_US_AU57x_K3341_MU1426"`.
4. This writes `firmware/<TRAIN>/` (unit files, inventory, `profile.json`) on your PC. It is never uploaded and
   it is in `.gitignore`.

Supported trains: `MHI2_US_AU57x_K3341` (reference), `MHI2_US_AU57x_K3324`, `MHI2_ER_AU57x_K3663`. Another MHI2
train can be added; the wizard then lists it as "not tested by OEMUnlocker yet". MMI 3G+ (HN+R) is not supported
yet.

## 3. Setup wizard

Click the car button at the top left (it opens by itself on the first start once a firmware is added).

- **MMI version**: the train you added. Trains whose firmware is missing are marked.
- **MMI language**: the language your MMI shows (texts you edit are written for it).
- **VIN** (optional): only used to fill in model and year for the emulator. It is never locked to, never put on a
  card, and stays on your PC (`app/profiles/`).
- **Model, model year, body**: C7 up to model year 2015, C7.5 from 2016.
- **Audi connect**, **smartphone interface**, **head-up display**, **heated steering wheel**, **air suspension**:
  set them as your car has them. They change what the emulator shows and which mods work (for example: with a
  heated steering wheel the star key works as HOLD only; without Audi connect the DS1 MENU tile needs the
  label-position fix).

You can keep several cars; the wizard lists them.

## 4. Picking mods and editing

- **Emulator** tab: the MMI of your car. Arrow keys = turn the knob, Enter = press, Backspace = back, M = MENU,
  C = CAR.
- **Edit** tab / **Edit this page**: click a text or picture on the emulated screen to change it, add your own
  page or buttons, or edit the car (paint, wheels, trims). Things the real unit cannot do are shown as not
  editable, with the reason.
- **Available mods**: ready-made mods for your car (touch pad 1-6, steering wheel star key, DS1 app, RS Mode name,
  cockpit gauges, FEC codes...). Each shows its status: **Verified**, **Untested**, **Broken**, **Not possible**,
  **Preview only**.
- **Customize Car** (Available mods, on by default): adds Setup MMI > Customize Car on the car: Car model, paint,
  rims, rim finish, calipers, brake discs, grille, trim, interior, car angle. In **Car model** the first row is the
  model your car shows from the factory. A stock RS 7 shows the A7 model, so it reads "A7 Sportback (Factory)" and
  "RS 7 Sportback" puts the standard RS 7 on screen; every other C7 car is offered too.
- **RealSlow.7 options** (car panel, RS 7 only, off unless ticked): the RealSlow.7 RS 7 body and Stance SF10
  wheels. Leave them off for the standard RS 7. See "Stock car or the RealSlow.7 RS 7" in the README.
- **DS1 app**: enter the DS1's own Wi-Fi name and password if you want the card to join it (joining from the MMI
  makes the DS1 restart). They go only onto your exported card.
- **FEC / SWaP codes** need a patched unit. OEMUnlocker does not include M.I.B.; the Patchers tab links to it and
  checks your download.

## 5. Preview

Every change you check is built into a card plan, installed on a **virtual unit** (your stock files + the plan)
and the emulator reads that unit. So the preview is what the card installs. The bar at the top shows the preview
build (step n of 5). The first preview for a new MMI version reads all screens once (about 7 minutes).
Until a preview is ready, the emulator shows the stock unit and says so.

## 6. Export

**Export** tab: every change with a checkbox and its status. Unchecked = not on the card and not in the preview.
Press **Export**. The app builds the card with `installer/builder/build_card.py`, checks it with `check_card.py` and
shows both logs. The card is in `app/exports/OEMUnlocker_<model>_<year>_<date>/card/` (**Open folder** button).
`export_log.txt` next to it is for you (and for a report), it is not on the card.

If you entered a DS1 Wi-Fi password, the export says so: that card holds it. Do not share that card or its files.

## 7. Copy to an SD card (FAT32)

1. Use an SD card of 32 GB or less, or format a bigger one as **FAT32** (Windows' own format tool offers FAT32 only
   up to 32 GB; use a FAT32 formatter for bigger cards).
2. Copy **everything inside** the `card` folder to the **root** of the empty card: `metainfo2.txt`, `oemunlocker\`,
   `Custom\`, `DS1_logs\`, `README_OEMUnlocker.txt` (and `Swdlautorun.txt` when auto-run is on).
3. Do not rename or edit files on the card. Eject the card safely.

## 8. Install in the car

Engine running, or a battery charger connected. Do not turn the car off during the install.

1. **Auto-run** (when the card has `Swdlautorun.txt`): put the card in the MMI SD slot. The unit restarts into the
   software update and installs by itself. After one run the card renames the file to `_Swdlautorun.txt`.
2. **Software update**: MENU > Setup MMI > (Version information / Software update) > Update > SD card > OEMUnlocker.
3. **Green menu**: OEMUnlocker > Install (see 9).

Wait for the MMI to restart. The result is on the card in `oemunlocker/logs/install_<n>.txt`: the last line says
`OEMU_INSTALL_OK`, `OEMU_INSTALL_FAILED` or `OEMU_INSTALL_REFUSED` (nothing was changed). **Keep this card**: it holds
a second copy of every original file in `oemunlocker/backup/`.

If the unit still has parts of an older cluster-map based mod, the card puts those files back to stock first (they
are kept on the card in `oemunlocker/migrated/`).

## 9. Green menu

The green engineering menu must be enabled on the MMI (adaptation "developer mode" in the MMI control unit, address
5F, with VCDS, OBDeleven or similar). Then open it with the hard keys (on most MIB2 High units: hold **CAR + MENU**
for a few seconds). After a first install, or with a toolbox that shows `Custom/GreenMenu/oemunlocker.esd`, there
is an **OEMUnlocker** entry: **Status**, **Install**, **Save logs**, **Uninstall**.

## 10. Uninstall / back to stock

- Green menu: **OEMUnlocker > Uninstall**, or
- put an empty file named `UNINSTALL.txt` in the `oemunlocker/` folder of the card that installed it and run the
  card like an install.

Every file OEMUnlocker replaced goes back from the backups on the unit; files it added are removed, and its state
folder is deleted. Status only (changes nothing): a file named `STATUS.txt` in `oemunlocker/`.
The uninstall is built and tested on the PC but **not yet confirmed on a car**: please report how it went.

## 11. Logs and DEBUG_LOGS.txt

- Every install / uninstall / status run writes `oemunlocker/logs/<mode>_<n>.txt` on the card (never overwritten).
  The final step appends to `oemunlocker/logs/final_trace.txt`.
- The runtime writes **no** trace logs on the unit by default. To turn them on for a test, put an empty file named
  `DEBUG_LOGS.txt` at the **root** of the card. Then the same text also goes to `/tmp/oemunlocker_debug.txt` on the
  unit, and green menu > OEMUnlocker > **Save logs** copies them to the card. Remove the file again afterwards.
- DS1 logging writes CSV files to `DS1_logs/` on the card.

Before you post a log: open it and check it has no VIN or Wi-Fi password in it ([SECURITY.md](../SECURITY.md)).

## 12. Troubleshooting

| Problem | What to do |
|---|---|
| `Start OEMUnlocker.bat` says Python was not found | Install Python 3.10+ 64-bit from python.org with "Add python.exe to PATH" and the py launcher, then start it again. |
| Package install fails | Check the internet connection. Delete the `.venv` folder and start again. Behind a proxy, set `HTTPS_PROXY` first. |
| The window does not open | Open `http://localhost:8777/` in a browser. Start with `--console` to see errors; `app/oemunlocker_app.log` has the launcher's log. |
| "port in use" / old window | OEMUnlocker is already running; the starter then only opens another window. Close the old window or end `pythonw.exe` in Task Manager. |
| Setup says a package is MISSING | Delete `.venv` and start again. |
| Add my firmware: "no metainfo2.txt" | You picked the wrong folder. Pick the folder that has `metainfo2.txt` and `MMX2`. If the update is a .zip/.7z, unpack it first. |
| Add my firmware: "not a known MMI train name" | Give the train with the **train** field (e.g. `MHI2_US_AU57x_K3341`). |
| Emulator says "stock unit" for a long time | The first preview of a train reads every screen (about 7 min). The footer shows progress. |
| Preview build failed | Hover the red bar for the error. Uncheck the last change and try again; report the error (bug report form). |
| Export: change "left out" | The export log says why (e.g. a picture of the wrong size, or a change that is not possible on this train). |
| The car does not install / "update not found" | Card must be FAT32, files at the root, `metainfo2.txt` unchanged. Try the Software update route instead of auto-run. |
| `OEMU_INSTALL_REFUSED` in the log | The preflight stopped before changing anything (wrong train, not enough space, files differ from the plan). The log line says why. |
| MMI behaves oddly after install | Uninstall (section 10). Then report with the logs. |

## 13. FAQ

**Is it free?** Yes, for non-commercial use (PolyForm Noncommercial 1.0.0). Commercial use needs written permission
from Realslow.7.

**Is my VIN sent anywhere or put on the card?** No. The VIN only fills in the emulator profile on your PC. The card
builder refuses to write anything that looks like a VIN to a card.

**Why do I need my own firmware?** The Audi files (screens, pictures, texts, fonts) are copyrighted. OEMUnlocker
reads them from your own update on your PC and only puts on your card what your card changes.

**Does it work on A8 / Q7 / MMI 3G+?** Not yet. A8/S8 and MMI 3G+ (HN+R) are planned.

**Can I go back to stock?** Yes: Uninstall (section 10) restores every replaced file from the unit's backups. Keep
the card that installed it.

**Does it need M.I.B. or a patched unit?** Not for OEMUnlocker's own mods. Only FEC / SWaP codes need a patched unit;
the Patchers tab links to M.I.B. on GitHub.

**My car is not in the status table / a mod is "Untested".** Please test it (carefully) and report:
[CONTRIBUTING.md](../CONTRIBUTING.md).
