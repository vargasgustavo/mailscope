"""Tests for Windows 10/11 file association registration and Single-Instance IPC."""

from __future__ import annotations

import uuid
from pathlib import Path
from types import SimpleNamespace

from mailscope.infrastructure.filesystem import single_instance, windows_assoc


def test_normalize_cli_paths():
    args = [
        "--temp",
        r"C:\Users\demo\Aviso.msg",
        '"C:\\Users\\demo\\com espaco.eml"',
        "file:///C:/Users/demo/anexo%201.msg",
        "file://servidor/pasta/backup.pst",
    ]
    paths = single_instance.normalize_cli_paths(args)
    assert paths == [
        Path(r"C:\Users\demo\Aviso.msg"),
        Path(r"C:\Users\demo\com espaco.eml"),
        Path("C:/Users/demo/anexo 1.msg"),
        Path("//servidor/pasta/backup.pst"),
    ]


def test_single_instance_ipc_roundtrip(qtbot, tmp_path):
    name = f"MailScope-Test-{uuid.uuid4().hex[:10]}"
    srv = single_instance.SingleInstanceServer(server_name=name)
    assert srv.start() is True
    received: list[list[Path]] = []
    srv.pathsReceived.connect(received.append)

    f1 = tmp_path / "anexo externo.msg"
    f2 = tmp_path / "relatorio.eml"
    assert single_instance.send_to_running([f1, f2], server_name=name) is True
    qtbot.waitUntil(lambda: len(received) == 1, timeout=3000)
    assert received[0] == [f1, f2]
    srv.close()

    # After closing, send_to_running returns False cleanly
    assert single_instance.send_to_running([f1], server_name=name) is False


def test_default_apps_uri_windows_10_and_11(monkeypatch):
    monkeypatch.setattr(windows_assoc, "is_windows", lambda: True)
    monkeypatch.setattr(windows_assoc.sys, "getwindowsversion", lambda: SimpleNamespace(build=22631), raising=False)
    assert windows_assoc.default_apps_settings_uri() == "ms-settings:defaultapps?registeredAppUser=MailScope"

    monkeypatch.setattr(windows_assoc.sys, "getwindowsversion", lambda: SimpleNamespace(build=19045), raising=False)
    assert windows_assoc.default_apps_settings_uri() == "ms-settings:defaultapps"


def test_register_and_unregister_associations_mocked_registry(monkeypatch, tmp_path):
    store: dict[str, dict[str, str]] = {}

    class _Key:
        def __init__(self, path: str):
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    class _FakeWinreg:
        HKEY_CURRENT_USER = 1
        REG_SZ = 1
        KEY_SET_VALUE = 2
        KEY_ALL_ACCESS = 3

        def CreateKey(self, _root, subkey):  # noqa: N802
            parts = subkey.split("\\")
            for i in range(1, len(parts) + 1):
                store.setdefault("\\".join(parts[:i]), {})
            return _Key(subkey)

        def OpenKey(self, _root, subkey, _res=0, _access=0):  # noqa: N802
            if subkey not in store:
                raise OSError(subkey)
            return _Key(subkey)

        def SetValueEx(self, key, name, _res, _type, value):  # noqa: N802
            store.setdefault(key.path, {})[name] = value

        def QueryValueEx(self, key, name):  # noqa: N802
            if name not in store.get(key.path, {}):
                raise OSError(name)
            return store[key.path][name], self.REG_SZ

        def DeleteValue(self, key, name):  # noqa: N802
            if name not in store.get(key.path, {}):
                raise OSError(name)
            del store[key.path][name]

        def EnumKey(self, key, idx):  # noqa: N802
            prefix = key.path + "\\"
            children = sorted({k[len(prefix):].split("\\", 1)[0] for k in store if k.startswith(prefix)})
            if idx >= len(children):
                raise OSError("end")
            return children[idx]

        def DeleteKey(self, _root, subkey):  # noqa: N802
            if subkey not in store:
                raise OSError(subkey)
            del store[subkey]

    fake_exe = tmp_path / "MailScope.exe"
    fake_exe.write_bytes(b"MZ")
    notified = []
    monkeypatch.setattr(windows_assoc, "is_windows", lambda: True)
    monkeypatch.setattr(windows_assoc, "notify_shell_assoc_changed", lambda: notified.append(1))
    monkeypatch.setitem(__import__("sys").modules, "winreg", _FakeWinreg())

    applied = windows_assoc.register_associations((".eml", ".msg"), add_context_menu=True, exe_path=fake_exe)
    assert applied == [".eml", ".msg"]
    assert notified == [1]
    assert windows_assoc.is_registered() is True

    # Verify Windows 10 & 11 required registry structure
    assert store[r"Software\RegisteredApplications"]["MailScope"] == r"Software\MailScope\Capabilities"
    assert store[r"Software\MailScope\Capabilities\FileAssociations"][".msg"] == "MailScope.msg"
    assert store[r"Software\Classes\Applications\MailScope.exe"]["FriendlyAppName"] == "MailScope"
    assert ".msg" in store[r"Software\Classes\Applications\MailScope.exe\SupportedTypes"]
    assert "MailScope.msg" in store[r"Software\Classes\.msg\OpenWithProgids"]
    assert store[r"Software\Classes\MailScope.msg\shell\open\command"][""] == f'"{fake_exe.resolve()}" "%1"'
    assert store[r"Software\Classes\SystemFileAssociations\.msg\shell\MailScope\command"][""] == f'"{fake_exe.resolve()}" "%1"'

    # Unregister removes cleanly and notifies Explorer again
    removed = windows_assoc.unregister_associations((".eml", ".msg"))
    assert removed == [".eml", ".msg"]
    assert notified == [1, 1]
    assert windows_assoc.is_registered() is False
    assert r"Software\Classes\MailScope.msg" not in store
    assert r"Software\Classes\Applications\MailScope.exe" not in store
