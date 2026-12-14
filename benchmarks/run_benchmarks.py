"""Reproducible local performance benchmark suite (section 24, Phase 16).

Measures:
  1. Application startup time & idle RSS memory (PySide6 offscreen)
  2. Small EML / TNEF / OLM / MBOX parsing latency
  3. 100,000-message SQLite + FTS5 indexing throughput & search latencies
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from tests.conftest import make_eml, make_olm, make_tnef  # noqa: E402

from mailscope.application.search import parse_query  # noqa: E402
from mailscope.application.services import Library  # noqa: E402
from mailscope.domain.models import EmailAddress, EmailMessage, SourceFormat, SourceInfo  # noqa: E402
from mailscope.infrastructure.parsers.registry import open_source  # noqa: E402


def rss_mb(pid: int | None = None) -> float:
    """Read process WorkingSetSize in MB on Windows via ctypes (no extra dep)."""
    import ctypes
    from ctypes import wintypes

    class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    k32 = ctypes.windll.kernel32
    psapi = ctypes.windll.psapi
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
    h = k32.GetCurrentProcess() if pid is None else k32.OpenProcess(0x0400 | 0x0010, False, pid)
    pmc = PROCESS_MEMORY_COUNTERS()
    pmc.cb = ctypes.sizeof(pmc)
    psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
    return round(pmc.WorkingSetSize / (1024 * 1024), 2)


def bench_startup() -> dict:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    code = """
import ctypes, tempfile, time
from ctypes import wintypes
from pathlib import Path
t0 = time.perf_counter()
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication
from mailscope.application.services import Library
from mailscope.presentation.windows.main_window import MainWindow
app = QApplication([])
td = tempfile.mkdtemp()
QSettings.setDefaultFormat(QSettings.IniFormat)
QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, td)
lib = Library(db_path=Path(td) / 'b.db')
w = MainWindow(lib)
w.show()
app.processEvents()
dt = (time.perf_counter() - t0) * 1000
class PMC(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('pf', wintypes.DWORD), ('pws', ctypes.c_size_t),
                ('ws', ctypes.c_size_t), ('a', ctypes.c_size_t), ('b', ctypes.c_size_t),
                ('c', ctypes.c_size_t), ('d', ctypes.c_size_t), ('e', ctypes.c_size_t), ('f', ctypes.c_size_t)]
k32 = ctypes.windll.kernel32
psapi = ctypes.windll.psapi
k32.GetCurrentProcess.restype = wintypes.HANDLE
psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
p = PMC()
p.cb = ctypes.sizeof(p)
psapi.GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(p), p.cb)
print(f'{dt:.1f},{p.ws/(1024*1024):.1f}')
w.close()
lib.close()
"""
    t0 = time.perf_counter()
    out = subprocess.check_output([sys.executable, "-c", code], env=env, text=True).strip().splitlines()[-1]
    wall_ms = (time.perf_counter() - t0) * 1000
    inner_ms, mem_mb = (float(x) for x in out.split(","))
    return {"startup_wall_ms": round(wall_ms, 1), "startup_inner_ms": inner_ms, "idle_rss_mb": mem_mb}


def bench_parsers(tmp: Path) -> dict:
    eml = tmp / "sample.eml"
    eml.write_bytes(make_eml(with_tnef=True))
    tnef = tmp / "winmail.dat"
    tnef.write_bytes(make_tnef([("a.txt", b"hello" * 200)]))
    olm = make_olm(tmp / "sample.olm", n=25)
    res = {}
    for name, path in (("eml_small", eml), ("tnef_small", tnef), ("olm_25msgs", olm)):
        times = []
        for _ in range(5):
            t0 = time.perf_counter()
            r, _ = open_source(path)
            msgs = list(r.iter_messages())
            r.close()
            times.append((time.perf_counter() - t0) * 1000)
        res[name] = {"messages": len(msgs), "median_ms": round(sorted(times)[2], 2)}
    return res


def bench_100k(tmp: Path) -> dict:
    lib = Library(db_path=tmp / "bench100k.db")
    sid = lib.db.upsert_source(SourceInfo("synthetic://100k", SourceFormat.MBOX, "bench100k", 0, 0))
    base = datetime(2020, 1, 1, tzinfo=UTC)
    words = ["contrato", "fatura", "reunião", "projeto", "relatório", "orçamento", "viagem", "suporte"]
    t0 = time.perf_counter()
    batch = []
    for i in range(100_000):
        batch.append(EmailMessage(
            SourceFormat.MBOX, source_ref=str(i), folder_path=f"Pasta{i % 20}",
            subject=f"{words[i % 8]} {i}",
            sender=EmailAddress(f"User {i % 500}", f"u{i % 500}@example.com"),
            to=[EmailAddress("", "dest@example.com")],
            date_sent=base + timedelta(minutes=i),
            body_text=f"texto da mensagem {i} sobre {words[(i * 7) % 8]} e {words[(i * 3) % 8]}",
        ))
        if len(batch) == 5000:
            lib.db.insert_batch(sid, batch)
            batch.clear()
    lib.db.insert_batch(sid, batch)
    idx_s = time.perf_counter() - t0
    queries = {}
    for q in ("orcamento", "from:u42@example.com", "fatura after:2020-02-01", "subject:viagem", "projeto -from:u1@example.com"):
        w, p = parse_query(q).sql()
        t1 = time.perf_counter()
        n = lib.db.count_messages(w, p)
        lib.db.query_messages(w, p, limit=400)
        queries[q] = {"hits": n, "ms": round((time.perf_counter() - t1) * 1000, 1)}
    mem = rss_mb()
    db_mb = round((tmp / "bench100k.db").stat().st_size / (1024 * 1024), 2)
    lib.close()
    return {"index_100k_sec": round(idx_s, 2), "msgs_per_sec": round(100_000 / idx_s),
            "db_size_mb": db_mb, "rss_after_100k_mb": mem, "queries": queries}


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        report = {
            "python": sys.version.split()[0],
            "startup": bench_startup(),
            "parsers": bench_parsers(tmp),
            "scale_100k": bench_100k(tmp),
        }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
