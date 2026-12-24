# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe for the PocketDesk host, shared by all platforms.
# Build with:  pyinstaller --clean -y pocketdesk.spec
import sys
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

datas = []
hidden = collect_submodules("mss")

if sys.platform.startswith("linux"):
    # On Linux, pynput's X backend opens an X display *at import time*, so it
    # can't be imported on a headless build machine (e.g. CI runners). Ship the
    # pynput package as plain source files instead — it imports fine at runtime,
    # where a display exists — and bundle the backend's own dependencies (which
    # DO import cleanly without a display) so they're present in the binary.
    datas += collect_data_files("pynput", include_py_files=True)
    hidden += collect_submodules("Xlib") + ["six"]
elif sys.platform == "darwin":
    hidden += collect_submodules("pynput") + ["pynput.keyboard._darwin", "pynput.mouse._darwin"]
elif sys.platform.startswith("win"):
    hidden += collect_submodules("pynput") + ["pynput.keyboard._win32", "pynput.mouse._win32"]

a = Analysis(
    ["host.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hidden,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PocketDesk-Host",      # -> PocketDesk-Host.exe on Windows
    console=True,                 # the host prints the access code to a console
    debug=False,
    strip=False,
    upx=False,
    bootloader_ignore_signals=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
