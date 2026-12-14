"""Crash-resilient subprocess pre-flight probe for PST/OST files (libpff alpha).

Because ``libpff`` is native C code in alpha stage, a severely malformed PST file
could trigger an access violation (segfault) and terminate the host process.
Running a quick read-only probe in a child process before opening the file in the
GUI process isolates native crashes and timeouts cleanly.

Note: Subprocess isolation protects stability, but does not by itself constitute
an OS security sandbox.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from mailscope.domain.exceptions import CorruptedFileError, DependencyMissingError, ProtectedFileError

# Configurable flag toggled from Settings (default True).
ENABLED = True


def _probe_command(path: Path) -> list[str]:
    if getattr(sys, "frozen", False):
        return [sys.executable, "--pst-probe", str(path)]
    return [sys.executable, "-m", "mailscope.infrastructure.parsers.pst_guard", str(path)]


def probe_pst_isolated(path: Path, timeout: float = 15.0) -> None:
    """Validate that libpff can open ``path`` and read its root folder without crashing."""
    if not ENABLED:
        return
    kwargs: dict = {"capture_output": True, "text": True, "timeout": timeout}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(_probe_command(path), **kwargs)
    except subprocess.TimeoutExpired as exc:
        raise CorruptedFileError(
            "Tempo limite excedido ao validar a estrutura do arquivo PST/OST."
        ) from exc
    except OSError as exc:
        raise CorruptedFileError(f"Falha ao iniciar validação isolada do PST/OST: {exc}") from exc

    if proc.returncode == 0:
        return
    if proc.returncode == 3:
        raise DependencyMissingError("libpff-python")
    if proc.returncode == 2:
        detail = proc.stderr.strip() or proc.stdout.strip()
        try:
            payload = json.loads(detail.splitlines()[-1])
            msg = str(payload.get("error", detail))
        except Exception:  # noqa: BLE001
            msg = detail or "Arquivo PST/OST inválido."
        low = msg.lower()
        if "encrypt" in low or "password" in low or "protect" in low:
            raise ProtectedFileError(msg)
        raise CorruptedFileError(f"Não foi possível abrir o PST/OST: {msg}")

    raise CorruptedFileError(
        f"O leitor nativo (libpff) encerrou de forma inesperada (código {proc.returncode}); "
        "o arquivo pode estar severamente corrompido e a interface foi protegida contra travamento."
    )


def run_probe_cli(path_str: str) -> int:
    """Entry point executed inside the isolated child process."""
    try:
        import pypff
    except ImportError:
        return 3
    f = pypff.file()
    try:
        f.open(path_str, "r")
        root = f.get_root_folder()
        if root is not None:
            _ = root.number_of_sub_folders
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    finally:
        try:
            f.close()
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(2)
    raise SystemExit(run_probe_cli(sys.argv[1]))
