# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for the Festa Berau Windows app.
#
#   pip install -r desktop/requirements-desktop.txt
#   pyinstaller desktop/FestaBerau.spec --noconfirm --clean
#
# Output: dist/FestaBerau/FestaBerau.exe (one-folder build: starts faster than
# one-file, which would unpack ~300 MB to a temp folder on every launch).
import os
import sys

from PyInstaller.utils.hooks import (collect_all, collect_data_files,
                                     collect_submodules, copy_metadata)

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
sys.path.insert(0, ROOT)  # so `festa` can be collected

datas = [(os.path.join(ROOT, "streamlit_app.py"), ".")]
binaries = []
hiddenimports = collect_submodules("festa")
datas += collect_data_files("festa")          # KBLI / thematic JSON files

# Streamlit: frontend assets, runtime, and its own version metadata
d, b, h = collect_all("streamlit")
datas, binaries, hiddenimports = datas + d, binaries + b, hiddenimports + h
datas += copy_metadata("streamlit")

datas += collect_data_files("plotly")

for optional in ("google.genai", "webview"):  # Gemini backend; native window
    try:
        d, b, h = collect_all(optional)
        datas, binaries, hiddenimports = datas + d, binaries + b, hiddenimports + h
    except Exception:
        pass

excludes = [
    "torch", "tensorflow", "sentence_transformers", "transformers",
    "matplotlib", "IPython", "jupyter", "notebook", "pytest",
]

a = Analysis(
    [os.path.join(SPECPATH, "festa_desktop.py")],
    pathex=[ROOT],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FestaBerau",
    console=False,                            # windowed app, no black console
    icon=os.path.join(SPECPATH, "festa.ico"),
    upx=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name="FestaBerau",
    upx=False,
)
