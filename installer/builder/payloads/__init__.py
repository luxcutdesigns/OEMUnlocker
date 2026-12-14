# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Payload makers: turn the plan's changes into FINAL unit files on the PC.

Interface (fixed; build_card.py relies on it):

    make(changes: list[dict], ctx: Ctx) -> list[dict]

`changes` = every change of ONE kind from plan.json (in plan order), so e.g. all text edits end up in ONE
lang_data.zip and all carlook recipes in ONE content.kzb. Each returned item:

    {"file": <PC path of the finished file, inside ctx.work_dir>,
     "target": <unit path, /mnt/app/...>,
     "mode": "644" | "755",
     "lsdjar": False | True,          # True: also add an LSDJAR op for target
     "change_ids": [ids that produced it]}

Rules: start from the STOCK file (ctx.fw.path(unit_path)), never from a modded one; output must be byte-for-byte
deterministic (same plan -> same bytes; fixed zip timestamps etc.); never write outside ctx.work_dir; raise
PayloadError with a clear message when an input cannot be applied (stock text differs, image size wrong ...).
"""
import importlib


class PayloadError(Exception):
    pass


class Ctx:
    def __init__(self, fw, plan_dir, work_dir, plan):
        self.fw = fw              # lib/fwprofile.FwProfile
        self.plan_dir = plan_dir  # folder of plan.json (relative input files resolve here)
        self.work_dir = work_dir  # scratch for this build
        self.plan = plan          # the whole plan.json dict (car facts, options)

    def input_path(self, p):
        import os
        return p if os.path.isabs(p) else os.path.join(self.plan_dir, p)


KINDS = ("text", "picture", "carlook", "jar", "config", "file", "font", "startup")


def maker(kind):
    if kind not in KINDS:
        raise PayloadError(f"unknown change kind {kind}")
    return importlib.import_module(f"{__name__}.{kind}").make
