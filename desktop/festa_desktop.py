"""Festa Berau desktop launcher (Windows app and .bat launcher).

Runs the Streamlit app on the user's own computer, so news is fetched through
their own internet connection. Cloud servers (Streamlit Cloud, Vercel, GitHub
Actions...) get blocked by some portals such as Berau Terkini and Prokal.

Modes
  (default)              app window (pywebview / Edge WebView2); falls back to the
                         default browser plus a small control window
  --browser              console mode used by Jalankan-Festa.bat: opens the browser
  --self-test [--report] starts the server, checks health, runs the app script
                         headlessly; exit code 0 = OK (used by CI)
  --festa-server PORT    internal: the Streamlit server child process

Data (SQLite database, log) is portable: it lives in a data\\ folder next to
FestaBerau.exe (or next to Jalankan-Festa.bat), falling back to
%LOCALAPPDATA%\\FestaBerau when that folder is read-only.
"""
import argparse
import functools
import importlib
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser

APP_NAME = "Festa Berau"
FROZEN = getattr(sys, "frozen", False)
BASE_DIR = getattr(sys, "_MEIPASS", None) or os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))
APP_SCRIPT = os.path.join(BASE_DIR, "streamlit_app.py")
STARTUP_TIMEOUT = 180  # seconds; the first start of a frozen app can be slow

_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))

LOADING_HTML = """<!doctype html><html><body style="margin:0;height:100vh;display:flex;
align-items:center;justify-content:center;background:#0B1A24;color:#EFF6FC;
font-family:'Segoe UI',system-ui,sans-serif"><div style="text-align:center">
<div style="font-size:28px;font-weight:700;letter-spacing:.5px">Festa Berau</div>
<div style="margin-top:10px;opacity:.75">Memuat aplikasi&hellip;</div></div></body></html>"""


