# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the macOS .app bundle."""

import re
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
_game_src = (ROOT / "impl" / "python" / "manufactoria" / "game.py").read_text(encoding="utf-8")
_m = re.search(r'PORT_VERSION\s*=\s*["\']([^"\']+)', _game_src)
VERSION = _m.group(1) if _m else "0.0.0"


a = Analysis(
    [str(ROOT / "impl" / "python" / "main.py")],
    pathex=[str(ROOT / "impl" / "python")],
    binaries=[],
    datas=[
        (str(ROOT / "core" / "assets"), "core/assets"),
        (str(ROOT / "core" / "pack"), "core/pack"),
        (str(ROOT / "core" / "data"), "core/data"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "unittest", "pdb", "PIL", "numpy"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Manufactoria",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Manufactoria",
)

app = BUNDLE(
    coll,
    name="Manufactoria.app",
    icon=str(ROOT / "packaging" / "manufactoria.icns"),
    bundle_identifier="com.engic.manufactoria",
    version=VERSION,
    info_plist={
        "CFBundleDisplayName": "Manufactoria",
        "CFBundleShortVersionString": VERSION,
        "CFBundleVersion": VERSION,
        "NSHighResolutionCapable": True,
    },
)