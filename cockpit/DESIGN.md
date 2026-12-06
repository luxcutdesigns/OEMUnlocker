# Cockpit: our own path to the virtual cockpit NAV window

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

## 1. Options, ranked

| # | Path | Runs where | Risk | Verdict |
|---|---|---|---|---|
| A | DSI image displayable: our BMP → `createImageDisplayable` → `declareContexts` 70 = {did} → `switchContext(70, 4, session)`; refreshed with `requestUpdateImageDisplayable` | Java only, inside lsd | Medium: the stock HMI never uses this path; it may be drawn only as a background, and the fps is unknown | **Chosen** |
| B | Same image displayable, but the context steps go through stock `/eso/bin/apps/dmdt` (`dc 70 did`, `sc 4 70`, restore `sc 4 73`) | Java + a stock binary | Same as A; dmdt ignores wrong ids silently | Fallback (`Config.dmdtContexts = true`); also used for diagnostics |
| C | Our own native ARM program: NV client stream / EGL window surface accepted by displaymanager (`kdAcceptClientStreamNV`); draws with `glDrawTextureNV` (no shader compiler) | Native QNX 6.5 armv7 | High: unknown NV client API, needs a toolchain and SDK headers | Only if A and B fail; needs approval |
| D | Our native player on the stock `libnvss_video.so` decoder, fed by our H.264 (`H264Writer`) | Native | High | Not planned; H264Writer is kept for PC checks and as a possible input for C/D |

What option A needs from the car:
- the cluster map must already be coded (C7/C7.5 virtual cockpit);
- the cockpit must show the NAV/map tab;
- the navigation must keep the display-4 update rate above 0.

## 2. What runs where
- **Renderer** (`com.realslow7.oemunlocker.cockpit`): CockpitArt, CockpitFont, PlainFont, CockpitData, MapData. Pure Java, drawn to 800x480 0xRRGGBB.
  - CockpitStream and H264Writer are not used by option A.
- **Output** (`com.realslow7.oemunlocker.cockpit.output`):
  - `CockpitOutput` (interface)
  - `DisplayableOutput` (A, and B with the setting)
  - `BmpFrame` (24-bit BMP; exact round-trip verified)
  - `Dmdt` (stock tool helper)
- Everything compiles to Java 1.2 class files: javac `--release 8` → `tools/sb_patch.py` (StringBuilder → StringBuffer) → `downgrade_class.py`. Compile-only stubs are in `cockpit/stubs`.

## 3. Interface for the unit runtime team
```java
CockpitArt art = CockpitArt.load(layoutText, "/mnt/app/eso/hmi/oemunlocker/cockpit_font.bin"); // file missing -> PlainFont
DisplayableOutput.Config c = new DisplayableOutput.Config();   // did 99, context 70, display 4, session 7071, maxFps 5,
                                                               // restoreContext 73, dir /tmp, hold false, dmdtContexts false
CockpitOutput out = new DisplayableOutput(bundleContext, c, log);   // log = CockpitOutput.Log (unit decides if it writes)
out.start();                       // non-blocking; tracks DSIDisplayManagement; takes the window at the first frame
out.frame(rgb, 800, 480);          // any rate; keeps only the newest, paces itself (waits for the update response, maxFps)
out.state();                       // idle | waiting | showing | paused | failed: <why> | stopped
out.stop();                        // switch display 4 back (last nav context seen, else 73), destroy displayable, delete files
```

**Sequence**
1. The tracker finds the service.
2. The first frame goes to file 0.
3. `createImageDisplayable(new ResourceLocator("/tmp/oemu_cockpit_0.bmp"), 99)`. The plain path is proven from the firmware.
4. Wait for the response (or 1.5 s).
5. `declareContexts([70 = {99}])` and `switchContext(70, 4, 7071)`.
6. For each new frame: write the other file (.tmp, then rename) and call `requestUpdateImageDisplayable`.

**`activeContext(ctx, 4, session)`** with a context that is not ours:
- recorded for the restore;
- with `hold = false` (default): pause;
- with `hold = true`: re-switch at most every 2 s.

## 4. Frame files in /tmp (allowed by the coordinator: not a growing log)
- At most **2 files**: `/tmp/oemu_cockpit_0.bmp` and `/tmp/oemu_cockpit_1.bmp`, 1,152,054 B each at 800x480.
- A short-lived `.tmp` is renamed over one of them. The total never exceeds about 2.5 MB.
- **None at all while the cockpit is off.** The first file is written at the first `frame()` after `start()`; `stop()` deletes all of them.
- Nothing is written anywhere else. Nothing is logged unless the unit runtime's Log writes it (contract 0.5).

## 5. Font: never shipped
- `cockpit_font.bin` (Audi Type glyph bitmaps) is NOT in the jar, the repo release or any public package.
- **Source on the unit** (same on K3341, K3324, K3663):
  - `/mnt/app/eso/hmi/fonts/AudiTypeSemiExt_93_100_v22_high_2.ttf` (277,700 B)
  - `/mnt/app/eso/hmi/fonts/AudiTypeSemiExtBold_93_100_v11_high_3.ttf` (206,020 B)
- **PC builder:**
  - Command: `python -I cockpit/tools/mkfont.py oemunlocker/firmware/<TRAIN>/unit/mnt/app/eso/hmi/fonts <out>/cockpit_font.bin`
  - Sizes 46 (bold, digits), then 34, 23, 16 and 14. Needs Pillow.
  - Exits 2 if the fonts are missing.
- **Per-car package:** the plan `PUT`s it to e.g. `/mnt/app/eso/hmi/oemunlocker/cockpit_font.bin` (installer team picks the path). It is made only from that car's own firmware profile.
- **Renderer lookup:** the given file, then a resource, then the built-in **PlainFont** (our own 5x7 dot font, scaled with box-filtered edges; lower case drawn as capitals). `CockpitArt.plainFont` tells which one was used.
- Both ways pass the PC decode check.

## 6. Install and revert (plan ops, contract section 4)
**Install**
- `LSDJAR <unit path of our jar>`: the cockpit classes ride in the unit runtime jar, or in their own jar if the installer team prefers.
- `PUT oemunlocker/cockpit.conf <unit path>`: the Config values. The format is defined in `unit/CONFIG_FORMATS.md`, with the magic first line `7.wolslaeR`.
- `PUT cockpit_font.bin <unit path>`: optional, made per car.

**Nothing stock is replaced or patched.**
- No stock file changes.
- No `displaymanager.json` edit.
- No coding change.

**Revert**
- The uninstall removes those files, and LSDJAR is undone. At run time, `stop()` restores display 4.
- If the HMI dies while ours is shown: displaymanager state is not persisted, so a restart restores the stock contexts. *Assumed;* the navigation also re-switches 73/74/75 on its next view change.

## 7. Car test plan (one card, logs only)
1. Before: `dmdt gd` and `dmdt gc`, saved to card.
2. `start()`, then on the log: the create response (argument order), `activeContext`, the state.
3. `dmdt gd` again: does did 99 show, with which type and size? `dmdt gc`: is 70 = 99?
4. `dmdt ts 4 /fs/sda0/oemu_ts.png`: proves what goes to the cluster, without photos.
5. Measure the fps reached (log timestamps of the update responses).
6. If the image is not drawn in a display-4 context: try B, then report for option C.
7. `stop()`: display 4 is back on 73.

## 8. Needs approval
- Nothing for A and B.
- Option C only: use of the QNX 6.5 armv7 toolchain already in the user's WSL Docker (`qnx65-armv7-toolchain:8.5`; third-party, not mib-cluster-map). No new download.
