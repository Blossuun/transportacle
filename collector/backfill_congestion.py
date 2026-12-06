import argparse
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from collect import KST, ROOT, get_logger, load_key, run_logged, show_progress

URL = "https://apis.data.go.kr/1613000/RouteCongestionLevel/getRouteCongestionLevel"
ROUTE_ID = "41007164"
DISTRICTS = ["41135", "41131"]
PAGE_SIZE = 1000
RECHECK_DAYS = 60


class Stop(Exception):
    pass


TRIES = 4  # 12-06 점검: 이전에는 일시 오류 한 번에 실행이 멈췄다
BACKOFF = 2  # 초. 2·4·8초 + 0~1초 흔들림


def fetch(key, day, district):
    query = urllib.parse.urlencode({
        "serviceKey": key, "pageNo": 1, "numOfRows": PAGE_SIZE,
        "opr_ymd": f"{day:%Y%m%d}", "ctpv_cd": "41", "sgg_cd": district,
        "rte_id": ROUTE_ID, "dataType": "JSON",
    })
    data = None
    for attempt in range(TRIES):  # 일시 오류(429·5xx·연결·시간 초과)만 지수 백오프로 다시 묻는다. 재시도도 호출 수에 넣는다
        fetch.calls += 1
        try:
            with urllib.request.urlopen(f"{URL}?{query}", timeout=60) as res:
                data = json.loads(res.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as e:
            if e.code != 429 and e.code < 500 or attempt == TRIES - 1:
                raise Stop(f"HTTP {e.code}") from e
        except ValueError as e:
            raise Stop(type(e).__name__) from e
        except OSError as e:
            if attempt == TRIES - 1:
                raise Stop(type(e).__name__) from e
        time.sleep(BACKOFF * 2**attempt + random.uniform(0, 1))
    if "Response" in data:
        body = data["Response"]["body"]
        if body["totalCount"] > PAGE_SIZE:
            raise Stop(f"{day} {district} 행 수 초과 {body['totalCount']}")
        items = body["items"]["item"]
        return items if isinstance(items, list) else [items]
    error = data.get("Error", {})
    if error.get("message") == "NO_DATA_FOUND":
        return []
    raise Stop(f"API 오류 {error or list(data)}")


fetch.calls = 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, default=date(2025, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 11, 30))
    parser.add_argument("--limit", type=int, default=800)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "congestion" / ROUTE_ID)
    args = parser.parse_args()

    key = load_key()
    args.out.mkdir(parents=True, exist_ok=True)
    span = (args.end - args.start).days + 1
    todo = sum(not (args.out / f"{args.start + timedelta(i):%Y%m%d}.json").exists() for i in range(span))
    print(f"전체 {span}일 중 {todo}일 남음, 이번 실행 한도 {args.limit}건", flush=True)
    log = get_logger("backfill_congestion")
    log.info("started", extra={"data": {
        "start": args.start, "end": args.end, "limit": args.limit, "todo": todo, "out": args.out,
    }})
    began = time.monotonic()
    calls = saved = empty = checked = 0
    reason = "범위 완료"
    day = args.end
    try:
        while day >= args.start:
            path = args.out / f"{day:%Y%m%d}.json"
            if not path.exists():
                rows = {}
                for district in DISTRICTS:
                    if calls >= args.limit:
                        raise Stop(f"호출 {args.limit}건 도달")
                    before = fetch.calls
                    rows[district] = fetch(key, day, district)
                    calls += fetch.calls - before
                    time.sleep(0.3)
                    if not rows[district]:
                        break
                if not rows[DISTRICTS[0]]:
                    empty += 1
                if rows[DISTRICTS[0]] or (datetime.now(KST).date() - day).days > RECHECK_DAYS:
                    record = {"collected_at": datetime.now(KST).isoformat(timespec="seconds"), "rows": rows}
                    tmp = path.with_suffix(".tmp")
                    tmp.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
                    tmp.replace(path)
                    saved += 1
                checked += 1
                log.info("day", extra={"data": {
                    "day": day, "rows": {k: len(v) for k, v in rows.items()}, "calls": calls,
                }})
                by_limit = int((args.limit - calls) / (calls / checked))
                remaining = min(todo - checked, by_limit)
                if sys.stdout.isatty() or checked % 10 == 0 or remaining == 0:
                    show_progress(
                        "backfill_congestion", checked, checked + remaining,
                        (time.monotonic() - began) / checked * remaining,
                        f"| {day} | 호출 {calls}/{args.limit} | 전체 남은 날 {todo - checked}",
                    )
            day -= timedelta(days=1)
    except Stop as e:
        reason = str(e)
    print(f"\n호출 {calls}, 저장 {saved}일, 자료 없음 {empty}일, 다음 날짜 {day}, 종료 이유: {reason}", flush=True)
    ok = reason == "범위 완료" or reason.startswith("호출")
    (log.info if ok else log.error)("finished", extra={"data": {
        "calls": calls, "saved": saved, "empty": empty, "next_day": day, "reason": reason,
    }})
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    run_logged(get_logger("backfill_congestion"), main)
