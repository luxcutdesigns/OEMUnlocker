# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""OEMUnlocker local server (stdlib only). Port 8777.

Static UI: web/.  API (JSON):
  GET  /api/info                       product, credit, trains, pipeline state, hw source
  GET  /api/setup                      first-run check (Python packages, your firmware, browser, optional JDK)
  GET  /api/firmware/job               "Add my firmware" job state + log
  POST /api/firmware/add               {source, train?} run firmware/tools/add_firmware.py on your MMI update folder
  GET  /api/profiles                   saved car profiles (newest first)
  GET  /api/profile?vin=               one profile
  POST /api/profile                    save (body = profile fields) -> profile
  POST /api/profile/delete             {vin}
  GET  /api/changes?vin=               the car's change list (checked and unchecked)
  POST /api/changes?vin=               {changes:[...]} replace the list -> {changes, checksum}
  POST /api/asset?vin=                 {dataUrl} -> {asset}
  GET  /api/asset?vin=&name=           a stored picture
  GET  /api/plan?vin=                  {plan (installer oemu.plan/1), skipped [{id,title,why}]}
  POST /api/export?vin=                build ONE package from the plan; body {only: "startup"} = add-on card with
                                       only those changes (keeps everything else installed on the car)
  GET  /api/startup/info?vin=          startup slots of the car's train (StartupImageConfig), default file, fonts, limits
  GET  /api/startup/stock?vin=&name=   a stock .canim / .raw2.zlib of the car's own firmware profile
  GET  /api/startup/font?vin=&name=    an MMI font of the car's own firmware profile (text layers, drawn on this PC)
  POST /api/startup/compile?vin=       {project, targets} -> {canim (base64), report}: the card builder's own compile
  GET  /api/mods?vin=                  available mods for this car (+ FEC list)
  GET  /api/patchers                   bundled third-party patchers
  GET  /api/licence?id=                licence / credits texts of one patcher
  GET  /api/hw                         hardware status table in use
  GET  /api/vu?vin=                    virtual unit info (data source, plan checksum, config files)
  GET  /api/vu/progress?vin=           preview build progress (step, n of 5, elapsed, remaining, percent, error)
  GET  /vu/<VIN>/fw/<file>             emulator firmware data of the VIRTUAL unit (stock + plan)
  GET  /vu/<VIN>/hmi/<file>            emulator kzb-side data (menu layouts, wizard icons) of the virtual unit
  GET  /vu/<VIN>/cfg/<file>            config files the plan installs (pages.json, touchpad.conf, features.conf)
  GET  /api/carmodels?train=             car models / bodies the train's firmware has (content.kzb, lsd.jxe, splash)
  GET  /car/<VIN>/<file>               the car's own 3D drive-select car from the virtual unit's content.kzb
  GET  /ds1/                           the LATEST DS1 page (v109: work/customize/page_v109/ds1ui.html, read fresh per
                                       request; fallback unit/.../ds1/ds1ui.html), for the emulator
  GET  /ds1/info                       which page /ds1/ serves (latest v109 or the jar copy), {sim: true}
  GET  /font/audi.ttf /font/audib.ttf  that page's fonts: the extracted firmware's own Audi fonts (as Ds1Web serves them)
  GET  /cockpit_designer/...          Cockpit tab: the website's gauge + virtual cockpit designer (static, made by
                                       tools/build_cockpit_designer.py; re-made here when the website .liquid is newer)
  GET  /data /units /perf /dyno /cockpit /prefs ...   SIMULATED answers to that page's requests (lib/ds1sim.py;
                                       the car: Ds1Web; shapes per work/customize/UNITS_CONTRACT.md)
