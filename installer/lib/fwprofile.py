# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Where the STOCK unit files of a train are on the PC (read-only).

firmware/<TRAIN>/unit/ (firmware team, ARCHITECTURE.md section 3) holds files at their unit paths, e.g.
firmware/<TRAIN>/unit/mnt/app/eso/content.kzb. It is made on the user's PC from their own MMI update with
firmware/tools/make_profile.py (or "Add my firmware" in the app); nothing of it is shipped.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OEMU = os.path.abspath(os.path.join(HERE, "..", ".."))            # .../oemunlocker
FALLBACK_APP = {}


class FwProfile:
    def __init__(self, train, fw_dir=None):
        self.train = train
        self.dir = fw_dir or os.path.join(OEMU, "firmware", train)
        self.profile = {}
        pj = os.path.join(self.dir, "profile.json")
        if os.path.isfile(pj):
            with open(pj, encoding="utf-8") as f:
                self.profile = json.load(f)
        unit = os.path.join(self.dir, "unit")
        if os.path.isdir(os.path.join(unit, "mnt", "app")):
            self.app_root = os.path.join(unit, "mnt", "app")
        elif train in FALLBACK_APP and os.path.isdir(FALLBACK_APP[train]):
            self.app_root = FALLBACK_APP[train]
        else:
            raise FileNotFoundError(f"no stock unit files for {train} (expected {unit}/mnt/app). Add your own firmware: py -3 firmware/tools/add_firmware.py <your MMI update folder>")

    def path(self, unit_path):
        """PC path of a stock unit file, e.g. path('/mnt/app/eso/content.kzb')."""
        if not unit_path.startswith("/mnt/app/"):
            raise ValueError(f"only /mnt/app files are in a firmware profile: {unit_path}")
        return os.path.join(self.app_root, *unit_path[len("/mnt/app/"):].split("/"))

    def exists(self, unit_path):
        return os.path.isfile(self.path(unit_path))

    def stock_files(self):
        """Unit paths of every stock file (for the DEL guard)."""
        out = {p for p in (self.profile.get("files") or {}) if p.startswith("/mnt/app/")}
        for d, _, fs in os.walk(self.app_root):
            rel = os.path.relpath(d, self.app_root).replace(os.sep, "/")
            for f in fs:
                out.add("/mnt/app/" + (f if rel == "." else rel + "/" + f))
        return out