# --------------------------------------------------------------------------- #
# Paths and helpers
# --------------------------------------------------------------------------- #
def _writable(folder: str) -> bool:
    try:
        os.makedirs(folder, exist_ok=True)
        probe = os.path.join(folder, ".write-test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True
    except OSError:
        return False


@functools.lru_cache(maxsize=1)
def user_dir() -> str:
    """Folder that holds data\\ (database + log). Portable by default:
      1. FESTA_HOME (set by Jalankan-Festa.bat: the FestaBerau folder next to it)
      2. the folder of FestaBerau.exe
      3. %LOCALAPPDATA%\\FestaBerau, if the above is read-only (e.g. Program Files)
    """
    candidates = []
    if os.environ.get("FESTA_HOME"):
        candidates.append(os.environ["FESTA_HOME"])
    if FROZEN:
        candidates.append(os.path.dirname(os.path.abspath(sys.executable)))
    root = os.environ.get("LOCALAPPDATA") or os.path.join(
        os.path.expanduser("~"), ".local", "share")
    candidates.append(os.path.join(root, "FestaBerau"))
    for base in candidates:
        if _writable(os.path.join(base, "data")):
            return base
    return candidates[-1]


def default_db_path() -> str:
    return os.path.join(user_dir(), "data", "festa_berau.db")


def log_path() -> str:
    return os.path.join(user_dir(), "data", "festa.log")


def _ensure_streams() -> None:
    """Windowed (no-console) executables have sys.stdout/stderr = None."""
    if sys.stdout is None or sys.stderr is None:
        f = open(log_path(), "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = f
        if sys.stderr is None:
            sys.stderr = f


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url: str, timeout: float = 3.0):
    with _NO_PROXY.open(url, timeout=timeout) as resp:  # bypass office proxies
        return resp.status, resp.read()


def _log_tail(lines: int = 40) -> str:
    try:
        with open(log_path(), encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return "(log tidak tersedia)"


# --------------------------------------------------------------------------- #
# Server child process
# --------------------------------------------------------------------------- #
def _pid_alive(pid: int) -> bool:
    if os.name == "nt":
        import ctypes
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
        k32.CloseHandle(h)
        return bool(ok) and code.value == STILL_ACTIVE
    try:
        os.kill(pid, 0)  # POSIX only: signal 0 just checks existence
        return True
    except OSError:
        return False


def _watch_parent(pid: int) -> None:
    """Exit the server when the launcher process is gone (window closed, killed)."""
    if os.name == "nt":
        import ctypes
        SYNCHRONIZE = 0x00100000
        h = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
        if h:
            ctypes.windll.kernel32.WaitForSingleObject(h, 0xFFFFFFFF)
            os._exit(0)
    while _pid_alive(pid):
        time.sleep(2)
    os._exit(0)


def run_server(port: int, parent_pid: int) -> None:
    _ensure_streams()
    if parent_pid:
        threading.Thread(target=_watch_parent, args=(parent_pid,), daemon=True).start()
    os.chdir(BASE_DIR)
    from streamlit.web import cli as stcli

    sys.argv = [
        "streamlit", "run", APP_SCRIPT,
        f"--server.port={port}",
        "--server.address=127.0.0.1",
        "--server.headless=true",
        "--global.developmentMode=false",
        "--browser.gatherUsageStats=false",
        "--server.fileWatcherType=none",
    ]
    sys.exit(stcli.main())


def start_server(port: int, db_path: str) -> subprocess.Popen:
    cmd = [sys.executable] + ([] if FROZEN else [os.path.abspath(__file__)])
    cmd += ["--festa-server", str(port), "--parent-pid", str(os.getpid())]
    env = os.environ.copy()
    env.update({
        "FESTA_DB_PATH": db_path,
        "FESTA_DESKTOP": "1",
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
    })
    log = open(log_path(), "w", encoding="utf-8")
    return subprocess.Popen(
        cmd, env=env, cwd=BASE_DIR, stdin=subprocess.DEVNULL,
        stdout=log, stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def wait_until_ready(port: int, proc: subprocess.Popen,
                     timeout: float = STARTUP_TIMEOUT) -> bool:
    deadline = time.time() + timeout
    url = f"http://127.0.0.1:{port}/_stcore/health"
    while time.time() < deadline:
        if proc.poll() is not None:
            return False
        try:
            status, _ = _get(url)
            if status == 200:
                return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def stop_server(proc: subprocess.Popen) -> None:
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


# --------------------------------------------------------------------------- #
# Front-ends
# --------------------------------------------------------------------------- #
def run_window(port: int, proc: subprocess.Popen) -> None:
    """Native app window via pywebview (Edge WebView2). Raises if unavailable."""
    import webview

    for key in ("ALLOW_DOWNLOADS", "OPEN_EXTERNAL_LINKS_IN_BROWSER"):
        try:
            webview.settings[key] = True  # CSV/JSON downloads; article links -> browser
        except Exception:
            pass

    url = f"http://127.0.0.1:{port}"
    window = webview.create_window(APP_NAME, html=LOADING_HTML, width=1360,
                                   height=860, min_size=(960, 640))

    def _boot():
        if wait_until_ready(port, proc):
            window.load_url(url)
        else:
            window.load_html(
                "<body style='font-family:Segoe UI,sans-serif;padding:24px'>"
                "<h3>Festa gagal dimulai</h3><p>Lihat log: "
                f"<code>{log_path()}</code></p></body>")

    gui = "edgechromium" if os.name == "nt" else None
    webview.start(_boot, gui=gui)


def run_control_panel(port: int, proc: subprocess.Popen) -> None:
    """Fallback: open the default browser and show a tiny control window."""
    import tkinter as tk
    from tkinter import ttk

    url = f"http://127.0.0.1:{port}"
    state = {"done": False, "ok": False}

    def _boot():
        state["ok"] = wait_until_ready(port, proc)
        state["done"] = True

    root = tk.Tk()
    root.title(APP_NAME)
    root.geometry("400x170")
    root.resizable(False, False)
    msg = tk.StringVar(value="Memuat Festa Berau...")
    ttk.Label(root, textvariable=msg, wraplength=360, justify="center").pack(pady=(26, 14))
    row = ttk.Frame(root)
    row.pack()
    open_btn = ttk.Button(row, text="Buka di browser", state="disabled",
                          command=lambda: webbrowser.open(url))
    open_btn.pack(side="left", padx=6)
    ttk.Button(row, text="Keluar", command=root.destroy).pack(side="left", padx=6)

    def _poll():
        if not state["done"]:
            root.after(300, _poll)
            return
        if state["ok"]:
            msg.set("Festa Berau berjalan di browser Anda.\n"
                    "Biarkan jendela ini terbuka; klik Keluar untuk menutup.")
            open_btn.config(state="normal")
            webbrowser.open(url)
        else:
            msg.set(f"Festa gagal dimulai. Lihat log:\n{log_path()}")

    threading.Thread(target=_boot, daemon=True).start()
    root.after(300, _poll)
    root.mainloop()


def run_browser(port: int, proc: subprocess.Popen) -> int:
    """Console mode (used by Jalankan-Festa.bat)."""
    print("Memulai Festa Berau (tunggu sebentar)...", flush=True)
    if not wait_until_ready(port, proc):
        print("\nFesta gagal dimulai. Potongan log:\n")
        print(_log_tail())
        print(f"Log lengkap: {log_path()}")
        return 1
    url = f"http://127.0.0.1:{port}"
    print(f"\nFesta Berau berjalan di {url}")
    print("Biarkan jendela ini terbuka selama memakai Festa.")
    print("Untuk berhenti: tutup jendela ini atau tekan Ctrl+C.\n", flush=True)
    webbrowser.open(url)
    try:
        while proc.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    return 0


# --------------------------------------------------------------------------- #
# Self-test (CI)
# --------------------------------------------------------------------------- #
def self_test(report: str) -> int:
    lines, ok = [], True

    def out(s):
        lines.append(s)

    tmp = tempfile.mkdtemp(prefix="festa-selftest-")
    db_path = os.path.join(tmp, "festa_berau.db")
    os.environ["FESTA_DB_PATH"] = db_path

    out(f"{APP_NAME} self-test | frozen={FROZEN} | python={sys.version.split()[0]}")
    out(f"base_dir={BASE_DIR}")
    out(f"app_script exists: {os.path.exists(APP_SCRIPT)}")
    ok &= os.path.exists(APP_SCRIPT)

    required = ["festa.scrapers", "festa.classify", "festa.sentiment", "festa.storage",
                "festa.dashboard", "festa.clustering", "festa.intelligence",
                "festa.validation", "plotly.express", "bs4", "lxml", "openpyxl",
                "streamlit.testing.v1"]
    for mod in required:
        try:
            importlib.import_module(mod)
            out(f"import {mod}: ok")
        except Exception as exc:
            ok = False
            out(f"import {mod}: FAIL {exc!r}")
    for mod in ("google.genai", "webview"):  # optional features
        try:
            importlib.import_module(mod)
            out(f"import {mod} (optional): ok")
        except Exception as exc:
            out(f"import {mod} (optional): missing ({exc.__class__.__name__})")

    try:
        from festa.kbli import load_categories
        n = len(load_categories())
        out(f"kbli categories: {n}")
        ok &= n == 22
    except Exception as exc:
        ok = False
        out(f"kbli data: FAIL {exc!r}")

    port = free_port()
    proc = start_server(port, db_path)
    ready = wait_until_ready(port, proc)
    out(f"server health: {'ok' if ready else 'FAIL'}")
    if ready:
        try:
            status, body = _get(f"http://127.0.0.1:{port}/", timeout=10)
            out(f"index page: HTTP {status}, {len(body)} bytes")
            ok &= status == 200
        except Exception as exc:
            ok = False
            out(f"index page: FAIL {exc!r}")
    stop_server(proc)
    if not ready:
        ok = False
        out("--- server log tail ---\n" + _log_tail())

    try:  # execute streamlit_app.py headlessly (no browser, no scraping)
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(APP_SCRIPT, default_timeout=120)
        at.run()
        if at.exception:
            ok = False
            out("app script run: FAIL " + " | ".join(str(e.value) for e in at.exception))
        else:
            out(f"app script run: ok ({len(at.sidebar.button)} sidebar buttons)")
    except Exception:
        ok = False
        out("app script run: FAIL\n" + traceback.format_exc())

    out("RESULT: " + ("PASS" if ok else "FAIL"))
    text = "\n".join(lines)
    if report:
        with open(report, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    print(text, flush=True)
    return 0 if ok else 1


# --------------------------------------------------------------------------- #
def main(argv=None) -> int:
    import multiprocessing
    multiprocessing.freeze_support()

    parser = argparse.ArgumentParser(prog="FestaBerau", add_help=True)
    parser.add_argument("--festa-server", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--parent-pid", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--browser", action="store_true", help="buka di browser (mode konsol)")
    parser.add_argument("--self-test", action="store_true", help="uji cepat lalu keluar")
    parser.add_argument("--report", default="", help="file laporan self-test")
    args, _ = parser.parse_known_args(argv)

    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)

    if args.festa_server:
        run_server(args.festa_server, args.parent_pid)
        return 0

    _ensure_streams()
    if args.self_test:
        return self_test(args.report)

    db_path = os.environ.get("FESTA_DB_PATH") or default_db_path()
    port = free_port()
    proc = start_server(port, db_path)
    try:
        if args.browser:
            return run_browser(port, proc)
        try:
            run_window(port, proc)
        except Exception:
            traceback.print_exc()
            try:
                run_control_panel(port, proc)
            except Exception:
                traceback.print_exc()
                return run_browser(port, proc)
        return 0
    finally:
        stop_server(proc)


if __name__ == "__main__":
    sys.exit(main())
