# Cockpit: how the stock unit gets pictures onto the cluster's NAV window

OEMUnlocker — (c) Realslow.7 — 7.wolslaeR

Every fact below comes from STOCK firmware unless it is marked *assumed* or *upstream doc*. None of it was tried on a car.

**Sources**
- Base firmware: K3341 (MHI2_US_AU57x_K3341_MU1426).
  - `work/firmware_extract`: app70 = /mnt/app, mifs2_70 = the ifs root.
  - The raw `MMX2/efs-sys/70/default/efs-system.img`.
  - The J9 ROM (`ifs/rom.classes`), read with `sandbox/tools/j9rom.py`.
- Cross-check: K3324 and K3663, extracted to scratch `cockpit\fw\` with a copy of `firmware/tools/fwimg.py`.
  - Re-extracting K3341 the same way gives byte-identical results.

## 1. The stream-player is NOT stock
- `stream-player` is in none of the stock file lists of K3341, K3324 or K3663. No firmware has any H.264 player program.
- `/mnt/app/navigation/stream-player` is mib-cluster-map's `player/opengl_gpu.cc`. Their `docs/Development.md` says: "stream-player: decodes, draws into displayable 3".
- `work/own_player` is the same upstream source, rebuilt without changes.
- So the v42–v101 cockpit fed an upstream program, and contract 0.3 rules it out.
- Our Java H.264 encoder only existed to feed that player.

## 2. The stock chain from a picture to the cluster
```
client draws a displayable (NV client stream, or an image file)    e.g. navigation map = displayable 33
  -> displaymanager (ifs root /eso/bin/apps/displaymanager) composes the displayables of the context active on a display
  -> display 4 = DISPLAYTYPE_H264_MOST -> NvVideoStreamEncoder (hardware H.264) -> libnvtsmux (MPEG-TS) -> /dev/mlb/isoTX2 (MOST)
  -> the cluster shows it in its map ("NAV") window
```

**Evidence: displaymanager strings (K3341 offsets)**
- `0x4e18 NvVideoStreamEncoderEncodeFrame`, `0x4e74 NvVideoStreamEncoderOpen`.
- Imports `libnvvsenc.so` and `libnvtsmux.so`.
- `0x7a2d4 evtSetDisplayType: DISPLAYTYPE_H264_MOST`
- `0x79fc8 switchContext() MOST Video Encoder display:%d`
- `0x7d360 CMOSTEncoderInterface::reconfigureEncoder ... width:%d height:%d`
- `0x29b8 kdAcceptClientStreamNV`: this is how other processes hand it displayables.

**Evidence: stock `/etc/displaymanager.json`** (inside efs-system.img; byte-identical on all 3 trains)
- `most_encoder` = {
  - device `/dev/mlb/isoTX2`
  - queue_size 8
  - nv_frames_per_gop 5
  - nv_bytes_per_frame 20000
  - channel 12288000
  - encoder 9600000
  - maintain_mux 0 }
- `video_over_most.force_routing` = `component_control`
- `client_filtering` = `nearest`
- Display 0 is the main screen. The `2_lvds` block lists display id 4.

**Consequence: the H.264 to the cluster is made by the stock displaymanager in hardware.** We only need our pixels in a displayable, and that displayable in the context active on display 4.

## 3. Who drives display 4 today: the stock navigation (Java)
`de/audi/tghu/navi/app/cluster/GfxStreamController`:
- It builds `new DisplaySwitchContextCommand(ctx, 4, 9876)` (bytecode `iload_3; iconst_4; sipush 9876`).
- `mapDsiToDisplayContext` returns 73 or 74. `viewModeToDisplayContext` returns 73 or 75.
- `switchUpdateRate` calls `DisplaySetUpdateRateCommand(4, rate)`. *Assumed:* this lowers or stops the encoder when the map is not shown.
- `DisplaySwitchContextCommand.execute` calls `DSIDisplayManagement.switchContext(contextID, displayID, sessionID)`.

The stock context table, from `de/audi/tghu/fwhmi/DisplayManagerMIBHigh.defineContexts`:
- 0..69, then 71 = [27], 72 = [], 73 = [33], 74 = [58], 75 = [20], 76 = [16, 59].
- **Context 70 is not declared on any of the 3 trains.**
- Meaning of the ids: 16 = HMI, 33 = the cluster map. 58 is probably the Google Earth cluster view (*assumed*). 20 = the route map (KDK).
- The table and GfxStreamController are the same on K3341, K3324 and K3663.
- *Upstream doc:* on the A7 C7.5, window 33 is 800x298. `dmdt gd` on a car gives the real size.

## 4. The stock way to show an IMAGE FILE as a displayable (the key find)
**displaymanager strings (identical on K3324; about +0x100 on K3663)**
- `0x7a844 createImageDisplayable(displayable_ID:%d, Resource:%s)`
- `0x7a72c requestUpdateImageDisplayable(...)`
- `0x7b02c Bitmap with the same did exists already!`
- `0x7af6c error by reading the file: <%s>!`
- `0x7ad5c did is not from DT_BACKGROUND type!`
- `0x7a8f0 URL is invalid!`

**Image loading**
- Uses libimg `img_load_file` (called at va 0x140cc8).
- Its codec table at `0x824b0` lists png, bmp, gif, jpg and tga.

**The resource is a plain absolute path.**
- There is no `file://` and no `://` string anywhere in the binary.
- The "invalid" check only tests for a non-empty string.
- The debug handler builds `/fs/sda0/audi.png` (also `/fs/sda0/audi_black.png`) and posts the same event as `createImageDisplayable`.

