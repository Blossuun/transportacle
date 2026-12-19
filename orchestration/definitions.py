"""일 배치 오케스트레이션(결정 0028, F010). 날짜(KST) 하나 = 파티션 하나.

원본(raw_day) → 예측 기록(prediction_m2) → 정답(live_label). 각 자산은 기존 CLI(models/predict_daily.py,
models/live_label.py)를 그대로 부른다(PC 수동 실행 경로 보존). 검사 raw_vs_prediction은 원본 3103 위치 응답 수와
예측 기록의 버스 응답 수가 같은지 본다.
실행: uv run --group model --group orchestration dagster dev -f orchestration/definitions.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import dagster as dg

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "models"), str(ROOT / "pipeline")]
import trip_logic as tl  # noqa: E402

LIVE = {"rsync": ROOT / "data/lake/raw/live_vm", "pubsub": ROOT / "data/lake/raw/live_pubsub"}
GOLD = ROOT / "data/lake/gold"
SOURCE = os.environ.get("BATCH_SOURCE", "pubsub")  # 12-13 F021·F022 통과로 구독 파일 입력(rsync 타이머 끔)
GOLD_BUCKET = os.environ.get("GOLD_BUCKET")  # 배치 VM: gs://transportacle-raw-1/lake/gold (A안: VM 디스크 + 버킷 동기화). PC는 비움

# end_offset=1: 오늘 파티션도 연다. 수집이 22:00에 끝나므로 22:30 일정이 전날이 아닌 오늘 파티션을 돌린다
daily = dg.DailyPartitionsDefinition(start_date="2026-12-10", timezone="Asia/Seoul", end_offset=1)


def _cli(context, script, *args):
    """기존 CLI를 같은 파이썬으로 부르고 출력을 Dagster 로그에 남긴다. 실패하면 단계가 실패한다."""
    cmd = [sys.executable, str(ROOT / script), *args]
    context.log.info(" ".join(cmd))
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    for line in (p.stdout + p.stderr).splitlines()[-40:]:
        context.log.info(line)
    if p.returncode != 0:
        raise dg.Failure(f"{script} 종료 코드 {p.returncode}")


def _read_summary(path):
    return json.loads(path.read_text(encoding="utf-8"))


@dg.asset(partitions_def=daily, group_name="daily", kinds={"jsonl"})
def raw_day(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """그날 원본(VM 파일 사본 또는 보관 구독 파일을 날짜별로 모은 것). 버킷에서 받아 온다."""
    d = context.partition_key
    pull = "pull_pubsub" if SOURCE == "pubsub" else "pull"
    code = f"import predict_daily as p; p.use_source('{SOURCE}'); p.{pull}()"
    p = subprocess.run([sys.executable, "-c", code], cwd=ROOT / "models", capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise dg.Failure(f"원본 받기 실패: {p.stderr[-500:]}")
    path = LIVE[SOURCE] / f"{d}.jsonl"
    if not path.exists():
        raise dg.Failure(f"{d} 원본 없음: {path}")
    lines, quality = tl.drop_duplicate_polls(path.read_text(encoding="utf-8").splitlines())
    loc = sum(tl.is_route_location(json.loads(x)) for x in lines)
    return dg.MaterializeResult(metadata={"source": SOURCE, "path": str(path.relative_to(ROOT)), "lines": len(lines),
                                          "location_3103": loc, "quality": dg.MetadataValue.json(quality)})


@dg.asset(partitions_def=daily, group_name="daily", deps=[raw_day], kinds={"parquet"})
def prediction_m2(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """예측 기록(gold/prediction_m2). predict_daily를 그 날짜만, 다시 처리로 부른다."""
    d = context.partition_key
    _cli(context, "models/predict_daily.py", "--date", d, "--no-pull", "--redo", "--source", SOURCE)
    s = _read_summary(GOLD / f"prediction_m2/service_date={d}/summary.json")
    return dg.MaterializeResult(metadata={k: s[k] for k in ("버스 응답 수", "기록 응답 수", "행 수", "확률 행 수", "편 수")})


@dg.asset(partitions_def=daily, group_name="daily", deps=[prediction_m2], kinds={"parquet"})
def live_label(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """실시간 정답(gold/live_label)."""
    d = context.partition_key
    _cli(context, "models/live_label.py", "--date", d, "--redo", "--source", SOURCE)
    s = _read_summary(GOLD / f"live_label/service_date={d}/summary.json")
    return dg.MaterializeResult(metadata={k: s[k] for k in ("편 수", "정답 편 수", "정답 붙은 편 수")})


@dg.asset(partitions_def=daily, group_name="daily", deps=[live_label], kinds={"parquet"})
def quality(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """날짜별 품질 지표·경고(gold/quality, F029·결정 0030). 경고는 로그 WARNING이고 단계는 성공한다."""
    d = context.partition_key
    _cli(context, "models/quality_daily.py", "--date", d)
    s = _read_summary(GOLD / f"quality/service_date={d}/summary.json")
    for c in s["checks"]:
        if c["state"] == "경고":
            context.log.warning(json.dumps(c, ensure_ascii=False))
    return dg.MaterializeResult(metadata={c["check"]: c["state"] for c in s["checks"]})


@dg.asset(partitions_def=daily, group_name="daily", deps=[quality], kinds={"gcs"})
def gold_sync(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """그날 예측 기록·정답·품질 폴더를 버킷 lake/gold/로 동기화(배치 VM만). GOLD_BUCKET이 없으면(PC) 건너뛴다."""
    d = context.partition_key
    if not GOLD_BUCKET:
        return dg.MaterializeResult(metadata={"skipped": "GOLD_BUCKET 없음(PC)"})
    done = []
    for name in ("prediction_m2", "live_label", "quality"):
        src, dst = GOLD / name / f"service_date={d}", f"{GOLD_BUCKET}/{name}/service_date={d}"
        p = subprocess.run(["gcloud", "storage", "rsync", "--recursive", "--delete-unmatched-destination-objects",
                            str(src), dst], capture_output=True, text=True)
        if p.returncode != 0:
            raise dg.Failure(f"{name} 동기화 실패: {p.stderr[-500:]}")
        done.append(dst)
    return dg.MaterializeResult(metadata={"synced": dg.MetadataValue.json(done)})


@dg.asset(partitions_def=daily, group_name="daily", deps=[gold_sync], kinds={"gcs"})
def public_summary(context: dg.AssetExecutionContext) -> dg.MaterializeResult:
    """공개 페이지 night.json(F039, 결정 0037). 허용한 값만 모아 공개 버킷에 올린다. GOLD_BUCKET이 없으면(PC) 파일만 만든다."""
    d = context.partition_key
    args = ["models/public_summary.py", "night", "--date", d] + (["--upload"] if GOLD_BUCKET else [])
    _cli(context, *args)
    s = _read_summary(GOLD / "public" / "night.json")
    return dg.MaterializeResult(metadata={"routes": len(s["routes"]), "uploaded": bool(GOLD_BUCKET)})


@dg.asset_check(asset=prediction_m2, blocking=True)
def raw_vs_prediction(context: dg.AssetCheckExecutionContext) -> dg.AssetCheckResult:
    """원본 3103 위치 응답 수(중복 제거 뒤) = 예측 기록의 버스 응답 수(결정 0026 보강 O3의 첫 대조)."""
    d = context.partition_key if context.has_partition_key else None
    path = LIVE[SOURCE] / f"{d}.jsonl"
    lines, _ = tl.drop_duplicate_polls(path.read_text(encoding="utf-8").splitlines())
    raw = sum(tl.is_route_location(json.loads(x)) for x in lines)
    s = _read_summary(GOLD / f"prediction_m2/service_date={d}/summary.json")
    excluded = sum(v for k, v in s["입력 줄 제외"].items() if k not in ("버스 목록 응답", "위치 아님", "다른 노선 위치"))
    pred = s["버스 응답 수"] + excluded
    return dg.AssetCheckResult(passed=raw == pred, metadata={"raw_location_3103": raw, "prediction_responses": pred})


daily_job = dg.define_asset_job("daily_batch", selection=dg.AssetSelection.groups("daily"), partitions_def=daily)

# 수집 끝(22:00 KST) 뒤 보관 지연(최대 5분)을 넘겨 22:30에 그날 파티션을 실행한다
daily_schedule = dg.build_schedule_from_partitioned_job(daily_job, hour_of_day=22, minute_of_hour=30)

defs = dg.Definitions(assets=[raw_day, prediction_m2, live_label, quality, gold_sync, public_summary], asset_checks=[raw_vs_prediction],
                      jobs=[daily_job], schedules=[daily_schedule])
