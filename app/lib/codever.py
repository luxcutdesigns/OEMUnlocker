# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Fingerprint of the Python code a running app server has loaded.

Why: the desktop launcher reuses a server that is already running ("server already running, opening window only").
A server started before the app's code was updated keeps the OLD planner/configs in memory, so its export makes an
OLD card. That is what happened to the first RS7 card of 2026-12-07: the server had run since 2026-12-06 11:41, the
planner/configs that add conf/cockpit.conf and the cockpit font were saved at 16:27, and the 00:26 export had
DS1_COCKPIT=1 but no cockpit.conf (gauges off) and no font.

fingerprint() hashes name + size + mtime of every .py file the server imports (app/server.py, app/lib, the
installer's lib/builder/virtual code it imports in-process). STARTED is the value when this module was first
imported, i.e. when the server started. stale() is True when the files on disk differ from what is loaded.
"""
import hashlib
import os

from . import paths

_DIRS = (os.path.join(paths.APP, "lib"), os.path.join(paths.INSTALLER, "lib"),
         os.path.join(paths.INSTALLER, "builder"), os.path.join(paths.INSTALLER, "virtual"))
_FILES = (os.path.join(paths.APP, "server.py"),)


def _files():
    out = list(_FILES)
    for d in _DIRS:
        for dp, dns, fns in os.walk(d):
            dns[:] = [n for n in dns if n != "__pycache__"]
            out += [os.path.join(dp, f) for f in fns if f.endswith(".py")]
    return sorted(out)


def fingerprint():
    h = hashlib.sha256()
    for p in _files():
        try:
            st = os.stat(p)
        except OSError:
            continue
        h.update(("%s|%d|%d\n" % (os.path.relpath(p, paths.ROOT), st.st_size, int(st.st_mtime))).encode("utf-8"))
    return h.hexdigest()[:16]


STARTED = fingerprint()


def stale():
    return fingerprint() != STARTED
