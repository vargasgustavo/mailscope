"""Opt-in Windows 10 & Windows 11 file association and Default Apps registration.

Registers MailScope cleanly under HKCU (no administrator privileges required):
  1. Distinct per-extension ProgIDs (``MailScope.eml``, ``MailScope.msg``, ...)
     with ``FriendlyTypeName``, ``DefaultIcon``, ``Application`` metadata and
     ``shell\\open\\command``.
  2. ``HKCU\\Software\\Classes\\Applications\\MailScope.exe`` with
     ``FriendlyAppName``, ``DefaultIcon`` and ``SupportedTypes`` so the app
     appears in Windows 10 & Windows 11 "Open with" ("Abrir com").
  3. ``HKCU\\Software\\RegisteredApplications`` +
     ``HKCU\\Software\\MailScope\\Capabilities\\FileAssociations`` so MailScope
     appears in Windows 10 & Windows 11 Default Apps Settings.
  4. ``HKCU\\Software\\Classes\\<ext>\\OpenWithProgids`` and optional Explorer
     context menu entries under ``SystemFileAssociations``.
  5. Calls ``SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)`` so
     Explorer picks up changes immediately without a reboot.

Never modifies protected ``UserChoice`` hashes directly; instead provides
``open_default_apps_settings()`` to jump to the native Windows Settings UI.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "MailScope"
APP_DESC = "Visualizador universal de arquivos de e-mail (EML, MSG, PST, OLM, MBOX, Winmail.dat)"
APP_EXE_NAME = "MailScope.exe"
CAPABILITIES_PATH = r"Software\MailScope\Capabilities"
LEGACY_PROG_ID = "MailScope.EmailFile"


@dataclass(frozen=True, slots=True)
class FormatAssociation:
    ext: str
    prog_id: str
    friendly_type: str


ASSOCIATIONS: tuple[FormatAssociation, ...] = (
    FormatAssociation(".eml", "MailScope.eml", "Mensagem de e-mail EML (MailScope)"),
    FormatAssociation(".msg", "MailScope.msg", "Mensagem do Outlook MSG (MailScope)"),
    FormatAssociation(".pst", "MailScope.pst", "Arquivo de dados do Outlook PST (MailScope)"),
    FormatAssociation(".ost", "MailScope.ost", "Arquivo offline do Outlook OST (MailScope)"),
    FormatAssociation(".olm", "MailScope.olm", "Exportação do Outlook para Mac OLM (MailScope)"),
    FormatAssociation(".mbox", "MailScope.mbox", "Caixa de correio MBOX (MailScope)"),
    FormatAssociation(".dat", "MailScope.tnef", "Anexo encapsulado Winmail.dat / TNEF (MailScope)"),
)
DEFAULT_EXTENSIONS: tuple[str, ...] = tuple(a.ext for a in ASSOCIATIONS)


def is_windows() -> bool:
    return sys.platform == "win32"


def is_windows_11() -> bool:
    if not is_windows():
        return False
    try:
        return sys.getwindowsversion().build >= 22000
    except Exception:  # noqa: BLE001
        return False


def default_apps_settings_uri() -> str:
    """Official Windows Settings URI for Default Apps (Win 11 deep-link / Win 10 page)."""
    if is_windows_11():
        return f"ms-settings:defaultapps?registeredAppUser={APP_NAME}"
    return "ms-settings:defaultapps"


def resolve_launch_target(exe_path: Path | None = None) -> tuple[str, str, str]:
    """Return ``(command, icon_ref, app_key_exe)`` for registry registration.

    Prefers a real ``MailScope.exe`` (frozen binary or built ``dist/MailScope/MailScope.exe``)
    so Windows 10/11 Open With displays "MailScope" with its official icon.
    """
    if exe_path is not None and exe_path.exists():
        p = exe_path.resolve()
        return f'"{p}" "%1"', f'"{p}",0', p.name

    if getattr(sys, "frozen", False):
        p = Path(sys.executable).resolve()
        return f'"{p}" "%1"', f'"{p}",0', p.name

    # Development mode: prefer built MailScope.exe if available next to the repo
    repo_root = Path(__file__).resolve().parents[4]
    built_exe = repo_root / "dist" / "MailScope" / APP_EXE_NAME
    if built_exe.exists():
        p = built_exe.resolve()
        return f'"{p}" "%1"', f'"{p}",0', p.name

    exe = Path(sys.executable).resolve()
    pythonw = exe.with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else exe
    ico = Path(__file__).resolve().parents[2] / "resources" / "icons" / "mailscope.ico"
    icon_ref = f'"{ico.resolve()}"' if ico.exists() else f'"{runner}",0'
    return f'"{runner}" -m mailscope "%1"', icon_ref, APP_EXE_NAME


def current_command(exe_path: Path | None = None) -> str:
    return resolve_launch_target(exe_path)[0]


def notify_shell_assoc_changed() -> None:
    """Tell Windows Explorer to reload file associations and icon caches immediately."""
    if not is_windows():
        return
    try:
        import ctypes

        # SHCNE_ASSOCCHANGED = 0x08000000, SHCNF_IDLIST = 0x0000
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:  # noqa: BLE001
        pass


def open_default_apps_settings() -> bool:
    """Launch Windows 10/11 Default Apps Settings so the user can set MailScope as default."""
    if not is_windows():
        return False
    uri = default_apps_settings_uri()
    try:
        os.startfile(uri)  # noqa: S606 - official Windows Settings URI
        return True
    except OSError:
        if uri != "ms-settings:defaultapps":
            try:
                os.startfile("ms-settings:defaultapps")  # noqa: S606
                return True
            except OSError:
                return False
        return False


def is_registered() -> bool:
    if not is_windows():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\RegisteredApplications") as k:
            val, _ = winreg.QueryValueEx(k, APP_NAME)
            return bool(val)
    except OSError:
        return False


def _set_str(winreg, subkey: str, name: str, value: str) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, subkey) as k:
        winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def _delete_tree(winreg, subkey: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    child = winreg.EnumKey(k, 0)
                except OSError:
                    break
                _delete_tree(winreg, f"{subkey}\\{child}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey)
    except OSError:
        pass


def register_associations(
    extensions: tuple[str, ...] = DEFAULT_EXTENSIONS,
    add_context_menu: bool = True,
    exe_path: Path | None = None,
) -> list[str]:
    """Register MailScope for Windows 10 & Windows 11 Open With and Default Apps (HKCU)."""
    if not is_windows():
        return []
    import winreg

    cmd, icon_ref, app_exe = resolve_launch_target(exe_path)
    want = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    selected = [a for a in ASSOCIATIONS if a.ext in want]
    if not selected:
        return []

    # 1. RegisteredApplications + Capabilities (Windows 10 & 11 Default Apps)
    _set_str(winreg, r"Software\RegisteredApplications", APP_NAME, CAPABILITIES_PATH)
    _set_str(winreg, CAPABILITIES_PATH, "ApplicationName", APP_NAME)
    _set_str(winreg, CAPABILITIES_PATH, "ApplicationDescription", APP_DESC)
    _set_str(winreg, CAPABILITIES_PATH, "ApplicationIcon", icon_ref)

    # 2. Applications\MailScope.exe + SupportedTypes (Windows 10 & 11 "Open with")
    app_key = rf"Software\Classes\Applications\{app_exe}"
    _set_str(winreg, app_key, "FriendlyAppName", APP_NAME)
    _set_str(winreg, rf"{app_key}\DefaultIcon", "", icon_ref)
    _set_str(winreg, rf"{app_key}\shell\open", "FriendlyAppName", APP_NAME)
    _set_str(winreg, rf"{app_key}\shell\open", "Icon", icon_ref)
    _set_str(winreg, rf"{app_key}\shell\open\command", "", cmd)

    applied: list[str] = []
    for assoc in selected:
        # 3. Per-extension ProgID
        pid_key = rf"Software\Classes\{assoc.prog_id}"
        _set_str(winreg, pid_key, "", assoc.friendly_type)
        _set_str(winreg, pid_key, "FriendlyTypeName", assoc.friendly_type)
        _set_str(winreg, rf"{pid_key}\DefaultIcon", "", icon_ref)
        _set_str(winreg, rf"{pid_key}\Application", "ApplicationName", APP_NAME)
        _set_str(winreg, rf"{pid_key}\Application", "ApplicationDescription", APP_DESC)
        _set_str(winreg, rf"{pid_key}\Application", "ApplicationIcon", icon_ref)
        _set_str(winreg, rf"{pid_key}\shell\open", "", "Abrir com MailScope")
        _set_str(winreg, rf"{pid_key}\shell\open", "Icon", icon_ref)
        _set_str(winreg, rf"{pid_key}\shell\open\command", "", cmd)

        # 4. Capabilities\FileAssociations + OpenWithProgids + SupportedTypes
        _set_str(winreg, rf"{CAPABILITIES_PATH}\FileAssociations", assoc.ext, assoc.prog_id)
        _set_str(winreg, rf"Software\Classes\{assoc.ext}\OpenWithProgids", assoc.prog_id, "")
        _set_str(winreg, rf"{app_key}\SupportedTypes", assoc.ext, "")

        # 5. Optional Explorer context menu
        if add_context_menu:
            ctx_key = rf"Software\Classes\SystemFileAssociations\{assoc.ext}\shell\MailScope"
            _set_str(winreg, ctx_key, "", "Abrir com MailScope")
            _set_str(winreg, ctx_key, "Icon", icon_ref)
            _set_str(winreg, rf"{ctx_key}\command", "", cmd)
        applied.append(assoc.ext)

    notify_shell_assoc_changed()
    return applied


def unregister_associations(extensions: tuple[str, ...] = DEFAULT_EXTENSIONS) -> list[str]:
    """Remove all MailScope HKCU associations cleanly and notify Explorer."""
    if not is_windows():
        return []
    import winreg

    want = {e.lower() if e.startswith(".") else f".{e.lower()}" for e in extensions}
    removed: list[str] = []

    for assoc in ASSOCIATIONS:
        if assoc.ext not in want:
            continue
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                rf"Software\Classes\{assoc.ext}\OpenWithProgids",
                0,
                winreg.KEY_SET_VALUE,
            ) as k:
                for pid in (assoc.prog_id, LEGACY_PROG_ID):
                    try:
                        winreg.DeleteValue(k, pid)
                    except OSError:
                        pass
            removed.append(assoc.ext)
        except OSError:
            pass
        _delete_tree(winreg, rf"Software\Classes\SystemFileAssociations\{assoc.ext}\shell\MailScope")
        _delete_tree(winreg, rf"Software\Classes\{assoc.prog_id}")

    _delete_tree(winreg, rf"Software\Classes\{LEGACY_PROG_ID}")
    _delete_tree(winreg, rf"Software\Classes\Applications\{APP_EXE_NAME}")
    _delete_tree(winreg, r"Software\MailScope")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\RegisteredApplications", 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP_NAME)
    except OSError:
        pass

    notify_shell_assoc_changed()
    return removed
