import argparse
import json
import logging
import os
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


class JsonLinesHandler(logging.Handler):
    def emit(self, record):
        try:
            now = datetime.now(KST)
            entry = {
                "at": now.isoformat(timespec="milliseconds"),
                "level": record.levelname,
                "event": record.getMessage(),
                "pid": os.getpid(),
                **getattr(record, "data", {}),
            }
            if record.exc_info:
                entry["traceback"] = logging.Formatter().formatException(record.exc_info)
            folder = ROOT / "logs" / record.name
            folder.mkdir(parents=True, exist_ok=True)
            with open(folder / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
        except Exception:
            self.handleError(record)


def get_logger(name):
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if not logger.handlers:
        logger.addHandler(JsonLinesHandler())
    return logger


def run_logged(log, main):
    try:
        main()
    except KeyboardInterrupt:
        log.warning("interrupted")
        sys.exit(130)
    except Exception:
        log.exception("crashed")
        raise


def format_left(seconds):
    minutes, secs = divmod(max(0, round(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}시간 {minutes:02d}분"
    return f"{minutes}분 {secs:02d}초"


def show_progress(name, done, total, left, note=""):
    ratio = min(done / total, 1) if total else 1
    filled = int(ratio * 20)
    finish = datetime.now(KST) + timedelta(seconds=left)
    line = (
        f"[{'#' * filled}{'-' * (20 - filled)}] {ratio:4.0%} {done}/{total} | "
        f"남은 시간 {format_left(left)} (예상 종료 {finish:%H:%M}) {note}"
    )
    if sys.stdout.isatty():
        print(f"\r{line:<110}", end="", flush=True)
    else:
        print(line, flush=True)
    folder = ROOT / "data" / "progress"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.txt").write_text(f"{datetime.now(KST):%Y-%m-%d %H:%M:%S} {line}\n", encoding="utf-8")


def load_key():
    if os.environ.get("DATA_GO_KR_KEY"):
        return urllib.parse.unquote(os.environ["DATA_GO_KR_KEY"].strip().strip("\"'"))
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


def make_publisher(log):
    """KAFKA_BOOTSTRAP가 있으면 원본 응답을 bus.raw.<api> 토픽에도 보낸다. 없으면 파일에만 쓴다."""
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP")
    if not bootstrap:
        return None
    from confluent_kafka import Producer

    producer = Producer({"bootstrap.servers": bootstrap, "acks": "all", "enable.idempotence": True})

    def delivered(error, message):
        if error is not None:
            log.error("kafka_delivery_failed", extra={"data": {"topic": message.topic(), "error": str(error)}})

    def publish(record):
        producer.produce(
            f"bus.raw.{record['api']}",
            key=TARGETS_BY_API[record["api"]],
            value=json.dumps(record, ensure_ascii=False).encode("utf-8"),
            on_delivery=delivered,
        )
        producer.poll(0)

    publish.flush = lambda: producer.flush(10)
    log.info("kafka_connected", extra={"data": {"bootstrap": bootstrap}})
    return publish


TARGETS_BY_API = {api: next(iter(params.values())) for api, _, params in TARGETS}


def collect_once(key, out_dir, tag, publish=None):
    out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for api, path, params in TARGETS:
        record = fetch(key, api, path, params, tag)
        with open(out_dir / f"{record['requested_at'][:10]}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        if publish:
            publish(record)
        records.append(record)
    return records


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
    parser.add_argument("--daily", action="store_true", help="종료하지 않고 매일 같은 시간대를 수집한다")
    args = parser.parse_args()

    log = get_logger("collect")
    key = load_key()
    publish = make_publisher(log)
    if args.once:
        log.info("once", extra={"data": {"tag": args.tag, "out": args.out}})
        for record in collect_once(key, args.out, args.tag, publish):
            print(
                record["requested_at"][11:19], record["api"], "status", record["status"],
                "resultCode", result_code(record), record["error"] or "", flush=True,
            )
        if publish:
            publish.flush()
        return

    last_end = None
    while True:
        now = datetime.now(KST)
        start, end = at_time(now, args.start), at_time(now, args.end)
        if now >= end:
            if not args.daily:
                log.warning("missed_window", extra={"data": {"start": start, "end": end}})
                sys.exit(f"오늘 수집 시간({args.start}~{args.end})이 지났습니다.")
            start, end = start + timedelta(days=1), end + timedelta(days=1)
        elif args.daily and last_end is not None and start < last_end:
            # 같은 날 창을 이미 끝냈으면(예: 360회 채워 21:59:01에 종료) 다음 날 창으로 넘어간다
            start, end = start + timedelta(days=1), end + timedelta(days=1)
        run_window(key, args, log, start, end, publish)
        last_end = end
        if publish:
            publish.flush()
        if not args.daily:
            return


def run_window(key, args, log, start, end, publish):
    print(f"{start:%Y-%m-%d %H:%M}~{end:%H:%M} 수집, {args.interval}초 간격", flush=True)

    total = -(-int((end - start).total_seconds()) // args.interval)
    log.info("started", extra={"data": {
        "start": start, "end": end, "interval": args.interval, "tag": args.tag, "out": args.out,
    }})
    collected = failed = 0
    next_at = start
    heartbeat = None
    while next_at < end:
        now = datetime.now(KST)
        if now < next_at:
            if now < start:
                if heartbeat is None or (now - heartbeat).total_seconds() >= 600:
                    log.info("waiting")
                    heartbeat = now
                show_progress("collect", 0, total, (end - now).total_seconds(),
                              f"| 시작까지 {format_left((start - now).total_seconds())}")
            time.sleep(min((next_at - now).total_seconds(), 30))
            continue
        if now >= end:
            break
        records = collect_once(key, args.out, args.tag, publish)
        collected += 1
        for r in records:
            code = result_code(r)
            ok = code in (0, 4)
            failed += not ok
            log.log(logging.INFO if ok else logging.ERROR, "request", extra={"data": {
                "api": r["api"], "status": r["status"], "resultCode": code,
                "error": r["error"], "elapsed_ms": r["elapsed_ms"],
                **({} if ok else {"body": (r["body"] or "")[:500]}),
            }})
        late = (now - next_at).total_seconds()
        if late >= args.interval:
            log.warning("gap", extra={"data": {"expected": next_at, "late_seconds": round(late)}})
        while next_at <= datetime.now(KST):
            next_at += timedelta(seconds=args.interval)
        passed = min(round((next_at - start).total_seconds() / args.interval), total)
        show_progress("collect", passed, total, (end - datetime.now(KST)).total_seconds(),
                      f"| 수집 {collected}회, 실패 {failed}건")
    log.info("finished", extra={"data": {"collected": collected, "failed": failed}})
    print(f"\n수집 종료: {collected}회, 실패 {failed}건", flush=True)


if __name__ == "__main__":
    run_logged(get_logger("collect"), main)
