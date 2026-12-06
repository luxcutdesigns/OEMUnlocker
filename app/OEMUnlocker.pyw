# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""OEMUnlocker by Realslow.7 (Instagram @realslow.7) - desktop launcher.

Double-click. Starts the local server (port 8777, no console window), opens the app in its own Edge/Chrome app
window and stops the server when that window is closed. If it is already running, opens another window.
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


def main():
    if port_in_use():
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
