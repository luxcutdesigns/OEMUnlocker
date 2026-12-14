<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# OEMUnlocker unit runtime — config formats (v1, 2026-12-05)

This file is the contract between the unit runtime (`unit/`, Java on the car), the builder/installer
(`installer/`, writes these files and puts them on the unit with `PUT`) and the emulator (`app/`, renders the same files
with the same meaning). If the Java and the emulator disagree, this file decides. Changes are versioned here.

## 1. Common rules (every file)

| Rule | Value |
|---|---|
| Encoding | UTF-8, no BOM preferred (a BOM before the magic line is tolerated) |
| Line ends | LF (a trailing CR on a line is stripped) |
| **Magic first line** | exactly `7.wolslaeR` (leading/trailing blanks ignored). A file whose first line is anything else is **ignored entirely**: the runtime behaves as if the file were missing (and logs it when trace logs are on). The emulator must do the same and show "file ignored: no magic line". |
| Max size | 256 KiB per file (bigger = ignored) |
| Installed location (unit) | `/mnt/app/eso/oemunlocker/conf/<name>` — written ONLY by the installer (`PUT`); read only at run time |
| Card source | decided by the installer (PLAN_OPS.md); the DS1 Wi-Fi is in the card's `ds1.conf`. The unit never reads config from a card |
| User choices made on the car | `/mnt/app/eso/oemunlocker/state/<name>` — written by the runtime, same format, overrides the installed file key by key; removed by uninstall (the whole `/mnt/app/eso/oemunlocker` folder is ours) |
| When read | once when the HMI starts (after an install the MMI restarts). State files are re-read after every write by the runtime itself. |

### 1.1 KV format (`*.conf`)
```
7.wolslaeR
# comment
KEY=value
```
- after line 1: blank lines and lines whose first non-blank char is `#` are ignored;
- `KEY` = text before the first `=`, trimmed; keys are case-sensitive `[A-Z0-9_]+`; a line without `=` or with an empty key is ignored;
- value = everything after the first `=`, trimmed (may contain `=`; no quoting, no escapes, no inline comments);
- a later line with the same key wins;
- **flag** values: `1`, `on`, `yes`, `true` (case-insensitive) = on; anything else = off; missing = the documented default;
- **number** values: decimal int; not a number = the documented default;
- **list** values: items separated by blanks and/or commas.
- unknown keys are ignored (forward compatible).

### 1.2 JSON format (`*.json`)
Line 1 is the magic line, the rest of the file is ONE JSON value (RFC 8259) — so the file as a whole is not valid JSON;
strip line 1 before parsing. The runtime's parser supports objects, arrays, strings (with `\" \\ \/ \b \f \n \r \t \uXXXX`),
numbers (int only are meaningful; fractions are truncated), `true`, `false`, `null`. Parse error = file ignored.
Unknown members are ignored. Member order is irrelevant.

## 2. `features.conf` — which features this package has (installed by the plan; never changed on the car)

| Key | Type | Default | Meaning |
|---|---|---|---|
| `DS1_APP` | flag | off | Dyno Spectrum app (MENU entry, page, Wi-Fi, logging, fault codes) |
| `DS1_COCKPIT` | flag | off | DS1 gauges on the virtual cockpit (needs `DS1_APP`; our own output, cockpit/ `DisplayableOutput`) |
| `TOUCHPAD` | flag | off | touch pad fields 1-6 remapping + swipes |
| `BUTTONS` | flag | off | customizable star (★, joker) key |
| `CUSTOMIZE_CAR` | flag | off | Customize Car pages |
| `CARLOOK_IN_SETUP` | flag | off | Customize Car opens from Setup MMI > Car look (drive-select key stays stock) |
| `RS_MODE` | flag | off | drive-select profile 7 is shown as "RS Mode" instead of "Individual" |
| `PAGES` | flag | off | the custom pages engine (`pages.json`) |
| `AIR_RIDE` | flag (car trait) | off | the car has air suspension lift (drive-select key stays stock) |
| `HEATED_WHEEL` | flag (car trait) | off | the car has a heated wheel: the star key short press is the heating; only star **hold** is customizable |

**No file (or no magic line) = every feature off**: the runtime then does nothing at all (it still loads, it only logs).
This is a change from the old jar, where a missing file meant "everything on".

## 3. `touchpad.conf` — touch pad fields and the star key

