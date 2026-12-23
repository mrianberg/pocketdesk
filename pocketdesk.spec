# -*- mode: python ; coding: utf-8 -*-
# PyInstaller build recipe for the PocketDesk host, shared by all platforms.
# Build with:  pyinstaller --clean -y pocketdesk.spec
import sys
from PyInstaller.utils.hooks import collect_submodules

# bundle pynput's platform backends and mss explicitly — they're imported
# dynamically, so PyInstaller can't see them by static analysis alone.
hidden = collect_submodules("pynput") + collect_submodules("mss")
if sys.platform.startswith("linux"):
    hidden += ["pynput.keyboard._xorg", "pynput.mouse._xorg"]
elif sys.platform == "darwin":
    hidden += ["pynput.keyboard._darwin", "pynput.mouse._darwin"]
elif sys.platform.startswith("win"):
    hidden += ["pynput.keyboard._win32", "pynput.mouse._win32"]

a = Analysis(
    ["host.py"],
    pathex=[],
    binaries=[],
    datas=[],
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
