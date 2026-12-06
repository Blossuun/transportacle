"""변환·특징·학습 스크립트의 실행 기록. logs/runs/날짜.jsonl (수집기 로그와 같은 형식).

    from runlog import run
    with run("features", window="val") as log:
        ...
        log.note(rows=n)          # 행 수 등 결과 요약을 finished 줄에 붙인다

started 뒤에 finished, interrupted, crashed 중 하나가 남는다. finished에는 걸린 초와 최대 메모리(MB)가 있다.
최대 메모리는 프로세스 전체 기준이라 DuckDB·LightGBM이 쓴 메모리도 들어간다.
"""
import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))


def peak_memory_mb():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

        c = Counters()
        c.cb = ctypes.sizeof(c)
        psapi = ctypes.WinDLL("psapi")
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(c), c.cb):
            return round(c.PeakWorkingSetSize / 2**20)
        return None
    import resource
    return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)  # Linux는 KB


def _commit():
    """커밋 해시. 커밋하지 않은 변경이 있으면 뒤에 +dirty."""
    try:
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=5).stdout.strip()
        head = git("rev-parse", "--short", "HEAD")
        return head + ("+dirty" if git("status", "--porcelain", "--untracked-files=no") else "") if head else None
    except Exception:
        return None


def _write(entry):
    now = datetime.now(KST)
    folder = ROOT / "logs" / "runs"
    folder.mkdir(parents=True, exist_ok=True)
    line = {"at": now.isoformat(timespec="milliseconds"), "pid": os.getpid(), **entry}
    with open(folder / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False, default=str) + "\n")


class _Run:
    def __init__(self, run_id):
        self.notes = {}
        self.run_id = run_id

    def note(self, **values):
        self.notes.update(values)


_current = None


def fingerprint(*paths):
    """입력 파일 크기·수정 시각(큰 parquet를 해시하지 않고 바뀜만 알아본다)."""
    out = {}
    for p in map(Path, paths):
        files = sorted(p.parent.glob(p.name)) if any(ch in p.name for ch in "*?") else [p]
        for f in files:
            if f.exists():
                st = f.stat()
                out[str(f.relative_to(ROOT) if f.is_relative_to(ROOT) else f)] = {
                    "bytes": st.st_size, "mtime": datetime.fromtimestamp(st.st_mtime, KST).isoformat(timespec="seconds")}
    return out


def save_result(path, obj, inputs=()):
    """결과 json을 path에 쓰고 path.parent/runs/<이름>_<실행 ID>.json에도 남긴다(덮어써도 이전 결과가 남음).
    inputs: 입력 파일 경로. 크기·수정 시각을 결과와 실행 로그에 함께 남긴다."""
    path = Path(path)
    run_id = _current.run_id if _current else datetime.now(KST).strftime("%Y%m%dT%H%M%S")
    obj = {"run": {"id": run_id, "commit": _commit(), "argv": sys.argv[1:], "inputs": fingerprint(*inputs)}, **obj}
    text = json.dumps(obj, ensure_ascii=False, indent=1, default=str)
    path.write_text(text, encoding="utf-8")
    archive = path.parent / "runs" / f"{path.stem}_{run_id}.json"
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_text(text, encoding="utf-8")
    if _current:
        _current.note(result=str(archive.relative_to(ROOT) if archive.is_relative_to(ROOT) else archive))
    return archive


@contextmanager
def run(job, **params):
    """job: 스크립트 이름. params: 기간·창 등 실행 조건."""
    base = {"job": job, "params": params}
    global _current
    t0, r = time.time(), _Run(datetime.now(KST).strftime("%Y%m%dT%H%M%S"))
    base["run_id"] = r.run_id
    _current = r
    _write({"event": "started", **base, "argv": sys.argv[1:], "commit": _commit()})
    try:
        yield r
    except KeyboardInterrupt:
        _write({"event": "interrupted", **base, "seconds": round(time.time() - t0), "peak_mb": peak_memory_mb(), **r.notes})
        raise
    except BaseException as e:
        _write({"event": "crashed", **base, "seconds": round(time.time() - t0), "peak_mb": peak_memory_mb(),
                "error": f"{type(e).__name__}: {e}"[:500], **r.notes})
        raise
    _write({"event": "finished", **base, "seconds": round(time.time() - t0), "peak_mb": peak_memory_mb(), **r.notes})
