"""서빙 VM 실시간 편 상태(F023, 결정 0024 결정 4).

구독 bus-raw-serving에서 원본을 끌어와 당일 줄을 모으고, 매 분 live_lookup.lookup으로 편 상태를 만든다.
재시작하면 (1) 로컬 스풀(같은 VM 재시작) (2) 버킷 보관 원본(VM을 잃었을 때)을 재생한 뒤,
구독을 SEEK_BACK 만큼 되감아(보관 파일 지연 최대 5분을 덮는다) 이어 받는다. 겹침은 (api, 대상, 분) 키로 흡수한다.
출력: data/serving/state.json(최신 조회 결과), data/serving/snapshots/날짜.jsonl(매 분 편 번호 기록, 대조용).
"""
import argparse
import base64
import io
import json
import logging
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import trip_logic as tl  # noqa: E402

KST = timezone(timedelta(hours=9))
PROJECT = os.environ.get("GCP_PROJECT", "transportacle")
SUBSCRIPTION = os.environ.get("SERVING_SUBSCRIPTION", f"projects/{PROJECT}/subscriptions/bus-raw-serving")
BUCKET = os.environ.get("RAW_BUCKET", "transportacle-raw-1")
ARCHIVE_PREFIX = "pubsub/bus-raw/"
PUBSUB = os.environ.get("PUBSUB_ENDPOINT", "https://pubsub.googleapis.com")
STORAGE = os.environ.get("STORAGE_ENDPOINT", "https://storage.googleapis.com")
TOKEN_URL = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
SEEK_BACK = timedelta(minutes=10)
OUT = Path(os.environ.get("SERVING_OUT", ROOT / "data" / "serving"))
PAGE = Path(__file__).with_name("serving_page.html")  # 폰 화면(F016)
GOLD_PREFIX = os.environ.get("GOLD_PREFIX", "lake/gold/")  # 배치 gold_sync 대상(결정 0028)
HISTORY_DAYS = 7
HISTORY_EVERY = 3600  # 초. 배치(22:30)가 올린 정답을 다시 읽는 주기
PUBLIC_BUCKET = os.environ.get("PUBLIC_BUCKET", "transportacle-public")  # 공개 페이지(F039, 결정 0037). 빈 값이면 안 올림
PUBLIC_EVERY = 120  # 초. live.json 올리는 주기

log = logging.getLogger("serve-live")


