<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Credits

## OEMUnlocker

**OEMUnlocker by Realslow.7** (Instagram [@realslow.7](https://www.instagram.com/realslow.7/)).
Idea, car testing, design and all OEMUnlocker code, tools and art in this repository: Realslow.7.
Licence: [PolyForm Noncommercial License 1.0.0](LICENSE), `Required Notice: Copyright (c) Realslow.7 (Instagram
@realslow.7) - OEMUnlocker - 7.wolslaeR`. Commercial use needs written permission from Realslow.7.

Thanks to everyone who tests OEMUnlocker on their car and sends reports and fixes (see [CONTRIBUTING.md](CONTRIBUTING.md)).

## Third-party projects (linked, not bundled)

OEMUnlocker ships **no** third-party patcher. The app's Patchers tab shows each one with its version, authors,
licence text and a link. Licence texts: [`patchers/LICENSES/`](patchers/LICENSES/). Details and risks:
[`patchers/CATALOG.md`](patchers/CATALOG.md), [`patchers/THIRD_PARTY_RISKS.md`](patchers/THIRD_PARTY_RISKS.md).

| Project | Authors | Licence | How OEMUnlocker uses it |
|---|---|---|---|
| [M.I.B. - More Incredible Bash](https://github.com/Mr-MIBonk/M.I.B._More-Incredible-Bash/releases) | MIBonk (Mr-MIBonk), MIB-Wiki; contributors Duke, catatonicChimp, MatiasO | GPL-2.0-or-later ([text](patchers/LICENSES/mib-more-incredible-bash-3.6.0.GPL-2.0.txt)) | Linked only. You download it from GitHub; OEMUnlocker writes its own `addFecs.txt` for your train. |
| [MIB2 High toolbox](https://github.com/jilleb/mib2-toolbox) | jilleb (Chillout) | MIT ([text](patchers/LICENSES/mib2-toolbox-4.1A.MIT.txt)) | Not bundled; studied for how the stock unit works. |
| [Audi-MIB2-Toolbox (MLB_Toolbox)](https://github.com/superkolos/Audi-MIB2) | superkolos | CC0-1.0 ([text](patchers/LICENSES/audi-mib2-toolbox.CC0-1.0.txt)) + GPL-2.0 parts | Not bundled. |
| [Dorothy](https://github.com/mrfixpl/Dorothy) | mrfix | none stated | Link only. |

## Python packages (installed by `Start OEMUnlocker.bat` from PyPI, not in this repository)

| Package | Licence |
|---|---|
| [Pillow](https://python-pillow.org/) | MIT-CMU (HPND) |
| [NumPy](https://numpy.org/) | BSD-3-Clause |
| [dissect.qnxfs](https://github.com/fox-it/dissect.qnxfs) (+ dissect.cstruct, dissect.util) | AGPL-3.0 (Fox-IT) - used as a separate, unmodified package to read QNX6 images |
| [python-lzo](https://github.com/jd-boyd/python-lzo) (optional, Python 3.10/3.11) | GPL-2.0 - used as a separate, unmodified package |

OEMUnlocker's own LZO1Z decoder (`firmware/tools/lzo1z.py`) is a clean Python implementation of the LZO1Z
decompression format, written for OEMUnlocker.

## Trademarks and firmware

Audi, MMI, the Audi rings, model names, Audi Type and the MMI software and pictures belong to AUDI AG and its
suppliers (Harman, e.solutions). Dyno Spectrum and DS1 belong to their owner. OEMUnlocker is not made, endorsed or
approved by any of them. Names are used only to say what OEMUnlocker works with. No Audi file is in this
repository: the app reads the stock files from **your own** MMI firmware update on your PC.

The DS (Dyno Spectrum) mark in `shared/art/` is used with permission from Dyno Spectrum, for the DS1 app's MENU tile
and icons only. It remains their trademark and is not covered by this repository's licence.