"""
import http.server
import json
import mimetypes
import os
import socketserver
import sys
import traceback
from urllib.parse import parse_qs, unquote, urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from lib import codever  # noqa: E402,F401  (first: records the code this server runs)
from lib import carmodels  # noqa: E402
from lib import catalog, ds1sim, export, hw, mark, paths, project, setup, startup, vu  # noqa: E402

PORT = 8777
VERSION = "1.5"
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")
mimetypes.add_type("application/manifest+json", ".webmanifest")


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        k.setdefault("directory", paths.WEB)
        super().__init__(*a, **k)

    def log_message(self, fmt, *args):  # quiet: only errors go to the log
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Product", mark.PRODUCT)
        super().end_headers()

    # ------------------------------------------------------------ helpers
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _bytes(self, b, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _file(self, p, ctype=None):
        with open(p, "rb") as f:
            b = f.read()
        self._bytes(b, ctype or mimetypes.guess_type(p)[0] or "application/octet-stream")

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 40 * 1024 * 1024:
            raise ValueError("request too large")
        raw = self.rfile.read(n) if n else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    # ------------------------------------------------------------ GET
    def do_GET(self):
        u = urlparse(self.path)
        path, q = unquote(u.path), {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if path.startswith("/api/"):
                return self._api_get(path, q)
            if path.startswith("/vu/"):
                parts = path.split("/", 4)               # '', 'vu', VIN, area, rel
                if len(parts) == 5 and parts[3] in ("fw", "hmi", "cfg"):
                    r = vu.get(parts[2], parts[3], parts[4])
                    if r is None:
                        return self.send_error(404)
                    data, ctype = r
                    return self._bytes(data, ctype) if isinstance(data, bytes) else self._file(data, ctype)
                return self.send_error(404)
            if path.startswith("/car/"):                 # the car's own 3D drive-select car (lib/carmodels.py)
                parts = path.split("/", 3)               # '', 'car', VIN, rel
                r = carmodels.car_file(parts[2], parts[3]) if len(parts) == 4 else None
                if r is None:
                    return self.send_error(404)
                data, ctype = r
                return self._bytes(data, ctype) if isinstance(data, bytes) else self._file(data, ctype)
            if path in ("/ds1", "/ds1/", "/ds1/ds1ui.html"):   # the latest page (v109), as our runtime's Ds1Web serves it
                return self._bytes(ds1sim.page_bytes(), "text/html; charset=utf-8")
            if path == "/ds1/info":
                return self._json(ds1sim.page_info())
            if path in ("/font/audi.ttf", "/font/audib.ttf"):   # the page's fonts (Ds1Web: the unit's own Audi fonts)
                fp = ds1sim.font_path(path.endswith("audib.ttf"))
                return self._file(fp, "font/ttf") if fp else self.send_error(404)
            if path in ds1sim.PATHS:                          # SIMULATED live data for that page (no DS1 on a PC)
                return self._json(ds1sim.get(path, u.query))
            if path.startswith("/cockpit_designer/"):     # Cockpit tab: remade from the website's .liquid when newer
                _designer_fresh()
            if path == "/":
                self.path = "/index.html"
            return super().do_GET()
        except Exception as e:
            traceback.print_exc()
            return self._json({"error": str(e)}, 500)

    def _api_get(self, path, q):
        vin = q.get("vin", "")
        if path in NEEDS_VIN and not vin:
            return self._json({"error": "vin is required"}, 400)
        if path == "/api/info":
            st = hw.load()
            return self._json({"product": mark.PRODUCT, "credit": mark.CREDIT, "version": VERSION, "mark": mark.MARK,
                               "trains": project.trains(), "pipeline": vu.pipeline_state(), "hw_source": st["source"],
                               "teams": _team_status(), "code": codever.STARTED, "stale": codever.stale()})
        if path == "/api/setup":                          # first-run check: what this PC has / is missing
            return self._json(setup.check())
        if path == "/api/firmware/job":                   # "Add my firmware" progress + log
            return self._json(setup.job())
        if path == "/api/languages":                      # languages of a train's lang_data.zip
            return self._json({"languages": vu.languages(q.get("train", ""))})
        if path == "/api/carmodels":                      # models / bodies of a train's firmware (lib/carmodels.py)
            return self._json(carmodels.catalogue(q.get("train", "")))
        if path == "/api/profiles":
            return self._json(project.list_profiles())
        if path == "/api/profile":
            p = project.load_profile(vin)
            return self._json(p) if p else self._json({"error": "no profile"}, 404)
        if path == "/api/changes":
            return self._json(_changes_view(vin))
        if path == "/api/asset":
            p = project.asset_path(vin, q.get("name"))
            return self._file(p) if p else self.send_error(404)
        if path == "/api/plan":
            p = vu.plan_for(vin)
            return self._json({"plan": p["plan"], "skipped": [{"id": c["id"], "title": c["title"], "why": w}
                                                               for c, w in p["skipped"]]})
        if path == "/api/mods":
            prof = project.load_profile(vin)
            if not prof:
                return self._json({"error": "no profile"}, 404)
            r = catalog.mods_for(prof)
            r["fec"] = catalog.fec(prof)
            return self._json(r)
        if path == "/api/startup/info":
            return self._json(startup.info(vin))
        if path in ("/api/startup/stock", "/api/startup/font"):
            p = (startup.stock_file if path.endswith("stock") else startup.font_file)(vin, q.get("name", ""))
            return self._file(p, "application/octet-stream") if p else self.send_error(404)
        if path == "/api/patchers":
            return self._json(catalog.patchers())
        if path == "/api/licence":
            t = catalog.licence(q.get("id"))
            return self._json({"texts": t or [], "ready": t is not None})
        if path == "/api/hw":
            return self._json(hw.load())
        if path == "/api/vu":
            return self._json(vu.info(vin))
        if path == "/api/vu/progress":                    # preview build: step n of 5, elapsed, time left, percent
            return self._json(vu.progress(vin))
        return self._json({"error": "unknown endpoint"}, 404)

    # ------------------------------------------------------------ POST
    def do_POST(self):
        u = urlparse(self.path)
        path, q = unquote(u.path), {k: v[0] for k, v in parse_qs(u.query).items()}
        vin = q.get("vin", "")
        try:
            body = self._body()
            if path in ("/api/changes", "/api/asset", "/api/export", "/api/startup/compile") and not vin:
                return self._json({"error": "vin is required"}, 400)
            if path == "/api/firmware/add":               # {source: update folder, train?: name}
                return self._json(setup.add_firmware(body.get("source"), body.get("train") or ""))
            if path == "/api/profile":
                return self._json(project.save_profile(body))
            if path == "/api/profile/delete":
                project.delete_profile(body.get("vin"))
                return self._json({"ok": True})
            if path == "/api/changes":
                if not project.load_profile(vin):
                    return self._json({"error": "no profile"}, 404)
                project.save_changes(vin, body.get("changes") or [])
                return self._json(_changes_view(vin))
            if path == "/api/asset":
                return self._json({"asset": project.save_asset(vin, body.get("dataUrl"))})
            if path == "/api/export":
                return self._json(export.run(vin, only=body.get("only") or None))
            if path == "/api/startup/compile":
                import base64
                data, rep = startup.compile_project(vin, body.get("project"), body.get("targets"))
                return self._json({"canim": base64.b64encode(data).decode("ascii"), "report": rep})
            if path == "/api/open-folder":                 # show an export folder in Explorer (only under exports/)
                p = paths.inside(paths.EXPORTS, os.path.relpath(body.get("folder", ""), paths.EXPORTS))
                if p and os.path.isdir(p) and os.name == "nt":
                    os.startfile(p)  # noqa: S606
                return self._json({"ok": bool(p)})
            return self._json({"error": "unknown endpoint"}, 404)
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:
            traceback.print_exc()
            return self._json({"error": str(e)}, 500)


def _changes_view(vin):
    """The change list with each change's hw status and, if it is left out of the plan, why."""
    st = hw.load()
    p = vu.plan_for(vin)
    why = {c["id"]: w for c, w in p["skipped"]}
    ch = project.load_changes(vin)
    for c in ch:
        c["hw"] = hw.status_for(st, c, p["profile"])
        if c["checked"] and c["id"] in why:
            c["excluded"] = why[c["id"]]
    return {"changes": ch, "checksum": p["plan"]["checksum"]}


