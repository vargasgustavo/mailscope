"""Opt-in Windows file association and context menu helpers (HKCU only, no admin required).

Never called automatically: only invoked when the user explicitly clicks a button
in Settings or runs the installer. Every change is reversible.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROG_ID = "MailScope.EmailFile"
DEFAULT_EXTENSIONS = (".eml", ".msg", ".pst", ".olm", ".mbox")


def is_windows() -> bool:
    return sys.platform == "win32"


def current_command() -> str:
    """Command line used by Windows Explorer to open a file with MailScope."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" "%1"'
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else exe
    return f'"{runner}" -m mailscope "%1"'


def register_associations(extensions: tuple[str, ...] = DEFAULT_EXTENSIONS, add_context_menu: bool = True) -> list[str]:
    """Register HKCU ProgID, OpenWithProgids and optional context menu entry."""
    if not is_windows():
        return []
    import winreg

    cmd = current_command()
    applied: list[str] = []
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Arquivo de e-mail (MailScope)")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{PROG_ID}\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
    for ext in extensions:
        ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}\OpenWithProgids") as k:
            winreg.SetValueEx(k, PROG_ID, 0, winreg.REG_NONE, b"")
        if add_context_menu:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\SystemFileAssociations\{ext}\shell\MailScope") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "Abrir com MailScope")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\SystemFileAssociations\{ext}\shell\MailScope\command") as k:
                winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)
        applied.append(ext)
    return applied


def unregister_associations(extensions: tuple[str, ...] = DEFAULT_EXTENSIONS) -> list[str]:
    """Remove MailScope HKCU entries cleanly."""
    if not is_windows():
        return []
    import winreg

    removed: list[str] = []
    for ext in extensions:
        ext = ext.lower() if ext.startswith(".") else f".{ext.lower()}"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{ext}\OpenWithProgids", 0, winreg.KEY_SET_VALUE) as k:
                winreg.DeleteValue(k, PROG_ID)
            removed.append(ext)
        except OSError:
            pass
        for sub in (rf"Software\Classes\SystemFileAssociations\{ext}\shell\MailScope\command",
                    rf"Software\Classes\SystemFileAssociations\{ext}\shell\MailScope"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except OSError:
                pass
    for sub in (rf"Software\Classes\{PROG_ID}\shell\open\command",
                rf"Software\Classes\{PROG_ID}\shell\open",
                rf"Software\Classes\{PROG_ID}\shell",
                rf"Software\Classes\{PROG_ID}"):
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
        except OSError:
            pass
    return removed
