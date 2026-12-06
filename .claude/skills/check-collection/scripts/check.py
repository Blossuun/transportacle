import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
ROUTE_ID = 216000107


def as_list(value):
    if not value:
        return []
    return value if isinstance(value, list) else [value]


def check_raw(folder, max_gap):
    files = sorted(folder.glob("*.jsonl"))
    print(f"## 실시간: {folder} ({len(files)}일)")
    for path in files:
        by_api = defaultdict(list)
        broken = 0
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                by_api[record["api"]].append(record)
            except (ValueError, KeyError):
                broken += 1
        print(f"\n### {path.stem} (깨진 줄 {broken})")
        for api, records in by_api.items():
            times = [datetime.fromisoformat(r["requested_at"]) for r in records]
            gaps = [
                f"{a:%H:%M}~{b:%H:%M}" for a, b in zip(times, times[1:], strict=False)
                if (b - a).total_seconds() > max_gap
            ]
            codes, flags, seats, vehicles = Counter(), Counter(), Counter(), set()
            for r in records:
                try:
                    response = json.loads(r["body"])["response"]
                    codes[response["msgHeader"]["resultCode"]] += 1
                except (TypeError, ValueError, KeyError):
                    codes["본문 해석 불가"] += 1
                    continue
                body = response.get("msgBody") or {}
                for bus in as_list(body.get("busLocationList")):
                    vehicles.add(bus.get("vehId"))
                    seats["-1" if bus.get("remainSeatCnt") == -1 else "있음"] += 1
                for bus in as_list(body.get("busArrivalList")):
                    if bus.get("routeId") == ROUTE_ID:
                        flags[bus.get("flag")] += 1
            print(f"- {api}: {len(records)}건, {times[0]:%H:%M:%S}~{times[-1]:%H:%M:%S}")
            print(f"  status {dict(Counter(r['status'] for r in records))}, "
                  f"오류 {dict(Counter(r['error'] for r in records if r['error']))}, resultCode {dict(codes)}")
            print(f"  {max_gap}초 넘는 간격 {gaps or '없음'}, tag {dict(Counter(r['tag'] for r in records))}")
            if seats:
                print(f"  차량 {len(vehicles)}대, 빈자리 값 {dict(seats)}")
            if flags:
                print(f"  3103 flag {dict(flags)}")


def check_congestion(folder):
    days = {}
    for path in sorted(folder.glob("*.json")):
        days[datetime.strptime(path.stem, "%Y%m%d").date()] = json.loads(path.read_text(encoding="utf-8"))["rows"]
    print(f"\n## 과거 혼잡도: {folder} ({len(days)}일)")
    if not days:
        return
    first, last = min(days), max(days)
    span = [first + timedelta(i) for i in range((last - first).days + 1)]
    missing = [str(d) for d in span if d not in days]
    filled = {d: len(rows.get("41135", [])) for d, rows in days.items() if rows.get("41135")}
    print(f"- 범위 {first}~{last}, 빠진 날짜 {len(missing)} {missing[:10]}")
    print(f"- 자료 없는 날짜 {len(days) - len(filled)}, 자료 있는 범위 {min(filled, default='-')}~{max(filled, default='-')}")
    for name, test in (("평일", lambda d: d.weekday() < 5), ("주말", lambda d: d.weekday() >= 5)):
        counts = sorted(n for d, n in filled.items() if test(d))
        if not counts:
            continue
        median = counts[len(counts) // 2]
        low = [str(d) for d, n in sorted(filled.items()) if test(d) and n < median * 0.6]
        print(f"- {name} 분당구 행 수 중앙값 {median}, 60% 미만인 날 {len(low)} {low[:15]}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--congestion", type=Path, default=ROOT / "data" / "congestion" / "41007164")
    parser.add_argument("--max-gap", type=int, default=120)
    args = parser.parse_args()
    print(f"점검일 {date.today()}")
    check_raw(args.raw, args.max_gap)
    check_congestion(args.congestion)


if __name__ == "__main__":
    main()
