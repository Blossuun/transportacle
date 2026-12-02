import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from collect import KST, ROOT, load_key

URL = "https://apis.data.go.kr/1613000/RouteCongestionLevel/getRouteCongestionLevel"
ROUTE_ID = "41007164"
DISTRICTS = ["41135", "41131"]
PAGE_SIZE = 1000
RECHECK_DAYS = 60


class Stop(Exception):
    pass


def fetch(key, day, district):
    query = urllib.parse.urlencode({
        "serviceKey": key, "pageNo": 1, "numOfRows": PAGE_SIZE,
        "opr_ymd": f"{day:%Y%m%d}", "ctpv_cd": "41", "sgg_cd": district,
        "rte_id": ROUTE_ID, "dataType": "JSON",
    })
    try:
        with urllib.request.urlopen(f"{URL}?{query}", timeout=60) as res:
            data = json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise Stop(f"HTTP {e.code}")
    except (OSError, ValueError) as e:
        raise Stop(type(e).__name__)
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, default=date(2025, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2026, 11, 30))
    parser.add_argument("--limit", type=int, default=800)
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "congestion" / ROUTE_ID)
    args = parser.parse_args()

    key = load_key()
    args.out.mkdir(parents=True, exist_ok=True)
    calls = saved = empty = 0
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
                    calls += 1
                    rows[district] = fetch(key, day, district)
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
            day -= timedelta(days=1)
    except Stop as e:
        reason = str(e)
    print(f"호출 {calls}, 저장 {saved}일, 자료 없음 {empty}일, 다음 날짜 {day}, 종료 이유: {reason}", flush=True)
    sys.exit(0 if reason == "범위 완료" or reason.startswith("호출") else 1)


if __name__ == "__main__":
    main()
