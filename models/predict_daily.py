"""버킷 원본 하루 처리: 가져오기 → 매니페스트 → 날씨 갱신(보호) → 달력 확인 → 예측 기록 (TASKS S-2, 설계 docs/design/0007).

    uv run --group model models/predict_daily.py [--date YYYY-MM-DD ...] [--no-pull] [--no-weather] [--redo]

- 가져오기: `gcloud storage rsync`로 gs://transportacle-raw-1/raw → data/lake/raw/live_vm (사용자 계정 로그인 필요).
- 날씨: fetch_history.py weather --end <어제>를 부르되, 수원(119) 연도 파일을 사본으로 보관하고 새 파일과 대조한다.
  대조가 실패하면 사본으로 되돌리고 종료 코드 1. 예측은 하지 않는다.
- 기록: serve_predict.record()가 응답마다 편 행을 만들고 data/lake/gold/prediction_m2/service_date=YYYY-MM-DD/에 저장한다.
  summary.json이 마지막에 써지며, 처리 여부 판정은 이 파일만 본다.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import feature_rules as fr  # noqa: E402
import serve_predict as sp  # noqa: E402
import trip_logic as tl  # noqa: E402
from runlog import KST, run, save_result  # noqa: E402

BUCKET = "gs://transportacle-raw-1/raw"
LIVE = ROOT / "data/lake/raw/live_vm"
MANIFEST = ROOT / "data/lake/manifest.jsonl"
GOLD = ROOT / "data/lake/gold/prediction_m2"
BACKUP_ROOT = ROOT / "data/lake/work/weather_backup"
FETCH = ROOT / "collector/fetch_history.py"
MODEL_FILE = sp.MODEL_DIR / "model.txt"


def fail(msg):
    print(f"중단: {msg}", file=sys.stderr, flush=True)
    raise SystemExit(1)


def rel(path):
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def pull():
    """버킷 → live_vm. gcloud가 없거나 실패하면 종료 코드 1."""
    gcloud = shutil.which("gcloud")
    if gcloud is None:
        fail("gcloud CLI가 없다. 설치 후 `gcloud auth login`, 또는 --no-pull로 받은 파일만 쓴다")
    LIVE.mkdir(parents=True, exist_ok=True)
    rc = subprocess.run([gcloud, "storage", "rsync", BUCKET, LIVE.as_posix()]).returncode
    if rc != 0:
        fail(f"gcloud storage rsync 종료 코드 {rc}")


def live_dates():
    out = []
    for p in sorted(LIVE.glob("*.jsonl")):
        try:
            out.append(date.fromisoformat(p.stem))
        except ValueError:
            continue
    return out


def add_manifest(paths):
    """받은 파일마다 (경로, sha256) 짝이 없으면 한 줄 추가. 키는 fetch_history.record와 같다."""
    have = set()
    if MANIFEST.exists():
        for line in MANIFEST.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            have.add((e.get("path"), e.get("sha256")))
    added = 0
    for p in paths:
        name, digest = rel(p), sha256(p)
        if (name, digest) in have:
            continue
        entry = {"path": name, "bytes": p.stat().st_size, "sha256": digest,
                 "source": f"gs://transportacle-raw-1/raw/{p.name}",
                 "fetched_at": datetime.now(KST).isoformat(timespec="seconds")}
        with open(MANIFEST, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        added += 1
    return added


# ---- 날씨 보호: 사본 → 호출 → 대조 → (실패 시) 복원 ----
def snapshot(live, backup):
    backup.mkdir(parents=True, exist_ok=True)
    for f in sorted(live.glob("*.json")):
        shutil.copy2(f, backup / f.name)
    return backup


def compare(backup, live):
    """사본의 각 연도 파일을 새 파일과 대조한다. 사본의 tm이 모두 있고 rn·ta·dsnw 원문 값이 같아야 통과.
    반환: (문제 목록, 연도별 수치)."""
    problems, info = [], {}
    for old in sorted(backup.glob("*.json")):
        new = live / old.name
        if not new.exists():
            problems.append(f"{old.name} 없음")
            continue
        try:
            old_rows = json.loads(old.read_text(encoding="utf-8"))["rows"]
            new_rows = json.loads(new.read_text(encoding="utf-8"))["rows"]
        except (ValueError, KeyError) as e:
            problems.append(f"{old.name} 읽기 실패: {type(e).__name__} {e}")
            continue
        new_by = {r["tm"]: r for r in new_rows}
        keys = lambda r: (r.get("rn"), r.get("ta"), r.get("dsnw"))  # noqa: E731
        missing = sum(r["tm"] not in new_by for r in old_rows)
        changed = sum(r["tm"] in new_by and keys(new_by[r["tm"]]) != keys(r) for r in old_rows)
        info[old.name] = {"기존 행 수": len(old_rows), "새 파일 행 수": len(new_rows),
                          "없어진 tm": missing, "값 다른 행": changed}
        if missing or changed:
            problems.append(f"{old.name}: 없어진 tm {missing}, 값 다른 행 {changed}")
    return problems, info


def restore(backup, live):
    """사본으로 되돌린다. 사본에 없던 새 연도 파일은 지운다."""
    for f in live.glob("*.json"):
        if not (backup / f.name).exists():
            f.unlink()
    for f in backup.glob("*.json"):
        shutil.copy2(f, live / f.name)


def weather_step(end, run_id, backup_root=BACKUP_ROOT, live=None, fetch=FETCH):
    live = live or fr.WEATHER
    backup = snapshot(live, backup_root / run_id)
    rc = subprocess.run([sys.executable, fetch.as_posix(), "weather", "--end", end.isoformat()], cwd=ROOT).returncode
    problems, info = compare(backup, live)
    if rc != 0:
        problems.insert(0, f"fetch_history 종료 코드 {rc}")
    if problems:
        restore(backup, live)
        print("날씨 대조 실패, 사본으로 복원했다:", *problems, sep="\n  ", flush=True)
        fail("날씨 갱신 실패(예측하지 않음)")
    return {"사본": rel(backup), "연도별": info}


# ---- 날짜 처리 ----
def summary_path(d, out_root):
    return out_root / f"service_date={d.isoformat()}" / "summary.json"


def pending(dates, out_root, redo):
    """처리할 날짜와 건너뛴 날짜. summary.json이 있으면 처리 끝으로 본다(--redo면 다시)."""
    todo, skipped = [], []
    for d in dates:
        if summary_path(d, out_root).exists() and not redo:
            skipped.append(d)
        else:
            todo.append(d)
    return todo, skipped


def calendar_days():
    rows = duckdb.sql(f"SELECT date FROM read_parquet('{sp.CALENDAR}')").fetchall()
    return {r[0] for r in rows}


def process(d, raw, out_root, bundle, weather_info):
    lines, quality = tl.drop_duplicate_polls(raw.read_text(encoding="utf-8").splitlines())  # 원본은 그대로(S-4a)
    df, summ = sp.record(lines, bundle, d)
    out = out_root / f"service_date={d.isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    summary = out / "summary.json"
    if summary.exists():
        summary.unlink()  # 다시 처리할 때: 행 파일을 바꾸는 동안 처리 끝으로 남지 않게
    tmp = out / "rows.parquet.tmp"
    df.to_parquet(tmp, index=False)
    os.replace(tmp, out / "rows.parquet")
    result = {"service_date": d.isoformat(), "raw_file": rel(raw),
              "raw_sha256": sha256(raw), "model_sha256": sha256(MODEL_FILE), "원본 품질": quality, **summ, "날씨 갱신": weather_info}
    save_result(summary, result, inputs=[raw, MODEL_FILE])
    print(f"{d} 버스 응답 {summ['버스 응답 수']}, 기록 응답 {summ['기록 응답 수']}, "
          f"확률 행 있는 응답 {summ['확률 행 있는 응답 수']}, 행 {summ['행 수']}, 확률 행 {summ['확률 행 수']}, "
          f"편 {summ['편 수']}, 날씨 결측 {summ['날씨 결측 행 수']}, 달력 제외 {summ['달력 제외 행 수']}", flush=True)
    return result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", action="append", type=date.fromisoformat, default=[], help="처리할 날짜(여러 번 줄 수 있음)")
    ap.add_argument("--no-pull", action="store_true", help="버킷에서 받지 않고 live_vm에 있는 파일만 쓴다")
    ap.add_argument("--no-weather", action="store_true", help="날씨 갱신을 건너뛴다(결측은 기록에 남음)")
    ap.add_argument("--redo", action="store_true", help="이미 처리한 날짜도 다시 처리한다")
    a = ap.parse_args()

    now = datetime.now(KST)
    yesterday = now.date() - timedelta(days=1)
    if not a.no_pull:
        pull()
    days = live_dates()
    added = add_manifest([LIVE / f"{d.isoformat()}.jsonl" for d in days])
    print(f"매니페스트 추가 {added}줄", flush=True)

    weather_info = {"건너뜀": True} if a.no_weather else weather_step(yesterday, now.strftime("%Y%m%dT%H%M%S"))
    dates = a.date or [d for d in days if d <= yesterday]
    todo, skipped = pending(dates, GOLD, a.redo)
    for d in skipped:
        print(f"{d} 건너뜀(이미 처리됨: summary.json 있음)", flush=True)
    if not todo:
        print("처리할 날짜 없음", flush=True)
        return

    cal = calendar_days()
    no_cal = [d.isoformat() for d in todo if d not in cal]
    if no_cal:
        fail(f"calendar_day END 확장 필요: 달력 행 없음 {no_cal}")
    for d in todo:
        if not (LIVE / f"{d.isoformat()}.jsonl").exists():
            fail(f"{d} 원본이 없다: {LIVE / (d.isoformat() + '.jsonl')}")

    bundle = sp.Bundle()  # 날씨 갱신 뒤에 읽는다
    for d in todo:
        process(d, LIVE / f"{d.isoformat()}.jsonl", GOLD, bundle, weather_info)


if __name__ == "__main__":
    with run("predict_daily"):
        main()
