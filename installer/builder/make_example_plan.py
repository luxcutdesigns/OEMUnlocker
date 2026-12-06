# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Write installer/schema/example_plan.json: a sealed oemu.plan/1 for an S6 2018 (C7.5, K3341) with a text edit,
a config file and (when unit/out/OEMUnlocker.jar exists) the jar.

    py -3 make_example_plan.py [--out PATH]
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALLER = os.path.dirname(HERE)
OEMU = os.path.dirname(INSTALLER)
sys.path.insert(0, os.path.join(INSTALLER, "lib"))

import oemuplan  # noqa: E402

OUT = os.path.join(INSTALLER, "schema", "example_plan.json")
JAR = os.path.join(OEMU, "unit", "out", "OEMUnlocker.jar")


def example_plan(out_path=OUT, with_jar=None):
    """The plan dict; input files are relative to the folder of out_path."""
    base = os.path.dirname(os.path.abspath(out_path))
    with_jar = os.path.isfile(JAR) if with_jar is None else with_jar
    changes = [
        {"id": "rs-mode-name", "title": "Individual is called RS Mode", "kind": "text", "mod": "rs_mode_texts",
         "hw_status": "BUILT_UNTESTED",
         "inputs": {"edits": [{"table": "HMICarMIBHigh3D", "lang": "en_US", "id": 227, "text": "RS Mode",
                               "expect": "Individual"}]}},
        {"id": "features", "title": "Feature switches", "kind": "config", "mod": "core",
         "hw_status": "BUILT_UNTESTED",
         "inputs": {"name": "features.conf",
                    "content": "TOUCHPAD=1\nBUTTONS=1\nRS_MODE=1\nCUSTOMIZE_CAR=0\nDS1_APP=0\n"}},
    ]
    if with_jar:
        changes.append({"id": "oemunlocker-jar", "title": "OEMUnlocker runtime (Java)", "kind": "jar",
                        "mod": "core", "hw_status": "BUILT_UNTESTED",
                        "inputs": {"file": os.path.relpath(JAR, base).replace(os.sep, "/"),
                                   "target": "/mnt/app/eso/hmi/lsd/jars/oemu_runtime.jar"}})
    plan = {
        "schema": oemuplan.PLAN_SCHEMA,
        "train": "MHI2_US_AU57x_K3341",
        "car": {"model": "S6", "year": 2018, "body": "C7.5", "mu": "MU1426", "audi_connect": True,
                "smartphone_interface": True, "hud": False, "heated_wheel": False, "air_suspension": False},
        "options": {"autorun": True, "release": "OEMUnlocker 1.0 example", "green_menu": True,
                    "debug_logs": False, "uninstall_card": False,
                    # files the v101-era package left on the unit (its green-menu stubs), removed on install
                    "migrate": ["/mnt/app/eso/hmi/oemunlocker_menu/status.sh",
                                "/mnt/app/eso/hmi/oemunlocker_menu/install.sh"]},
        "changes": changes,
    }
    return oemuplan.seal_plan(plan)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args(argv)
    plan = example_plan(a.out)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(plan, indent=1, sort_keys=True, ensure_ascii=True) + "\n")
    print(f"{a.out}: {len(plan['changes'])} change(s), checksum {plan['checksum']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
