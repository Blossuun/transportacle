import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
BASE_URL = "https://apis.data.go.kr/6410000/"
TARGETS = [
    ("location", "buslocationservice/v2/getBusLocationListv2", {"routeId": "216000107"}),
    ("arrival", "busarrivalservice/v2/getBusArrivalListv2", {"stationId": "204000060"}),
]


def load_key():
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        name, _, value = line.partition("=")
        if name.strip() == "DATA_GO_KR_KEY" and value.strip():
            return urllib.parse.unquote(value.strip().strip("\"'"))
    sys.exit(".env에 DATA_GO_KR_KEY가 없습니다.")


def fetch(key, api, path, params, tag):
    query = urllib.parse.urlencode({"serviceKey": key, "format": "json", **params})
    record = {
        "requested_at": datetime.now(KST).isoformat(timespec="milliseconds"),
        "api": api,
        "params": params,
        "tag": tag,
        "status": None,
        "error": None,
        "body": None,
    }
    started = time.monotonic()
    try:
        with urllib.request.urlopen(f"{BASE_URL}{path}?{query}", timeout=20) as res:
            record["status"] = res.status
            record["body"] = res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        record["status"] = e.code
        record["error"] = "HTTPError"
        try:
            record["body"] = e.read().decode("utf-8", "replace")
        except Exception:
            pass
    except Exception as e:
        record["error"] = type(e).__name__
    if record["body"]:
        for secret in {key, urllib.parse.quote(key, safe=""), urllib.parse.quote_plus(key)}:
            record["body"] = record["body"].replace(secret, "[KEY]")
    record["elapsed_ms"] = round((time.monotonic() - started) * 1000)
    record["received_at"] = datetime.now(KST).isoformat(timespec="milliseconds")
    return record


def result_code(record):
    try:
        return json.loads(record["body"])["response"]["msgHeader"]["resultCode"]
    except (TypeError, ValueError, KeyError):
        return None


def collect_once(key, out_dir, tag):
    out_dir.mkdir(parents=True, exist_ok=True)
    for api, path, params in TARGETS:
        record = fetch(key, api, path, params, tag)
        with open(out_dir / f"{record['requested_at'][:10]}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(
            record["requested_at"][11:19], api, "status", record["status"],
            "resultCode", result_code(record), record["error"] or "", flush=True,
        )


def at_time(day, hhmm):
    hour, minute = map(int, hhmm.split(":"))
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="16:00")
    parser.add_argument("--end", default="22:00")
    parser.add_argument("--interval", type=int, default=60)
    parser.add_argument("--tag", default="")
    parser.add_argument("--out", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    key = load_key()
    if args.once:
        collect_once(key, args.out, args.tag)
        return

    now = datetime.now(KST)
    start, end = at_time(now, args.start), at_time(now, args.end)
    if now >= end:
        sys.exit(f"오늘 수집 시간({args.start}~{args.end})이 지났습니다.")
    print(f"{start:%Y-%m-%d %H:%M}~{end:%H:%M} 수집, {args.interval}초 간격", flush=True)

    next_at = start
    while next_at < end:
        now = datetime.now(KST)
        if now < next_at:
            time.sleep(min((next_at - now).total_seconds(), 30))
            continue
        if now >= end:
            break
        collect_once(key, args.out, args.tag)
        while next_at <= datetime.now(KST):
            next_at += timedelta(seconds=args.interval)
    print("수집 종료", flush=True)


if __name__ == "__main__":
    main()
