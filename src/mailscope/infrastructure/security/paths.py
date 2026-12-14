"""Safe filename / path handling: no path traversal, no overwrites, no reserved names."""

from __future__ import annotations

import os
import re
from pathlib import Path

from mailscope.domain.exceptions import DestinationError, SecurityLimitExceeded

_WIN_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
DANGEROUS_EXTENSIONS = {
    ".exe", ".com", ".bat", ".cmd", ".scr", ".pif", ".msi", ".msp", ".vbs", ".vbe",
    ".js", ".jse", ".wsf", ".wsh", ".ps1", ".psm1", ".hta", ".cpl", ".jar", ".lnk",
    ".reg", ".dll", ".docm", ".xlsm", ".pptm", ".dotm", ".xlam", ".iso", ".img",
}


def sanitize_filename(name: str | None, default: str = "anexo", max_len: int = 150) -> str:
    name = (name or "").replace("\\", "/").split("/")[-1]
    name = _BAD_CHARS.sub("_", name).strip(" .")
    if not name:
        name = default
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    if stem.upper() in _WIN_RESERVED or name.upper() in _WIN_RESERVED:
        stem = f"_{stem}"
    if len(name) > max_len:
        ext = ext[:20]
        stem = stem[: max_len - len(ext) - 1]
    return f"{stem}.{ext}" if ext else stem


def is_dangerous(filename: str) -> bool:
    return Path(filename).suffix.lower() in DANGEROUS_EXTENSIONS


def safe_join(base: Path, *parts: str) -> Path:
    """Join untrusted relative parts under ``base`` and refuse escapes."""
    base = base.resolve()
    clean = [sanitize_filename(p, default="_") for p in parts if p not in ("", ".", "..")]
    target = base.joinpath(*clean).resolve()
    if os.path.commonpath([str(base), str(target)]) != str(base):
        raise SecurityLimitExceeded(f"Caminho fora do destino: {target}")
    return target


def unique_path(path: Path) -> Path:
    """Return a non-existing path by appending ' (n)' — never overwrite."""
    if not path.exists():
        return path
    stem, suffix, parent = path.stem, path.suffix, path.parent
    for i in range(1, 100_000):
        candidate = parent / f"{stem} ({i}){suffix}"
        if not candidate.exists():
            return candidate
    raise DestinationError("Não foi possível gerar um nome de arquivo único.")


def ensure_writable_dir(path: Path, required_bytes: int = 0) -> Path:
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise DestinationError(f"Não foi possível criar o diretório: {exc}") from exc
    if not os.access(path, os.W_OK):
        raise DestinationError(f"Sem permissão de escrita em {path}")
    if required_bytes:
        import shutil

        if shutil.disk_usage(path).free < required_bytes:
            raise DestinationError("Espaço em disco insuficiente no destino.")
    return path


def write_new_file(path: Path, data: bytes) -> Path:
    """Write exclusively (mode 'xb') to an unused name."""
    path = unique_path(path)
    try:
        with open(path, "xb") as fh:
            fh.write(data)
    except FileExistsError:
        return write_new_file(path, data)
    except OSError as exc:
        raise DestinationError(str(exc)) from exc
    return path