class Day:
    """하루치 원본 줄. 같은 (api, 대상, 요청 분)은 처음 것만 남긴다(trip_logic.drop_duplicate_polls와 같은 키)."""

    def __init__(self, service_date, spool=None):
        self.date = service_date
        self.keys, self.lines = set(), []
        self.spool = spool
        self.dup = 0
        self.fresh = False  # 마지막 조회 뒤 3103 위치 줄이 새로 들어왔는가(들어오면 바로 다시 계산)

    def add(self, line, write=True):
        try:
            r = json.loads(line)
            key = (r["api"], tl.target_of(r), r["requested_at"][:16])
            day = datetime.fromisoformat(r["requested_at"]).astimezone(KST).date()
        except (ValueError, TypeError, KeyError, AttributeError):
            return False
        if day != self.date:
            return False
        if key in self.keys:
            self.dup += 1
            return False
        self.keys.add(key)
        self.lines.append((r["requested_at"], line))
        self.fresh = self.fresh or tl.is_route_location(r)
        if write and self.spool:
            self.spool.parent.mkdir(parents=True, exist_ok=True)
            with open(self.spool, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        return True

    def sorted_lines(self):
        return [line for _, line in sorted(self.lines, key=lambda x: tl.to_ms(x[0]))]


def snapshot(res):
    """대조용 한 줄: 기준 시각과 편 번호(trip_key → trip_no), 탈 확률."""
    return {"as_of": res["as_of"], "trips": {x["trip_key"]: x["trip_no"] for x in res["trips"]},
            "p_board": {x["trip_key"]: x["p_board"] for x in res["trips"] if x["p_board"] is not None},
            # 화면 도착 시각 대조용(결정 0036): [표시 분, 출처, stationSeq, ETA 표 분]
            "arrive": {x["trip_key"]: [x.get("arrive_min"), x.get("arrive_source"), x["station_seq"], x["eta_min"]]
                       for x in res["trips"] if x.get("arrive_min") is not None}}


class Gcp:
    """메타데이터 서버 토큰으로 부르는 REST(표준 라이브러리). 시험에서는 엔드포인트를 가짜 서버로 바꾼다."""

    def __init__(self):
        self._token, self._exp = None, 0

    def token(self):
        if os.environ.get("GOOGLE_OAUTH_ACCESS_TOKEN"):
            return os.environ["GOOGLE_OAUTH_ACCESS_TOKEN"]
        if time.time() > self._exp - 60:
            req = urllib.request.Request(TOKEN_URL, headers={"Metadata-Flavor": "Google"})
            with urllib.request.urlopen(req, timeout=10) as r:
                body = json.load(r)
            self._token, self._exp = body["access_token"], time.time() + body["expires_in"]
        return self._token

    def call(self, url, body=None, timeout=30, raw=False):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers={"Authorization": f"Bearer {self.token()}",
                                                              "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            content = r.read()
        return content if raw else json.loads(content or b"{}")

    def pull(self, n=500):
        body = self.call(f"{PUBSUB}/v1/{SUBSCRIPTION}:pull", {"maxMessages": n}, timeout=60)
        return body.get("receivedMessages", [])

    def ack(self, ids):
        for i in range(0, len(ids), 1000):
            self.call(f"{PUBSUB}/v1/{SUBSCRIPTION}:acknowledge", {"ackIds": ids[i:i + 1000]})

    def seek(self, when):
        self.call(f"{PUBSUB}/v1/{SUBSCRIPTION}:seek",
                  {"time": when.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")})

    def put_public(self, name, body):
        """공개 버킷에 JSON 객체를 올린다(F039). 캐시하지 않게 cacheControl을 같이 쓴다."""
        b = "transportacle-part"
        meta = json.dumps({"name": name, "cacheControl": "no-cache, max-age=0", "contentType": "application/json"})
        data = (f"--{b}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{meta}\r\n"
                f"--{b}\r\nContent-Type: application/json\r\n\r\n").encode() + body + f"\r\n--{b}--\r\n".encode()
        req = urllib.request.Request(f"{STORAGE}/upload/storage/v1/b/{PUBLIC_BUCKET}/o?uploadType=multipart", data=data,
                                     headers={"Authorization": f"Bearer {self.token()}",
                                              "Content-Type": f"multipart/related; boundary={b}"})
        with urllib.request.urlopen(req, timeout=20) as r:
            r.read()

    def gold_object(self, path):
        """gold 객체 바이트. 없으면 None."""
        name = urllib.parse.quote(GOLD_PREFIX + path, safe="")
        try:
            return self.call(f"{STORAGE}/storage/v1/b/{BUCKET}/o/{name}?alt=media", timeout=60, raw=True)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise

    def archive_lines(self, service_date):
        """당일(KST)에 걸친 UTC 날짜 폴더 두 곳의 보관 파일 줄."""
        start = datetime(service_date.year, service_date.month, service_date.day, tzinfo=KST).astimezone(UTC)
        for d in sorted({start.date(), (start + timedelta(days=1)).date()}):
            token = None
            while True:
                q = {"prefix": f"{ARCHIVE_PREFIX}{d.isoformat()}/"} | ({"pageToken": token} if token else {})
                page = self.call(f"{STORAGE}/storage/v1/b/{BUCKET}/o?{urllib.parse.urlencode(q)}")
                for item in page.get("items", []):
                    name = urllib.parse.quote(item["name"], safe="")
                    yield from self.call(f"{STORAGE}/storage/v1/b/{BUCKET}/o/{name}?alt=media", timeout=60,
                                         raw=True).decode("utf-8").splitlines()
                token = page.get("nextPageToken")
                if not token:
                    break


def history_rows(table, stop_id):
    """정답 표에서 3103 목표 정류장 '정답' 행만 [{date, at(KST HH:MM), y}](F035). y=1이 만석.
    F027b부터 다른 노선 행도 있다(9100·3202도 화랑공원이 목표). route_id가 없는 옛 파일은 3103만 있다."""
    out = []
    for r in table.to_pylist():
        if r.get("route_id", int(tl.ROUTE_ID)) != int(tl.ROUTE_ID):
            continue
        if r["status"] != "정답" or r["target_stop_id"] != stop_id or r["target_first_at"] is None:
            continue
        out.append({"date": r["service_date"].isoformat(),
                    "at": r["target_first_at"].astimezone(KST).strftime("%H:%M"), "y": int(r["y"])})
    return sorted(out, key=lambda x: (x["date"], x["at"]))


def load_history(gcp, today, stop_id, days=HISTORY_DAYS):
    """오늘 전 days일의 배치 정답(gold/live_label). 파일이 없는 날은 건너뛰고, 오류면 None(화면은 실시간만)."""
    import pyarrow.parquet as pq
    loaded, trips = [], []
    try:
        for k in range(days, 0, -1):
            d = (today - timedelta(days=k)).isoformat()
            raw = gcp.gold_object(f"live_label/service_date={d}/labels.parquet")
            if raw is not None:
                loaded.append(d)
                trips += history_rows(pq.read_table(io.BytesIO(raw)), stop_id)
    except Exception as e:  # noqa: BLE001 — 기록 화면 때문에 실시간을 멈추지 않는다
        log.warning("history load failed: %s", e)
        return None
    return {"days": loaded, "trips": trips}


def restore(day, gcp):
    """재시작 복구: 스풀 → 버킷 보관 → 구독 되감기. 반환: 단계별 새 줄 수."""
    n_spool = 0
    if day.spool and day.spool.exists():
        n_spool = sum(day.add(line, write=False) for line in day.spool.read_text(encoding="utf-8").splitlines())
    n_archive = sum(day.add(line) for line in gcp.archive_lines(day.date))
    gcp.seek(datetime.now(UTC) - SEEK_BACK)
    return {"spool": n_spool, "archive": n_archive}


def drain(day, gcp, rollover):
    """구독에서 한 번 끌어와 넣고 ack. 다른 날 줄이 오면 rollover(새 날짜)를 부른다. 반환: (받은 수, 새 줄 수)."""
    msgs = gcp.pull()
    new = 0
    for m in msgs:
        line = base64.b64decode(m["message"].get("data", "")).decode("utf-8")
        try:
            d = datetime.fromisoformat(json.loads(line)["requested_at"]).astimezone(KST).date()
        except (ValueError, TypeError, KeyError):
            continue
        if d > day.date:
            day = rollover(d)
        new += day.add(line)
    if msgs:
        gcp.ack([m["ackId"] for m in msgs])
    return len(msgs), new, day


class Api:
    """조회 HTTP API(F015). GET /: 폰 화면(F016), /state: 최신 lookup 결과 JSON, /health.
    VM 안(127.0.0.1)에서만 열고, 폰은 Tailscale 사설망(tailscale serve)으로만 들어온다(결정 0029)."""

    def __init__(self, host, port):
        self.body = b'{"as_of": null}'
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.split("?")[0]
                ctype = "application/json; charset=utf-8"
                if path == "/state":
                    body, code = api.body, 200
                elif path == "/":
                    body, code, ctype = PAGE.read_bytes(), 200, "text/html; charset=utf-8"
                elif self.path == "/health":
                    body, code = b'{"ok": true}', 200
                else:
                    body, code = b'{"error": "not found"}', 404
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass

        self.server = ThreadingHTTPServer((host, port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--every", type=int, default=60, help="새 3103 위치 줄이 없어도 다시 계산하는 주기(초)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    import eta_recent as er
    import feature_rules as fr
    import live_lookup as lk
    import public_summary as ps
    import serve_predict as sp

    bundle = sp.Bundle()
    gcp = Gcp()
    started = time.monotonic()

    def new_day(d):
        return Day(d, OUT / "spool" / f"{d.isoformat()}.jsonl")

    day = new_day(datetime.now(KST).date())
    counts = restore(day, gcp)
    log.info("restored %s lines=%d seconds=%.1f", counts, len(day.lines), time.monotonic() - started)
    api = Api(args.host, args.port)
    last = 0.0
    hist, hist_key, force, recent = None, None, False, None
    pub_last, last_lag = 0.0, None
    offday = lambda d: bool(bundle.cal[d]["is_offday"]) if d in bundle.cal else d.weekday() >= 5
    while True:
        got, new, day = drain(day, gcp, new_day)
        key = (day.date, int(time.monotonic() // HISTORY_EVERY))
        if key != hist_key:
            hist_key, hist = key, load_history(gcp, day.date, fr.TARGET_STOP_ID)
            recent = er.load(gcp.gold_object, day.date, offday, routes={int(tl.ROUTE_ID)})  # 화면 도착 시각(결정 0036). 실패하면 None → ETA 표
            force = True
        if day.fresh or force or time.monotonic() - last >= args.every:
            by_line = day.fresh  # 새 3103 위치 줄로 다시 계산할 때만 지연을 남긴다
            last, day.fresh, force = time.monotonic(), False, False
            res = lk.lookup(day.sorted_lines(), bundle, recent)
            res["eta_recent_days"] = recent.days if recent is not None else None
            res["history"] = hist
            res["serving"] = {"lines": len(day.lines), "dup": day.dup,
                              "at": datetime.now(KST).isoformat(timespec="milliseconds")}
            body = json.dumps(res, ensure_ascii=False, default=str)
            api.body = body.encode("utf-8")
            OUT.mkdir(parents=True, exist_ok=True)
            tmp = OUT / "state.json.tmp"
            tmp.write_text(body, encoding="utf-8")
            os.replace(tmp, OUT / "state.json")
            if res["as_of"]:
                (OUT / "snapshots").mkdir(parents=True, exist_ok=True)
                with open(OUT / "snapshots" / f"{day.date.isoformat()}.jsonl", "a", encoding="utf-8") as f:
                    f.write(json.dumps(snapshot(res), ensure_ascii=False) + "\n")
            lag = None  # 수집기 수신 → 이 계산 끝(초). Grafana 서빙 지연(F034)
            if by_line and res.get("last_line") and res["last_line"].get("received_at"):
                lag = (datetime.now(KST) - datetime.fromisoformat(res["last_line"]["received_at"])).total_seconds()
            log.info("state as_of=%s trips=%d lines=%d dup=%d lag_s=%s", res["as_of"], res["counts"]["trips"],
                     len(day.lines), day.dup, "na" if lag is None else f"{lag:.2f}")
            last_lag = lag if lag is not None else last_lag
            if PUBLIC_BUCKET and time.monotonic() - pub_last >= PUBLIC_EVERY:
                pub_last = time.monotonic()
                body = json.dumps(ps.live(res, len(day.lines), day.dup, last_lag), ensure_ascii=False).encode("utf-8")
                threading.Thread(target=publish_public, args=(gcp, body), daemon=True).start()
        if not got:
            time.sleep(1)


def publish_public(gcp, body):
    """live.json 올리기(F039). 실패해도 서빙은 계속한다."""
    try:
        gcp.put_public("live.json", body)
    except Exception as e:  # noqa: BLE001 — 공개 페이지는 부가 기능
        log.warning("public live.json upload failed: %s", e)


if __name__ == "__main__":
    main()
