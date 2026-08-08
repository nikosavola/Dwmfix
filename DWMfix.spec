# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for DWMfix.
#
# Builds a single-file, windowed (no console) DWMfix.exe with cookielogo.png
# bundled as a data file, matching the flat-layout expectation of
# install_update() in DWMfix.py.
#
# Build with: pyinstaller DWMfix.spec

a = Analysis(
    ['DWMfix.py'],
    pathex=[],
    binaries=[],
    datas=[('cookielogo.png', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DWMfix',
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
)
