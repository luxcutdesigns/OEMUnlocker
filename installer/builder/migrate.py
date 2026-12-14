# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""The standard migration list (installer/PLAN_OPS.md section 9): MIG ops that bring a car carrying the old
cluster-map based mod back to stock before OEMUnlocker installs. Every op is conditional on the car, so the list
is harmless on a clean car.
"""
import os

APP = "/mnt/app"
PROD = "/mnt/system/etc/eso/production"
SPI = PROD + "/smartphone_integrator.json"
JARS = APP + "/eso/hmi/lsd/jars"
LSD = APP + "/eso/hmi/lsd"
ENGDEFS = APP + "/eso/hmi/engdefs"
GAL = APP + "/eso/lib/gal_dualscreen"
SYSPIC = APP + "/eso/hmi/lsd/images/HMISystemMIBHigh3D"
CAMPIC = APP + "/eso/hmi/lsd/images/HMIEarlyAppsMIBHigh3D"
OLD_JARS = ("ClusterMapGate.jar", "ClusterMapSettings.jar", "OEMUnlocker.jar")


class MigError(Exception):
    pass


def standard_ops(fw):
    """Returns (ops, copies): plan.txt op tuples in order, and [(card src, PC file)] for MIGSTOCK.
    Raises MigError when a delete would hit a stock file of the train (wrong firmware profile or list)."""
    stock = fw.stock_files()
    ops = [("MIGRESTORE", SPI, SPI + ".gal-dualscreen.original", "gal_dualscreen")]
    ops += [("MIGLSD", j) for j in OLD_JARS]
    ops += [("MIGDEL", f"{JARS}/{j}") for j in OLD_JARS]
    ops += [("MIGGLOB", JARS, "ClusterMapSettings.jar.before_"), ("MIGGLOB", JARS, "OEMUnlocker.jar.before_")]
    ops += [("MIGGLOB", LSD, p) for p in ("lsd.sh.before_", ".aacluster_", ".realslow7_")]
    ops += [("MIGDEL", GAL + "/realslow7_native_app.conf"),
            ("MIGRMDIR", GAL, SPI),
            ("MIGDEL", APP + "/navigation/stream-player")]
    ops += [("MIGDEL", f"{ENGDEFS}/{n}") for n in ("cluster-map.esd", "aa-cluster-map.esd", "oemunlocker.esd")]
    ops += [("MIGRMDIR", APP + "/eso/hmi/oemunlocker_menu", "-"), ("MIGRMDIR", APP + "/eso/hmi/clustermap_menu", "-")]
    ops += [("MIGDEL", p) for p in (APP + "/eso/content.kzb.tint", APP + "/eso/lib/libdmdt_flush.so",
                                    APP + "/root/vcaa_turn_text")]
    for n in ("9900.png", "9901.png"):            # only when the train does not ship them
        if f"{SYSPIC}/{n}" not in stock:
            ops.append(("MIGDEL", f"{SYSPIC}/{n}"))

    for op in ops:                                 # never delete what the firmware ships
        if op[0] == "MIGDEL" and op[1] in stock:
            raise MigError(f"MIGDEL {op[1]} is a stock file of {fw.train}")
        if op[0] == "MIGGLOB":
            hit = [s for s in stock if s.startswith(op[1] + "/" + op[2]) and "/" not in s[len(op[1]) + 1:]]
            if hit:
                raise MigError(f"MIGGLOB {op[1]} {op[2]} would match stock {hit[0]}")
        if op[0] == "MIGRMDIR":
            hit = [s for s in stock if s.startswith(op[1] + "/")]
            if hit:
                raise MigError(f"MIGRMDIR {op[1]} holds stock {hit[0]}")

    copies = []
    # The old mod also replaced the status-bar pictures 8840/8841/9114 and the camera top-view car 218887/218880
    # (its enable_hook.sh "Status bar icons" / "Camera car picture" steps). install.sh puts a MIGSTOCK file back only
    # when its size differs or the run found another trace of the old mod, so a clean car copies nothing.
    stock_paths = [APP + "/eso/content.kzb", JARS + "/lang_data.zip"] + \
        [f"{SYSPIC}/{n}.png" for n in (8702, 8703, 8704, 8840, 8841, 9114)] + \
        [f"{CAMPIC}/{n}.png" for n in (218887, 218880)]
    for p in stock_paths:
        if not fw.exists(p):
            if p.startswith(SYSPIC) or p.startswith(CAMPIC):
                continue                            # pictures only where the train has them
            raise MigError(f"MIGSTOCK {p}: not in the firmware profile of {fw.train}")
        src = "payload/stock/" + p[len(APP) + 1:]
        pc = fw.path(p)
        ops.append(("MIGSTOCK", p, src, str(os.path.getsize(pc))))
        copies.append((src, pc))
    return ops, copies
