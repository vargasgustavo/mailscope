# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for MailScope (Windows 11 onedir bundle)."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

root = Path(SPECPATH).parent
src = root / "src"

binaries = []
binaries += collect_dynamic_libs("pypff")

datas = [
    (str(root / "LICENSE"), "."),
    (str(root / "THIRD_PARTY_NOTICES.md"), "."),
    (str(root / "README.md"), "."),
    (str(src / "mailscope" / "resources" / "icons" / "mailscope.ico"), "mailscope/resources/icons"),
]
datas += collect_data_files("extract_msg")
datas += collect_data_files("RTFDE")
datas += collect_data_files("tzdata")

hiddenimports = (
    collect_submodules("extract_msg")
    + collect_submodules("tnefparse")
    + ["pypff", "defusedxml.ElementTree", "olefile", "compressed_rtf"]
)

a = Analysis(
    [str(src / "mailscope" / "main.py")],
    pathex=[str(src)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["PySide6.QtWebEngine", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml", "PySide6.QtQuick"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MailScope",
    icon=str(src / "mailscope" / "resources" / "icons" / "mailscope.ico"),
    version=str(root / "installer" / "version_info.txt"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MailScope",
)