def _team_status():
    """Which other teams' deliverables exist (shown as 'stubbed' in the app)."""
    j = os.path.join
    return {
        "firmware_profiles": sorted(t for t in (os.listdir(paths.FIRMWARE) if os.path.isdir(paths.FIRMWARE) else [])
                                    if os.path.isfile(j(paths.FIRMWARE, t, "profile.json"))),
        "hardware_status": os.path.isfile(j(paths.SHARED, "hardware_status.json")),
        "builder": os.path.isfile(j(paths.INSTALLER, "builder", "build_card.py")),
        "virtual_installer": os.path.isfile(j(paths.INSTALLER, "virtual", "virtual_install.py")),
        "config_formats": os.path.isfile(j(paths.UNIT, "CONFIG_FORMATS.md")),
        "fec": os.path.isfile(j(paths.PATCHERS, "FEC.json")),
        "patchers": os.path.isfile(j(paths.PATCHERS, "CATALOG.json")),
        "cockpit": os.path.isfile(j(paths.COCKPIT, "tools", "mkfont.py")),     # own output path: built, untested on a car
    }


NEEDS_VIN = ("/api/profile", "/api/changes", "/api/asset", "/api/plan", "/api/mods", "/api/vu", "/api/vu/progress", "/api/export",
             "/api/startup/info", "/api/startup/stock", "/api/startup/font",
             "/api/profile/delete")
# the only old-sandbox files still read (read-only): the car panel's stock 3D car export and its car-menu table
SB_ALLOWED = ()   # 2026-12-11: no old-sandbox route any more (the car panel uses /car/<VIN>/)


def _designer_fresh():
    """web/cockpit_designer/ = tools/build_cockpit_designer.py output; re-run it when the website .liquid is newer"""
    import importlib.util
    try:
        sp = importlib.util.spec_from_file_location("build_cockpit_designer", os.path.join(HERE, "tools", "build_cockpit_designer.py"))
        m = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(m)
        if m.stale():
            m.build()
    except Exception:                                    # keep serving the last good copy
        traceback.print_exc()


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def make_server(port=PORT):
    return Server(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    srv = make_server(int(sys.argv[1]) if len(sys.argv) > 1 else PORT)
    print("OEMUnlocker on http://localhost:%d/" % srv.server_address[1])
    srv.serve_forever()
