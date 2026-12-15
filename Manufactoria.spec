# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['impl/python/main.py'],
    pathex=['impl/python'],
    binaries=[('C:/ProgramData/anaconda3/Library/bin/ffi.dll', '.'), ('C:/ProgramData/anaconda3/Library/bin/ffi-8.dll', '.'), ('C:/ProgramData/anaconda3/zlib.dll', '.')],
    datas=[('core/assets', 'core/assets'), ('core/pack', 'core/pack'), ('core/data', 'core/data')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tkinter', 'unittest', 'pdb', 'PIL', 'numpy'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Manufactoria',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['packaging/manufactoria.ico'],
)
