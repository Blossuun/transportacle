import argparse
import base64
import hashlib
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KST = timezone(timedelta(hours=9))
BASE_URL = "https://apis.data.go.kr/6410000/"
LOCATION_PATH = "buslocationservice/v2/getBusLocationListv2"
ARRIVAL_PATH = "busarrivalservice/v2/getBusArrivalListv2"
DEFAULT_TARGETS = [
    ("location", LOCATION_PATH, {"routeId": "216000107"}),
    ("arrival", ARRIVAL_PATH, {"stationId": "204000060"}),
]
MAX_WORKERS = 8  # 다노선(F026) 동시 호출 수. 1분 안에 30여 건을 끝낸다


def load_targets(path=None):
    """대상 목록. 경로가 없으면 3103 위치·제2테크노밸리 도착 두 건(3103 수집기, 기존과 같음).
    경로가 있으면 그 파일의 대상만(다노선 수집기 collector-multi, F026·결정 0027 B안: 3103과 프로세스 분리).
    파일 형식: {"location": ["routeId", ...], "arrival": ["stationId", ...]}. 3103 대상은 빼서 중복 호출하지 않는다."""
    if path is None:
        return list(DEFAULT_TARGETS)
    conf = json.loads(Path(path).read_text(encoding="utf-8"))
    own = {("location", "216000107"), ("arrival", "204000060")}
    routes = [r for r in dict.fromkeys(map(str, conf.get("location", []))) if ("location", r) not in own]
    stations = [s for s in dict.fromkeys(map(str, conf.get("arrival", []))) if ("arrival", s) not in own]
    return ([("location", LOCATION_PATH, {"routeId": r}) for r in routes]
            + [("arrival", ARRIVAL_PATH, {"stationId": s}) for s in stations])


TARGETS = load_targets()


def target_of(record):
    """응답의 대상 ID: 위치는 routeId, 도착은 stationId."""
    params = record.get("params") or {}
    return str(params.get("routeId") or params.get("stationId") or "")


# 로그 공통 필드(결정 0026 보강 O1, docs/log-events.md): 어느 코드·어느 실행이 남긴 줄인지
VERSION = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:12]  # VM은 Git 없이 배포하므로 파일 해시
RUN_ID = datetime.now(KST).strftime("%Y%m%dT%H%M%S") + f"-{os.getpid()}"