**Java side (stock lsd, identical on all 3 trains)**
- `org/dsi/ifc/displaymanagement/DSIDisplayManagement`:
  - `createImageDisplayable(ResourceLocator, I)`
  - `requestUpdateImageDisplayable(ResourceLocator, I)`
  - `destroyImageDisplayable(I)`
  - `declareContexts(DisplayContext[])`
  - `switchContext(III)`
  - `getDisplayableInfo(II)`
  - `takeScreenshot(I, String)`
  - `setUpdateRate(II)`
- `DSIDisplayManagementListener`:
  - `createImageDisplayableResponse(II)`
  - `requestUpdateImageDisplayableResponse(II)`
  - `destroyImageDisplayableResponse(II)`
  - `activeContext(III)`
- `DisplayContext(int, int[])`
- `ResourceLocator`:
  - constructors `()`, `(int)`, `(String)` (stores the url, id = -1; a null string throws), `(int, String)`

**No stock screen calls `createImageDisplayable`.** It appears only in the wrappers (NullDSIDisplayManagement, the LoggingDecorator, the Proxy and the Provider) and in DSITracer.jar.

**How stock Java reaches the service** (`fwhmi/DisplayManager.start`):
- `ServiceTracker(bc, "org.dsi.ifc.displaymanagement.DSIDisplayManagement", this)`.
- Its listener is registered as the OSGi service `org.dsi.ifc.base.DSIListener` with:
  - DEVICE_NAME = `org.dsi.ifc.displaymanagement.DSIDisplayManagementListener`
  - DEVICE_INSTANCE = 0

## 5. Stock dmdt
- Files: `/eso/bin/apps/dmdt` (11,880 B) and `/eso/lib/libdmdt_core.so`. Identical on K3324; K3663 differs only in build strings.
- Commands: `gd`, `gc`, `gs`, `dc cid did…`, `sc display cid`, `sb display`, `dm display on|off`, `ts display path`.
- Stock scripts run it with `LD_LIBRARY_PATH=/eso/lib IPL_CONFIG_DIR=/etc/eso/production` (see `enableDisplayMgrDebugMode.sh`).
- *Upstream doc:* the cluster's display id is 4, and dmdt silently ignores wrong ids.
- `ts 4 /fs/sda0/x.png` saves a stock screenshot of exactly what goes to the cluster.

## 6. Other stock video facilities (none is the best fit)

| Facility | What it is | Usable for us? |
|---|---|---|
| `libnvss_video.so`, `libnvsc_video.so` | NVIDIA H.264 decoder, as used by gal | Native code only |
| `/eso/bin/apps/videoovermost` (+ .sh) and the `asimmx{videoovermost,videoencoding,videomanagement}` proxies | MOST video routing for SDIS/rear seats | No |
| `libdsikomogfxstreamsinkproxy` | Stream control | No pixel input |
| `enableKombiMapMOST.sh`, `SCALE/clustermap_activate.sh` | Coding for "map in cluster" | A prerequisite the car must already have |
| `/mnt/app/navigation/KombiDEBUGMostInMainMap` | Shows the cluster stream on the main screen | Bench tests only |

## 7. Answer
Yes. Our Java in the HMI can do it with stock facilities only:
1. Create an image displayable from a BMP our renderer writes.
2. Declare context 70 = {it}.
3. Switch display 4 to it.
4. Refresh it with `requestUpdateImageDisplayable`.
5. Switch back to the navigation context when done.

The stock displaymanager does the encoding and the MOST transport.

**Unproven (car only):**
- whether a DT_BACKGROUND displayable is drawn inside a display-4 context;
- the refresh rate it reaches;
- the order of the response arguments.

## 8. Upstream package: read only
Read: `docs/Development.md`, `config/gal_dualscreen.conf`, `config/profiles.conf`.

What it told us about stock:
- display 4 is the cluster;
- window 33 is the stock map, and its size differs per car;
- stock contexts are 72 to 75;
- the unit's GLES2 has no online shader compiler.

Nothing was copied.

## 9. Font source (for the renderer)
- `/mnt/app/eso/hmi/fonts/AudiTypeSemiExt_93_100_v22_high_2.ttf` (277,700 B)
- `/mnt/app/eso/hmi/fonts/AudiTypeSemiExtBold_93_100_v11_high_3.ttf` (206,020 B)
- Same names and sizes on K3341, K3324 and K3663.
