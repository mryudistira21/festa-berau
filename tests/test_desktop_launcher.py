"""The desktop launcher (used by FestaBerau.exe and Jalankan-Festa.bat) must start
the Streamlit server and run the app script headlessly."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(ROOT, "desktop", "festa_desktop.py")


def test_launcher_self_test_passes(tmp_path):
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(tmp_path)          # keep logs/DB out of the user profile
    env.pop("FESTA_DB_PATH", None)
    result = subprocess.run(
        [sys.executable, LAUNCHER, "--self-test"],
        env=env, capture_output=True, text=True, timeout=300,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "RESULT: PASS" in result.stdout


def test_bat_launcher_is_crlf_ascii():
    path = os.path.join(ROOT, "launcher", "Jalankan-Festa.bat")
    data = open(path, "rb").read()
    assert data.isascii()
    assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b"")