class JsonLinesHandler(logging.Handler):
    def emit(self, record):
        try:
            now = datetime.now(KST)
            entry = {
                "at": now.isoformat(timespec="milliseconds"),
                "level": record.levelname,
                "event": record.getMessage(),
                "service": record.name,
                "version": VERSION,
                "run_id": RUN_ID,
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
    if sys.stdout.isatty():  # 터미널에서만 표시. systemd에서는 저널 잡음이라 찍지 않고 아래 파일만 갱신한다
        print(f"\r{line:<110}", end="", flush=True)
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


FETCH_TIMEOUT = 20   # 첫 요청
RETRY_TIMEOUT = 8    # 재시도 요청
RETRY_DELAYS = (2, 4)  # 결정 0026: 같은 분 안 지수 백오프 최대 2회
MINUTE_BUDGET = 50   # 한 번의 수집(두 API)이 시작부터 이 초 안에 끝나야 다음 분을 놓치지 않는다
OK_CODES = (0, 4)    # 0 정상, 4 결과 없음


def fetch(key, api, path, params, tag, timeout=None):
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
        with urllib.request.urlopen(f"{BASE_URL}{path}?{query}", timeout=timeout or FETCH_TIMEOUT) as res:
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


def classify(record):
    """실패 종류(결정 0026 결정 2). None 정상, retry 시간 초과·연결 오류·5xx, client 4xx, result_code 본문 결과 코드 오류."""
    status = record["status"]
    if status is None or status >= 500:
        return "retry"
    if status >= 400:
        return "client"
    return None if result_code(record) in OK_CODES else "result_code"


METADATA_TOKEN_URL = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"


def make_pubsub_publisher(log, topic):
    """원본 응답을 Pub/Sub 토픽에 REST로 발행한다(결정 0024 결정 2, 표준 라이브러리만).

    토큰은 GOOGLE_OAUTH_ACCESS_TOKEN이 있으면 그것을, 없으면 VM 메타데이터 서버에서 받는다.
    발행이 실패해도 예외를 내지 않는다. 로컬 파일 쓰기와 수집은 계속된다.
    """
    endpoint = os.environ.get("PUBSUB_ENDPOINT", "https://pubsub.googleapis.com/v1").rstrip("/")
    url = f"{endpoint}/{topic}:publish"
    cache = {"token": None, "until": 0.0}
    counts = {"published": 0, "failed": 0}

    def token():
        fixed = os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN")
        if fixed:
            return fixed
        if cache["token"] is None or time.time() >= cache["until"]:
            req = urllib.request.Request(METADATA_TOKEN_URL, headers={"Metadata-Flavor": "Google"})
            with urllib.request.urlopen(req, timeout=5) as res:
                data = json.load(res)
            cache["token"], cache["until"] = data["access_token"], time.time() + data["expires_in"] - 60
        return cache["token"]

    pending = Path(os.environ.get("PUBSUB_PENDING", ROOT / "data" / "pubsub_pending.jsonl"))
    counts["resent"] = 0

    def post(messages):
        req = urllib.request.Request(
            url, data=json.dumps({"messages": messages}).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {token()}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as res:
            json.load(res)

    def pending_state():
        lines = pending.read_text(encoding="utf-8").splitlines() if pending.exists() else []
        oldest = json.loads(lines[0])["attributes"]["requested_at"] if lines else None
        return {"pending": len(lines), "oldest_requested_at": oldest}

    def resend():
        """보류 파일을 100건씩 다시 보낸다. 중간에 실패하면 못 보낸 줄만 남긴다."""
        lines = pending.read_text(encoding="utf-8").splitlines()
        sent = 0
        try:
            for i in range(0, len(lines), 100):
                post([json.loads(x) for x in lines[i:i + 100]])
                sent = min(i + 100, len(lines))
        except (OSError, ValueError, KeyError) as e:
            pending.write_text("".join(x + "\n" for x in lines[sent:]), encoding="utf-8")
            counts["resent"] += sent
            log.warning("pubsub_resend_partial", extra={"data": {"resent": sent, **pending_state(),
                                                                 "error": f"{type(e).__name__}: {e}"}})
            return
        pending.unlink()
        counts["resent"] += sent
        log.info("pubsub_resent", extra={"data": {"resent": sent}})

    def publish(record):
        payload = json.dumps(record, ensure_ascii=False).encode("utf-8")
        message = {"data": base64.b64encode(payload).decode("ascii"),
                   "attributes": {"api": record["api"], "target": target_of(record),
                                  "requested_at": record["requested_at"]}}
        try:
            post([message])
            counts["published"] += 1
        except (OSError, ValueError, KeyError) as e:  # URLError·HTTPError·시간 초과는 OSError
            counts["failed"] += 1
            pending.parent.mkdir(parents=True, exist_ok=True)
            with open(pending, "a", encoding="utf-8") as f:  # 결정 0026: 버리지 않고 보류, 다음 성공 때 다시 보냄
                f.write(json.dumps(message) + "\n")
            log.error("pubsub_publish_failed", extra={"data": {"api": record["api"], "requested_at": record["requested_at"],
                                                               "error": f"{type(e).__name__}: {e}", **pending_state()}})
            return
        if pending.exists():
            resend()

    def flush():
        log.info("pubsub_counts", extra={"data": dict(counts)})
        if pending.exists():
            log.warning("pubsub_pending", extra={"data": pending_state()})
        counts.update(published=0, failed=0, resent=0)

    publish.flush = flush
    log.info("pubsub_ready", extra={"data": {"topic": topic}})
    return publish


def make_publisher(log):
    """원본 응답을 파일 밖으로도 보낸다. PUBSUB_TOPIC이 있으면 Pub/Sub, KAFKA_BOOTSTRAP이 있으면 bus.raw.<api> 토픽.
    둘 다 없으면 파일에만 쓴다."""
    publishers = []
    topic = os.environ.get("PUBSUB_TOPIC")
    if topic:
        publishers.append(make_pubsub_publisher(log, topic))
    kafka = make_kafka_publisher(log)
    if kafka:
        publishers.append(kafka)
    if not publishers:
        return None
    if len(publishers) == 1:
        return publishers[0]

    def publish(record):
        for p in publishers:
            p(record)

    publish.flush = lambda: [p.flush() for p in publishers]
    return publish


def make_kafka_publisher(log):
    """KAFKA_BOOTSTRAP가 있으면 원본 응답을 bus.raw.<api> 토픽에 보낸다."""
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
            key=target_of(record),
            value=json.dumps(record, ensure_ascii=False).encode("utf-8"),
            on_delivery=delivered,
        )
        producer.poll(0)

    publish.flush = lambda: producer.flush(10)
    log.info("kafka_connected", extra={"data": {"bootstrap": bootstrap}})
    return publish


def collect_once(key, out_dir, tag, publish=None, log=None):
    """대상마다 한 번씩(동시에) 부르고, 시간 초과·연결 오류·5xx만 남은 시간 안에서 다시 부른다(결정 0026 결정 2).
    4xx·결과 코드 오류는 다시 불러도 같으므로 재시도하지 않는다. 최종 응답만 requested_at 순으로 적는다."""
    out_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    targets = TARGETS

    def call(indexes, timeout=None):
        with ThreadPoolExecutor(max_workers=min(MAX_WORKERS, len(indexes))) as pool:
            return list(pool.map(lambda i: fetch(key, *targets[i], tag, timeout=timeout), indexes))

    records = call(range(len(targets)))
    attempts = [1] * len(records)
    for delay in RETRY_DELAYS:
        due = [i for i, r in enumerate(records) if classify(r) == "retry"]
        if not due or time.monotonic() - started + delay + RETRY_TIMEOUT > MINUTE_BUDGET:
            continue
        for i in due:
            if log:
                log.warning("retry", extra={"data": {"api": targets[i][0], "target": target_of(records[i]),
                                                     "requested_at": records[i]["requested_at"],
                                                     "attempt": attempts[i] + 1,
                                                     "status": records[i]["status"], "error": records[i]["error"]}})
        time.sleep(delay)
        for i, r in zip(due, call(due, timeout=RETRY_TIMEOUT), strict=True):
            records[i] = r
            attempts[i] += 1
    for record, n in zip(records, attempts):
        if n > 1:
            record["attempts"] = n
    records.sort(key=lambda r: r["requested_at"])
    for record in records:
        with open(out_dir / f"{record['requested_at'][:10]}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        if publish:
            publish(record)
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
    parser.add_argument("--targets", type=Path, help="대상 파일(다노선 수집기). 없으면 3103만")
    parser.add_argument("--service", default="collect", help="로그 이름: logs/<이름>/, 로그 service 필드")
    args = parser.parse_args()

    global TARGETS
    TARGETS = load_targets(args.targets)
    log = get_logger(args.service)
    key = load_key()
    publish = make_publisher(log)
    if args.once:
        log.info("once", extra={"data": {"tag": args.tag, "out": args.out}})
        for record in collect_once(key, args.out, args.tag, publish, log):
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
        records = collect_once(key, args.out, args.tag, publish, log)
        collected += 1
        for r in records:
            kind = classify(r)
            ok = kind is None
            failed += not ok
            log.log(logging.INFO if ok else logging.ERROR, "request", extra={"data": {
                "api": r["api"], "requested_at": r["requested_at"], "status": r["status"],
                "resultCode": result_code(r), "kind": kind,
                "attempts": r.get("attempts", 1), "error": r["error"], "elapsed_ms": r["elapsed_ms"],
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
