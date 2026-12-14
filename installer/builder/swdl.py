# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""SWDL card format: metainfo2.txt, final/hashes.txt, the green-menu screens and the README text.

Facts (installer/PLAN_OPS.md section 6, and what the real cars showed):
- metainfo2.txt is CRLF (the auto-run loader ignores an LF card); every other file on the card is LF.
- The signed nav-DB head (everything up to and including the [Signature] block) is the public one the unit checks
  and must stay byte-exact. SIGNED_HEAD_SHA256 is the sha256 of that head with LF line ends.
- File entry: CheckSumSize 524288, CheckSum = sha1 of the first 512 KiB, CheckSum1.. = sha1 of each further
  512 KiB chunk (rule checked on the stock K3341 metainfo2: 1429_HTDAPE.lump, 622186 bytes -> CheckSum + CheckSum1).
- [<dir>\\final\\Dir]: FileSize = sum of the sizes of the files in final/, CheckSum = sha1 of hashes.txt.
"""
import hashlib
import os

MARK = "7.wolslaeR"
CREDIT = "OEMUnlocker by Realslow.7 (Instagram @realslow.7)"
CHUNK = 524288
CARD_DIR = "oemunlocker"                       # package folder on the card
FINAL_SCRIPT = "./oemunlocker/final/finalScript.sh"
FINAL_DIR_SECTION = "oemunlocker\\final\\Dir"
FILE_SECTION = "oemunlocker\\swdl\\0\\default\\File"
STAMP_SOURCE = "../../stamp.txt"               # relative to oemunlocker/swdl/0/default -> oemunlocker/swdl/stamp.txt
STAMP_DEST = "/HBpersistence/SWDL/Log/service/OEMUnlocker"
FINAL_MAX_TIME = "600"
VENDOR = "Realslow.7"

SIGNED_HEAD = (
    '[common]\n'
    'vendor = "ESO"\n'
    'variant = "FMU-H-*-*-*"\n'
    'variant2 = "FM2-*-*-*-*"\n'
    'variant3 = "QC2-*-*-*-*"\n'
    'variant4 = "FMQ-*-*-*-*"\n'
    'region = "RoW"\n'
    'MetafileChecksum = "37259e4758d7c843f316aaaa306cced5211049cf"\n'
    '\n'
    '[common_Release_1]\n'
    'variant = "FMU-H-*-*-*"\n'
    'region = "RoW"\n'
    'name = "MIB1 navigation database"\n'
    'path = "./Mib1"\n'
    '\n'
    '[common_Release_2]\n'
    'variant = "FM2-*-*-*-*"\n'
    'variant2 = "QC2-*-*-*-*"\n'
    'variant3 = "FMQ-*-*-*-*"\n'
    'region = "RoW"\n'
    'name = "MIB2 navigation database"\n'
    'path = "./Mib2"\n'
    '\n'
    '[Signature]\n'
    'signature1 = "11583e2be1780d5ee04eb62c71e0d2f1"\n'
    'signature2 = "dab4162103aaf3a6497f8fd30e97c290"\n'
    'signature3 = "ee7d5c8d35bf53c29a8bbc2474c42175"\n'
    'signature4 = "ba89fea84694df7b8c3da7de41b82da6"\n'
    'signature5 = "cb39043600b6de3fe728adcba7148652"\n'
    'signature6 = "b6b7989079d3f2f44bcec54ef59212a2"\n'
    'signature7 = "133f9224b6bcc4492e6818b1475a7d83"\n'
    'signature8 = "0dde6b0489314cf4924be9e2e91db990"\n'
)
SIGNED_HEAD_SHA256 = "4e90281b0144e545a560310c926bb3becf349be3bab0d66583ed7e7d19653296"

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(HERE, "card_files")

# green menu entries: (label, card-route mode, unit launcher mode, file stem)
MENU = (
    ("Status", "status", "status", "status"),
    ("Install", "install", "install", "install"),
    ("Uninstall (restore original files)", "uninstall", "uninstall", "uninstall"),
    # the card route has no separate log mode in install.sh: its status run writes the report to oemunlocker/logs/
    ("Save logs to the card", "status", "savelogs", "savelogs"),
)
UNIT_ESD = "/mnt/app/eso/hmi/engdefs/oemunlocker.esd"
UNIT_LAUNCHER = "/mnt/app/eso/hmi/engdefs/scripts/oemunlocker.sh"
UNIT_WRAPPER = "/mnt/app/eso/hmi/engdefs/scripts/oemunlocker_{}.sh"
CARD_WRAPPER = "/fs/sda0/oemunlocker/menu/{}.sh"


def sha1(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def chunk_sums(data: bytes):
    """CheckSum, CheckSum1, ... = sha1 of each 512 KiB chunk (an empty file still has one CheckSum)."""
    return [sha1(data[i:i + CHUNK]) for i in range(0, max(len(data), 1), CHUNK)]


def template(name: str) -> str:
    with open(os.path.join(TEMPLATES, name), encoding="utf-8", newline="") as f:
        return f.read()


def hashes_txt(files):
    """files = [(name, bytes)] of final/ (except hashes.txt itself)."""
    out = []
    for name, data in files:
        out += [f'FileName = "{name}"', f'FileSize = "{len(data)}"', f'CheckSum = "{sha1(data)}"', ""]
    return "\n".join(out) + "\n"


def metainfo2(release, version, final_script: bytes, final_dir_size: int, hashes: bytes, stamp: bytes,
              check_update: bool) -> bytes:
    lines = [
        "",
        "[common]",
        'skipSaveTrainName = "true"',
        f'vendor = "{VENDOR}"',
        'skipCheckSignatureAndVariant = "true"',
        'region = "Europe"', 'region2 = "RoW"', 'region3 = "USA"', 'region4 = "Japan"', 'region5 = "China"',
        'region6 = "Taiwan"',
        'variant = "FM?-*-*-*-*"',
        f'release = "{release}"',
        'skipMetaCRC = "true"',
        'skipFileCopyCrc = "true"',
        'skipCheckVariant = "true"',
        'skipCheckRegion = "true"',
        f'FinalScript = "{FINAL_SCRIPT}"',
        f'FinalScriptChecksum = "{sha1(final_script)}"',
        f'FinalScriptMaxTime = "{FINAL_MAX_TIME}"',
        'FinalScriptName = "Final Script"',
        "",
        f"[{FINAL_DIR_SECTION}]",
        f'FileSize = "{final_dir_size}"',
        f'CheckSum = "{sha1(hashes)}"',
        "",
        "[oemunlocker]",
        f'VendorInfo = "{VENDOR}"',
        'DeviceDescription = "OEMUnlocker"',
        'DownloadGroup = "OEMUnlocker"',
        "",
        f"[{FILE_SECTION}]",
        f'checkUpdate = "{"true" if check_update else "false"}"',
        f'CheckSumSize = "{CHUNK}"',
    ]
    for i, s in enumerate(chunk_sums(stamp)):
        lines.append(f'CheckSum{i or ""} = "{s}"')
    lines += [
        f'FileSize = "{len(stamp)}"',
        f'Version = "{version}"',
        f'Source = "{STAMP_SOURCE}"',
        f'Destination = "{STAMP_DEST}"',
        'DisplayName = "OEMUnlocker"',
        'DeleteDestinationDirBeforeCopy = "false"',
        'UpdateOnlyExisting = "false"',
        "",
    ]
    text = SIGNED_HEAD + "\n".join(lines)
    return text.replace("\n", "\r\n").encode("ascii")


def parse_metainfo(text: str):
    """[(section name, {key: value})] in file order (sections repeat: [common] is there twice)."""
    out = []
    cur = None
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            cur = (line[1:-1], {})
            out.append(cur)
        elif "=" in line and cur is not None:
            k, v = line.split("=", 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
                v = v[1:-1]
            cur[1][k.strip()] = v
    return out


def _esd(screen, intro, entries):
    out = [
        "# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR",
        "#",
        f"# Green engineering menu screen ({intro}).",
        "# Screen names are one word and unique across every menu file on the unit.",
        "#",
        f"screen {screen} Main",
        "",
        "keyValue",
        "    value   String sys 0x00000000 0",
        f'    label   "{CREDIT}"',
        "    poll    0",
        "",
    ]
    for label, path in entries:
        out += ["script", f'    value   sys 1 0x0100 "{path}"', f'    label   "{label}"', ""]
    return "\n".join(out)


def card_esd():
    """Custom/GreenMenu/oemunlocker.esd (toolbox route, before install): runs oemunlocker/menu/<entry>.sh."""
    return _esd("OEMUnlockerCard", "toolbox route, runs the installer from the card in the SD slot",
                [(label, CARD_WRAPPER.format(stem)) for label, _, _, stem in MENU])


def card_menu_scripts():
    """{card-relative path under oemunlocker/: text} for the toolbox-route entries."""
    t = template("card_menu.sh")
    return {f"menu/{stem}.sh": t.replace("@MODE@", cmode).replace("@LABEL@", label)
            for label, cmode, _, stem in MENU}


def unit_esd():
    """The installed screen: runs the unit wrappers that call the launcher with their mode."""
    return _esd("OEMUnlocker", "installed by OEMUnlocker; the card must be in for install / uninstall",
                [(label, UNIT_WRAPPER.format(stem)) for label, _, _, stem in MENU])


def unit_menu_scripts():
    """{unit path: text} of the per-entry wrappers."""
    t = template("unit_menu.sh")
    return {UNIT_WRAPPER.format(stem): t.replace("@MODE@", umode).replace("@LABEL@", label)
            for label, _, umode, stem in MENU}


ADDON_NOTE = "Add-on card: installs only these changes and keeps everything else OEMUnlocker installed on the car."


def readme(plan, version, build, change_rows, wifi=False, note=None):
    """change_rows = [(id, title, kind, hw_status, where the status comes from)]. wifi: the card holds the
    owner's DS1 Wi-Fi (never the values here)."""
    opts = plan.get("options") or {}
    car = plan["car"]
    rel = opts.get("release", "OEMUnlocker")
    L = [
        CREDIT,
        "",
        f"Release: {rel}",
        f"Version: {version}   Build: {build}",
        f"Firmware train: {plan['train']}",
        f"Car: {car['model']} {car['year']} ({car['body']}{', ' + car['mu'] if car.get('mu') else ''})",
        f"Auto-run on insert: {'ON' if opts.get('autorun', True) else 'OFF'}",
    ] + ([f"Card: {note}"] if note else []) + ([
        "",
        ADDON_NOTE,
        f"(add-on '{opts['addon']}'; PLAN_OPS.md section 13. Uninstall with this card still removes ALL of OEMUnlocker.)",
    ] if opts.get("addon") else []) + [
        "",
        "WHAT THIS CARD CHANGES",
        "----------------------",
    ]
    if not change_rows:
        L.append("(no changes: this card only " + ("uninstalls)" if opts.get("uninstall_card") else "installs the menu)"))
    warn = []
    for cid, title, kind, hw, src in change_rows:
        L.append(f"- {title} [{kind}, {cid}] - {hw} ({src})")
        if hw != "VERIFIED_ON_CAR":
            warn.append(f"- {title}: {hw}")
    if warn:
        L += ["", "WARNING: these changes are not verified on a car yet. They may not work as shown in the app:"] + warn
    if opts.get("migrate_clustermap", True):
        L += ["", "Before installing, the card removes what the old cluster-map based mod left on the unit (if anything)",
              "and puts those files back to stock. Every removed file is kept on the card in oemunlocker/migrated/."]
    if wifi:
        L += ["", "This card holds YOUR DS1 Wi-Fi name and password (in the ds1.conf payload). Do not share this card",
              "or its files with anyone."]
    L += [
        "",
        "HOW TO INSTALL",
        "--------------",
        "Copy everything in this folder to the root of an empty FAT32 SD card. Engine running (or a battery charger on).",
        "1. Auto-run: put the card in the SD slot. The unit restarts into the software update and installs by itself.",
        "   (Only when this card has Swdlautorun.txt at its root; after one run it renames it to _Swdlautorun.txt.)",
        "2. Software update: MENU > Setup MMI > Software update > Update > pick the SD card > OEMUnlocker.",
        "3. Green engineering menu: OEMUnlocker > Install (after a first install, or with a toolbox that shows",
        "   Custom/GreenMenu/oemunlocker.esd).",
        "Everything installs in ONE run. The mod starts with the next MMI start: after an auto-run or software-update",
        "install the unit restarts by itself about 75 s after the update screen ends (the stock 'reset with",
        "persistence'). Keep the engine running until it has restarted. A file NORESTART.txt in oemunlocker/ turns",
        "that off; then hold the MMI power button about 10 s yourself. After a green-menu install, restart it yourself.",
        "The logs are on the card in oemunlocker/logs/ (install_<n>.txt, final_trace.txt, final_last.txt).",
        "Every original file is backed up on the unit and on the card (oemunlocker/backup/). Keep that card.",
        "",
        "HOW TO UNINSTALL",
        "----------------",
        "Put a file named UNINSTALL.txt in the oemunlocker/ folder of this card and run it like an install,",
        "or use the green engineering menu: OEMUnlocker > Uninstall. Everything goes back to the original files.",
        "Status only (changes nothing): a file named STATUS.txt in oemunlocker/.",
        "",
        "Trace logs on the unit are off. Put DEBUG_LOGS.txt at the card root to turn them on for one run.",
        "",
        "Free toolkit for your own car. Copyright (c) Realslow.7. PolyForm Noncommercial License 1.0.0 "
        "(polyformproject.org/licenses/noncommercial/1.0.0); commercial use needs written permission from Realslow.7.",
        "",
    ]
    return "\n".join(L)
