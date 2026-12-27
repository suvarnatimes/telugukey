# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

ROOT_DIR = Path(SPECPATH).resolve().parent

a = Analysis(
    [str(ROOT_DIR / "windows" / "telugu_keyboard_win.py")],
    pathex=[str(ROOT_DIR)],
    binaries=[],
    datas=[
        (str(ROOT_DIR / "core"), "core"),
        (str(ROOT_DIR / "assets"), "assets"),
    ],
    hiddenimports=["core.trie", "core.voice_typing"],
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
    name="TeluguDualKeyboard",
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
    icon=str(ROOT_DIR / "assets" / "icons" / "app.ico"),
)
