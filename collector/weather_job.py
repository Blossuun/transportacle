"""당일 날씨 수집 작업(F011, 결정 0033). Cloud Run Job이 Cloud Scheduler로 10분마다 한 번 실행한다.

기상청 API허브 지상관측 시간자료(kma_sfctm3, 수원 119)에서 직전·현재 정시 두 시각을 받아
원본 응답 그대로 bus-raw에 발행한다(api=kma_asos). 서빙·배치는 이 줄로 날씨를 갱신한다(2단계).
표준 라이브러리만 쓴다. 로그는 stdout JSON 한 줄(Cloud Logging severity).

    KMA_APIHUB_KEY=... PUBSUB_TOPIC=projects/transportacle/topics/bus-raw python collector/weather_job.py
    python collector/weather_job.py --dry-run    # 발행하지 않고 응답만 출력
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect  # noqa: E402

URL = "https://apihub.kma.go.kr/api/typ01/url/kma_sfctm3.php"
STN = "119"  # 수원. 학습 ASOS와 같은 관측소
TIMEOUT = 30  # 성공 응답 평균 1.6초지만 첫 시도 25%가 10초 안에 응답 없음(12-16, 실패가 몰려 옴)
BACKOFF = (10, 20)  # 재시도 전 대기(초). 몰린 지연을 넘기게 간격을 벌린다. 최악 30·3 + 30 = 120초 < 작업 시간 제한
TRIES = 3


def emit(severity, event, **data):
    print(json.dumps({"severity": severity, "event": event, "service": "weather_job", **data},
                     ensure_ascii=False, default=str), flush=True)


def fetch(key, now):
    """직전·현재 정시(KST)를 한 번에 받는다. 반환: 원본 줄 dict(collect.py와 같은 형식)."""
    tm2 = now.replace(minute=0, second=0, microsecond=0)
    tm1 = tm2 - timedelta(hours=1)
    params = {"tm1": f"{tm1:%Y%m%d%H%M}", "tm2": f"{tm2:%Y%m%d%H%M}", "stn": STN, "help": "0"}
    record = {"requested_at": now.isoformat(timespec="milliseconds"), "api": "kma_asos", "params": params,
              "tag": "weather_job", "status": None, "error": None, "body": None}
    url = f"{URL}?{urllib.parse.urlencode(params | {'authKey': key})}"
    for attempt in range(1, TRIES + 1):
        t0 = time.monotonic()
        try:
            with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
                record["status"], raw = r.status, r.read()
            record["body"], record["error"] = raw.decode("euc-kr", errors="replace"), None
        except urllib.error.HTTPError as e:
            record["status"], record["error"] = e.code, f"HTTPError: {e.code}"
        except OSError as e:  # URLError·시간 초과
            record["error"] = f"{type(e).__name__}: {e}"
        emit("INFO" if record["status"] == 200 else "WARNING", "request", attempt=attempt, status=record["status"],
             error=record["error"], elapsed_s=round(time.monotonic() - t0, 3), tm1=params["tm1"], tm2=params["tm2"])
        if record["status"] == 200 or (record["status"] and 400 <= record["status"] < 500):
            break  # 4xx는 다시 해도 같다(키·활용신청)
        if attempt < TRIES:
            time.sleep(BACKOFF[attempt - 1])
    return record


def data_rows(body):
    """주석(#) 아닌 줄 수. 정시 관측이 아직 안 올라왔는지 로그로 보기 위한 값(해석은 2단계 feature_rules)."""
    return sum(1 for line in (body or "").splitlines() if line.strip() and not line.startswith("#"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KMA_APIHUB_KEY")
    if not key:
        emit("ERROR", "no_key")
        return 2
    record = fetch(key, datetime.now(collect.KST))
    rows = data_rows(record["body"])
    if a.dry_run:
        print(record["body"])
        emit("INFO", "dry_run", rows=rows)
        return 0 if record["status"] == 200 else 1
    topic = os.environ["PUBSUB_TOPIC"]
    pending = Path(os.environ.setdefault("PUBSUB_PENDING", "/tmp/weather_pending.jsonl"))
    pending.unlink(missing_ok=True)
    publish = collect.make_pubsub_publisher(collect.get_logger("weather_job"), topic)
    publish(record)  # 실패해도 예외 없이 보류 파일에 쓴다 → 아래에서 실패로 본다
    published = not pending.exists()
    ok = record["status"] == 200 and published
    # 응답 없음(시간 초과·연결 실패)·서버 오류(5xx)는 10분 뒤 실행이 직전 정시까지 다시 받아 메운다
    # → WARNING(알림 안 함, 40분 연속이면 P2). 키·활용신청(4xx)·발행 실패는 사람이 볼 일 → ERROR(12-19 #142).
    transient = (record["status"] is None or record["status"] >= 500) and published
    emit("INFO" if ok else "WARNING" if transient else "ERROR", "weather_done", status=record["status"], rows=rows,
         published=published, error=record["error"], requested_at=record["requested_at"])
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
