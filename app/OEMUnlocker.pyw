# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""OEMUnlocker by Realslow.7 (Instagram @realslow.7) - desktop launcher.

Double-click. Starts the local server (port 8777, no console window), opens the app in its own Edge/Chrome app
window and stops the server when that window is closed. If it is already running, opens another window, unless
that server runs older code than the files on disk (lib/codever.py): then it is stopped and a fresh one started.
Log: app/oemunlocker_app.log
"""
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8777
START_PAGE = "http://localhost:%d/" % PORT

if sys.executable.lower().endswith("pythonw.exe") or sys.stdout is None:
    log = open(os.path.join(HERE, "oemunlocker_app.log"), "a", encoding="utf8", buffering=1)
    sys.stdout = sys.stderr = log
print("\n=== start %s ===" % time.strftime("%Y-%m-%d %H:%M:%S"))
os.chdir(HERE)
sys.path.insert(0, HERE)


def port_in_use():
    with socket.socket() as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", PORT)) == 0


def find_browser():
    for c in (r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe",
              r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe",
              r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
              r"%LocalAppData%\Google\Chrome\Application\chrome.exe"):
        p = os.path.expandvars(c)
        if os.path.isfile(p):
            return p
    return shutil.which("msedge") or shutil.which("chrome")


def open_window():
    exe = find_browser()
    if not exe:
        import webbrowser
        webbrowser.open(START_PAGE)
        return False
    profile = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "OEMUnlocker", "profile")
    os.makedirs(profile, exist_ok=True)
    subprocess.run([exe, "--app=" + START_PAGE, "--user-data-dir=" + profile, "--no-first-run",
                    "--no-default-browser-check", "--window-size=1600,1000"])
    return True


def running_code():
    """The code fingerprint of the server on PORT (lib/codever.py), or None (old server without it / no answer)."""
    import json
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/info" % PORT, timeout=5) as r:
            return json.loads(r.read().decode("utf-8")).get("code")
    except Exception:
        return None


def port_owner():
    """PID of the process listening on 127.0.0.1:PORT (netstat -ano), or None."""
    try:
        out = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, timeout=20,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        return None
    for ln in out.splitlines():
        f = ln.split()
        if len(f) >= 5 and f[0] == "TCP" and f[1].endswith(":%d" % PORT) and f[3] == "LISTENING":
            return int(f[4])
    return None


def stop_stale_server():
    """A server started before the app's code changed keeps the old code (2026-12-07: the RS7 card was exported by a
    server from the day before and missed cockpit.conf). Stop it (only a python process) so a fresh one starts."""
    pid = port_owner()
    if not pid:
        return False
    try:
        info = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/FO", "CSV", "/NH"], capture_output=True,
                              text=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except Exception:
        info = ""
    if "python" not in info.lower():
        print("port %d is used by another program (%s); not stopped" % (PORT, info.strip()[:80]))
        return False
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(50):
        if not port_in_use():
            print("stopped the old server (pid %d): it was running older code" % pid)
            return True
        time.sleep(0.2)
    return False


def main():
    if port_in_use():
        from lib import codever
        if running_code() == codever.fingerprint() or not stop_stale_server():
            print("server already running, opening window only")
            open_window()
            return
    import server
    srv = server.make_server(PORT)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print("server on " + START_PAGE)
    if open_window():
        print("window closed, stopping")
        srv.shutdown()
    else:
        threading.Event().wait()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, traceback.format_exc()[-1500:], "OEMUnlocker failed", 0x10)
        except Exception:
            pass