Installed: `conf/touchpad.conf` (the plan's choices). On the car: Setup MMI > "Touch pad & buttons" writes
`state/touchpad.conf` with keys `FIELD1..6`, `BTN_STAR_PRESS`, `BTN_STAR_HOLD`, `BTN_STAR_CODES` (state wins key by key).

| Key | Type | Default | Meaning |
|---|---|---|---|
| `ENABLED` | flag | on | master switch of the touch pad filter (only used when `TOUCHPAD` or `BUTTONS` is on) |
| `FIELD1` … `FIELD6` | action | `stock` | what touch pad field n does (key codes 43..48) |
| `SWIPES` | flag | on | swipe left/right = knob turn; up/down = knob turn on list screens |
| `STEP` | number | 16 | finger travel (touch pad units) per knob step |
| `POPUP` | flag | on | a field press shows the small popup "`<n>. <what it did>`" in the borrowed Car popup 60087, shaped by the Car Activator (Ds1Popup.shape, v77 box). Verified on the car (user 2026-12-06 "the pop up is all good") |
| `NO_PRESET_POPUP` | flag | on | while any field is remapped, the radio preset popup (pad "approached", radio pad mode) is not opened |
| `HIDE_POPUPS` | list of int | `230000` | stock popup ids not shown (230000 = Audi connect "no data connection") |
| `BACK_KEY` | number | 15 | key code treated as BACK on the DS1 page (0 = BACK as stock) |
| `BTN_STAR_PRESS` | action | `stock` | star key short press (ignored when `HEATED_WHEEL`) |
| `BTN_STAR_HOLD` | action | `rsfocus` | star key held for `STAR_HOLD_MS` |
| `STAR_HOLD_MS` | number | 1000 (min 300) | hold time |
| `BTN_STAR_CODES` | list of int | `50 51` | key codes that act as the star key (50 = KEY_JOKER1, 51 = KEY_JOKER2); set by "Teach the steering wheel button" |
| `RS_FOCUS_PROFILE` | number | 7 | drive-select profile used by `rsfocus` |

### 3.1 Action vocabulary (shared by touch pad, star key and custom pages)

| Action | Does | Available when |
|---|---|---|
| `stock` | nothing of ours: the key/field does its stock thing | always |
| `none` | the key/field does nothing | always |
| `efficiency` `comfort` `auto` `dynamic` `individual` | drive select profile 5 / 1 / 2 / 3 / 7 | always |
| `nextmode` | next drive-select profile in the order Efficiency, Comfort, Auto, Dynamic, Individual (unknown current = Comfort) | always |
| `rsfocus` | profile `RS_FOCUS_PROFILE` + opens the DS1 page if `DS1_APP` (ESC is NOT_POSSIBLE on these cars, audit; no ESC request) | always |
| `ds1page` | open the Dyno Spectrum page | `DS1_APP` |
| `cockpit` | DS1 gauges on the cockpit on/off | `DS1_COCKPIT` |
| `logging` | DS1 logging on/off | `DS1_APP` |
| `btmedia` / `usbmedia` | switch audio source to Bluetooth / USB media | always |
| `cockpitscreen` | (v109) next DS1 cockpit screen: gauges, timers, dyno (popup says which) | `DS1_COCKPIT` |
| `page:<id>` | open custom page `<id>` from `pages.json` | `PAGES` and the page exists |

Unknown action names, and actions not available on this car, behave as `stock` (and the emulator shows them as
"stock (not in this package)"). Action names are lower case; the runtime lower-cases what it reads.
The on-screen name of each action (popup, option lists): Efficiency, Comfort, Auto, Dynamic, Individual (or "RS Mode"
with `RS_MODE`), Next drive mode, RS Focus, Dyno Spectrum, Cockpit gauges, DS1 logging, Bluetooth media, USB media,
Cockpit screen, Nothing, Stock; `page:<id>` shows the page title.

## 4. `ds1.conf` — Dyno Spectrum (DS1) link

Owner data rule (contract 0.4): the package never carries the owner's Wi-Fi password. `SSID`/`PASSWORD` here are the
**DS1 device's own** hotspot credentials (the DS1 needs them to be joined; ds1-wifi-built-in), entered by the user in the
app for their own build. Networks joined on the car are kept in `state/ds1_networks.conf`.

| Key | Type | Default | Meaning |
|---|---|---|---|
| `SSID` | text | empty | DS1 hotspot name (empty = pick from Setup MMI > Wi-Fi) |
| `PASSWORD` | text | empty | DS1 hotspot password (goes only onto the user's own card, ARCHITECTURE section 8) |
| `SECURITY` | text | as old ds1_wifi.conf | Wi-Fi security type |
| `AUTO` | flag | on | join the DS1 automatically when seen |
| `ROLE_CLIENT` | flag | as old | the unit's Wi-Fi acts as a client |
| `HOST` / `PORT` / `URL` | text / number / text | DS1 defaults | DS1 address, HTTP port, page URL |
| `SEARCH` | flag | as old | search for the DS1 if HOST does not answer |
| `LINK_HOLD_S` | number | as old | seconds the link is held after the page closes |
| `BROWSER_INSTANCE` / `BROWSER_MODE` | number / text | as old | stock browser instance used for the page |
| `UI_PORT` / `UI_BIND` | number / text | as old | local port/bind address the runtime serves the DS1 page on |
| `UNITS` | `metric`/`us` | `us` | default units for everything (page, live data, timers, dyno, cockpit); v109: the page's `units` pref (`/units?set=`) wins once set |
| `FULLSCREEN` | flag | as old | page without the status bar |
| `CURSOR_SPEED`, `CURSOR_INVERT_X`, `CURSOR_INVERT_Y`, `CURSOR_PAD_MODE` | number / flag / flag / number | as old | touch pad cursor on the page |
| `LOG_DIR` | text | `/fs/sdb0/DS1_logs` | CSV logs (falls back to the other card) |
| `LOG_HZ` | number | as old | log rows per second |
| `LOG_ALWAYS` | flag | off | log whenever the DS1 sends (not only when switched on) |
| `LAUNCH_MODE` | `app` / `button` | `app` | MENU access: the Audi connect tile with the DS logo (default since 2026-12-06; on cars without Audi connect the plan also installs the twin MENU layouts), or the bottom-left button. The page's own pref (state) wins |

"as old" = the default in `ds1/Ds1.java` (same values as the v101 jar). The app team takes the exact default values
from that file until this table lists them.
`ds1_dtc.txt` (optional, `conf/`): fault code TAB description, plain text (NOT a config file, no magic line). It is
Dyno Spectrum data: the builder installs it only from the user's own source; it is never in a package we publish.

`state/ds1_prefs.conf` holds the page's own preferences (look, units, gauges…): written only by the runtime, opaque to
the app (the emulator may show defaults).

## 5. `cockpit.conf` — the DS1 picture on the virtual cockpit

| Key | Type | Default | Meaning |
|---|---|---|---|
| `COCKPIT_GAUGES` | flag | off | gauges shown (the DS1 page toggles it; the toggle is kept in `state/cockpit.conf`) |
| `COCKPIT_STYLE` | text | `stock` | look name |
| `FPS` | number | 10 (1..25) | pictures per second handed to the cockpit output (the cockpit team's DisplayableOutput paces itself; DESIGN.md section 7) |
| `COCKPIT_SCREEN` | `gauges`/`timers`/`dyno` | `gauges` | (v109) first cockpit screen; the page / action `cockpitscreen` change it (pref `cockpit_screen`) |
| `LAUNCH_HUD` | flag | on | (v109) a launch (0-60 / 0-100 run) takes over the cockpit picture while it runs, also with the gauges off (pref `launch_hud`) |
| `SHIFT_RPM` | number | 6500 | (v109) shift light rpm on the launch timer (pref `shift_rpm`) |

The app's export (kind `cockpit`, only together with the DS1 app) writes `COCKPIT_GAUGES=1`, `COCKPIT_STYLE=stock`,
`FPS=5` (the output's design target) and adds the per-car `cockpit_font.bin` (installer `font` kind, from the car's
own firmware fonts; without them the runtime uses PlainFont). Without the cockpit none of these is on the card.

## 5b. `carlook_menu.conf` — Setup MMI > Customize Car (v109, `CUSTOMIZE_CAR=1` + `CARLOOK_IN_SETUP=1`)

Made ONLY by the builder (carlook recipe `menu`, installer/builder/payloads/KINDS.md) from the train's stock
content.kzb; the app never writes the bytes. After the magic line:

```
FILE /mnt/app/eso/content.kzb <size>      the file and the size the offsets are for
GROUP <name>                              one Setup MMI line ("<name>: <current choice>")
CHOICE <name>                             first "Factory" (stock bytes), then "As exported" if the card differs
W <offset> <hex>                          the bytes this choice writes (every choice of a group: same offsets/lengths)
```
Groups the app puts in (custmenu 2026-12-12): Car model (drive select + car menu placeholder references; not on the A6
allroad), Paint, Rims (wheel node mesh references + Transformations), Rim finish (alloy material colours), Brake calipers,
Brake discs, Grille, Exterior trim (RS 7), Interior (menuall: the car panel's value groups, its own bytes), Car angle (angleall:
the car's own drive select + car menu placeholders, turned around its wheel centre, every model). Up to 16 groups. No byte belongs to two groups, so the groups combine in any order (installer/tests/test_custmenu.py).

The runtime (car/CarLookSetup.java) writes a choice only when the file has `<size>` bytes and its bytes at the group's
offsets are one of the group's choices; then remounts /mnt/app rw, writes in place, syncs, remounts ro. The look shows
after Restart MMI (the page's last line, press twice: stock performePersReset.sh). Unparseable file = the page says
there is nothing to customize. The uninstall restores the stock content.kzb (always a PUT target with the menu).

## 6. `pages.json` — custom pages (the app's edit mode)

Needs `PAGES=1` in `features.conf`. Schema id `oemu.pages/1`.

```
7.wolslaeR
{
  "schema": "oemu.pages/1",
  "entries": [
    { "where": "setup", "label": "My car", "page": "main" }
  ],
  "pages": [
    { "id": "main", "title": "My car", "items": [
      { "kind": "page",   "label": "Drive modes",      "page": "modes" },
      { "kind": "action", "label": "RS Focus now",     "action": "rsfocus" },
      { "kind": "toggle", "label": "Cockpit gauges",   "action": "cockpit" },
      { "kind": "choice", "label": "Star key (hold)",  "key": "touchpad.BTN_STAR_HOLD",
        "options": ["stock", "rsfocus", "nextmode", "ds1page"] },
      { "kind": "info",   "label": "OEMUnlocker by Realslow.7" }
    ]},
    { "id": "modes", "title": "Drive modes", "items": [
      { "kind": "action", "label": "Comfort", "action": "comfort" },
      { "kind": "action", "label": "Dynamic", "action": "dynamic" }
    ]}
  ]
}
```

### 6.1 Top level
| Member | Type | Required | Meaning |
|---|---|---|---|
| `schema` | string | yes | must be `oemu.pages/1`; anything else = file ignored |
| `entries` | array of entry | yes | where the pages are entered from (order = on-screen order) |
| `pages` | array of page | yes | page definitions |

### 6.2 Entry
| Member | Type | Meaning |
|---|---|---|
| `where` | `"setup"` | a line in the Setup MMI main list, placed just above the stock version line, after OEMUnlocker's own lines (Wi-Fi, Touch pad & buttons) in entry order. Only `setup` exists in v1; other values (`car` reserved) = entry ignored |
| `label` | string | the line text |
| `page` | page id | the page it opens |

### 6.3 Page
| Member | Type | Meaning |
|---|---|---|
| `id` | string `[a-z0-9_]{1,24}` | unique; duplicates: the first wins, later ones ignored |
| `title` | string | the page title (stock title bar) |
| `items` | array of item | the lines, top to bottom |

### 6.4 Item (`kind`)
| kind | Members | Shown as | Press does |
|---|---|---|---|
| `page` | `label`, `page` | stock sub-menu line with the "more" arrow | opens that page; BACK returns here |
| `action` | `label`, `action` (3.1) | stock line, no arrow | runs the action; the page stays (no confirmation popup in v1) |
| `toggle` | `label`, `action` (only `cockpit` or `logging` in v1) **or** `key` (6.5) | `[x] label` / `[ ] label` | flips it; the line text updates at once |
| `choice` | `label`, `key` (6.5), `options` (array of action names, or of `{ "value": v, "label": t }`) | `label: <current option's label>` | opens a stock list page titled `label` with one line per option, current marked `[x] `, others `[ ] `; pressing one sets it, keeps it (state file) and returns |
| `info` | `label` | stock line, not selectable (disabled) | nothing |

Unknown `kind`, missing required member, an `action` not available on this car (3.1), or a `page` id that does not exist
= that item is **not shown** (the rest of the page is). A page that ends up with no items shows one info line "(empty)".

### 6.5 Keys (`toggle` / `choice` storage)
| Key | Stored in | Available when | Effect |
|---|---|---|---|
| `touchpad.FIELD1` … `touchpad.FIELD6` | `state/touchpad.conf` (key without the prefix) | `TOUCHPAD` | live: the field uses it at once (same as Setup MMI > Touch pad & buttons) |
| `touchpad.BTN_STAR_PRESS` | same | `BUTTONS` and not `HEATED_WHEEL` | live |
| `touchpad.BTN_STAR_HOLD` | same | `BUTTONS` | live |
| `user.<NAME>` (`NAME` = `[A-Z0-9_]{1,24}`) | `state/pages.conf` as `NAME=value` | `PAGES` | stored only (a toggle stores `1`/`0`); for pages that show a remembered choice |

- `toggle` with `key`: only `user.*` keys. `choice`: `touchpad.*` or `user.*` keys.
- `choice` on a `touchpad.*` key: option values are action names (3.1), lower-cased; only `stock`, `none` and actions
  available on this car are kept (`page:<id>` is not offered in pages). An option given as a plain string gets the
  action's on-screen name as its label. `user.*` options: any string value; plain string = label is the value.
- Duplicate option values: the first is kept. At most 40 options. No option left = item not shown.
- Any other key, or a key not available = item not shown. Default value of a key = its value in the installed conf
  (`touchpad.conf` defaults from section 3), `0` for `user.*` toggles, the first option for `user.*` choices. A stored
  value that is not one of the options shows as the first option's label until changed.

### 6.6 Limits and rules (runtime and emulator identical)
- only the first 16 elements of `pages`, the first 40 of each `items` and the first 8 of `entries` are looked at
  (counted BEFORE checking them); the rest is ignored;
- at most 120 items are kept in total over all pages, counted in build order AFTER checking (shown items only; a
  `page` item counts before the items of the page it opens; the automatic "(empty)" line does not count). Once 120 are kept, every further item is not shown. Reason: the unit's
  free id ranges (300 events, 200 screens, 200 texts; DESIGN.md section 9);
- a page `id` that is not `[a-z0-9_]{1,24}`: that page is ignored; a duplicate `id`: the first wins;
- missing `title`: the id is the title. `label`/`title`: at most 60 characters (longer: first 59 + `…`, U+2026);
  shown as written, not translated;
- action names in `action` are trimmed and lower-cased;
- the pages form a **tree**. Build order: for each entry in order, the entry, then its page, then depth-first pre-order
  the pages its `page` items open (items in order). The FIRST reference met in this order keeps the page; every later
  reference to it (entry or `page` item, including loops back to an ancestor) is not shown. Pages never referenced are
  not built;
- screen / state / event ids are assigned by the runtime in order (entries first, then depth-first through `page`
  items); they are not part of the format and the app must not depend on them;
- everything renders with stock widgets in the stock Setup MMI look (DESIGN.md section 6); there are no colours,
  icons or positions in v1.

## 6b. State files written by the runtime (`state/`, unit only; the app never writes them)

| File | Body after the magic line |
|---|---|
| `touchpad.conf` | KV: `FIELD1..6`, `BTN_STAR_PRESS`, `BTN_STAR_HOLD`, `BTN_STAR_CODES` (they win over `conf/touchpad.conf` key by key) |
| `pages.conf` | KV: `NAME=value` for `user.NAME` keys |
| `cockpit.conf` | KV: `COCKPIT_GAUGES`, `COCKPIT_STYLE` |
| `ds1_prefs.conf` | `java.util.Properties` text: the DS1 page's own preferences (opaque to the app) |
| `ds1_networks.conf` | one network per line: `SSID` TAB `password` TAB `auto` (0/1) |

## 7. Versioning
A new incompatible version gets a new `schema` id (`oemu.pages/2`) or new keys; the runtime ignores what it does not
know. Changes to this file are listed below.

| Date | Change |
|---|---|
| 2026-12-05 | v1 |
| 2026-12-05 | v1.2: pages limit 16 (was 32), total item limit 120 |
| 2026-12-05 | v1.1: `RS_FOCUS_ESC` removed (ESC NOT_POSSIBLE, audit); `POPUP` and action confirmation popups inactive until a stock popup slot is verified |
| 2026-12-06 | v1.3: `POPUP` active again (borrowed Car popup 60087 in the small box, verified on the car by the user) |
