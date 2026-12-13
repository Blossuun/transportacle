"""수집기 실패 처리 규칙(결정 0026 결정 2, F031): 가짜 API·Pub/Sub 서버로 재시도·분류·발행 보류를 확인한다."""
import json
import logging
import os
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
import collect  # noqa: E402

OK_BODY = json.dumps({"response": {"msgHeader": {"resultCode": 0}, "msgBody": {}}})
KEY_ERROR_BODY = json.dumps({"response": {"msgHeader": {"resultCode": 30}}})


class Fake(BaseHTTPRequestHandler):
    plan = {}       # api 경로 → 응답 순서 [("ok"|"500"|"400"|"code"|"slow")]
    calls = {}
    pubsub_up = True
    published = []

    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0].strip("/")
        n = Fake.calls.get(path, 0)
        Fake.calls[path] = n + 1
        seq = Fake.plan.get(path, ["ok"])
        mode = seq[min(n, len(seq) - 1)]
        if mode == "slow":
            time.sleep(1.5)
            return self.reply(200, OK_BODY)
        status, body = {"ok": (200, OK_BODY), "500": (500, "err"), "400": (400, "bad"),
                        "code": (200, KEY_ERROR_BODY)}[mode]
        self.reply(status, body)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not Fake.pubsub_up:
            return self.reply(503, "{}")
        Fake.published += body["messages"]
        self.reply(200, json.dumps({"messageIds": ["1"] * len(body["messages"])}))


class CollectFailureRules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Fake.plan, Fake.calls, Fake.pubsub_up, Fake.published = {}, {}, True, []
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.saved = (collect.BASE_URL, collect.FETCH_TIMEOUT, collect.RETRY_TIMEOUT, collect.RETRY_DELAYS)
        collect.BASE_URL = self.base + "/"
        collect.FETCH_TIMEOUT, collect.RETRY_TIMEOUT, collect.RETRY_DELAYS = 0.5, 0.5, (0, 0)
        self.log = logging.getLogger(f"test.{self.id()}")
        self.log.propagate = False
        self.log.setLevel(logging.DEBUG)
        self.events = []
        handler = logging.Handler()
        handler.emit = lambda r: self.events.append((r.levelname, r.getMessage(), getattr(r, "data", {})))
        self.log.addHandler(handler)

    def tearDown(self):
        collect.BASE_URL, collect.FETCH_TIMEOUT, collect.RETRY_TIMEOUT, collect.RETRY_DELAYS = self.saved
        self.tmp.cleanup()

    def path(self, api):
        return next(p for a, p, _ in collect.TARGETS if a == api).strip("/")

    def run_once(self, publish=None):
        return {r["api"]: r for r in collect.collect_once("k", self.out, "test", publish, self.log)}

    def test_5xx_and_timeout_retry_twice_then_gap(self):
        Fake.plan = {self.path("location"): ["500"], self.path("arrival"): ["slow"]}
        recs = self.run_once()
        self.assertEqual(Fake.calls[self.path("location")], 3)
        self.assertEqual(Fake.calls[self.path("arrival")], 3)
        self.assertEqual(recs["location"]["attempts"], 3)
        self.assertEqual(collect.classify(recs["location"]), "retry")
        self.assertEqual(collect.classify(recs["arrival"]), "retry")
        self.assertEqual(sum(1 for e in self.events if e[1] == "retry"), 4)
        lines = next(self.out.glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)  # 그 분은 최종 응답만, 공백으로 남는다

    def test_retry_recovers(self):
        Fake.plan = {self.path("location"): ["500", "ok"]}
        recs = self.run_once()
        self.assertIsNone(collect.classify(recs["location"]))
        self.assertEqual(recs["location"]["attempts"], 2)
        self.assertNotIn("attempts", recs["arrival"])

    def test_4xx_and_result_code_not_retried(self):
        Fake.plan = {self.path("location"): ["400"], self.path("arrival"): ["code"]}
        recs = self.run_once()
        self.assertEqual(Fake.calls[self.path("location")], 1)
        self.assertEqual(Fake.calls[self.path("arrival")], 1)
        self.assertEqual(collect.classify(recs["location"]), "client")
        self.assertEqual(collect.classify(recs["arrival"]), "result_code")
        self.assertFalse(any(e[1] == "retry" for e in self.events))

    def test_retry_skipped_when_minute_budget_spent(self):
        Fake.plan = {self.path("location"): ["500"]}
        saved = collect.MINUTE_BUDGET
        collect.MINUTE_BUDGET = 0.1
        try:
            recs = self.run_once()
        finally:
            collect.MINUTE_BUDGET = saved
        self.assertEqual(Fake.calls[self.path("location")], 1)
        self.assertNotIn("attempts", recs["location"])

    def test_targets_default_without_file(self):
        self.assertEqual(collect.load_targets(self.out / "none.json"), collect.DEFAULT_TARGETS)

    def test_targets_file_keeps_3103_first_and_collects_all(self):
        conf = self.out / "targets.json"
        conf.write_text(json.dumps({"location": ["200000337", "216000107", "224000067"],
                                    "arrival": ["206000544", "204000060"]}), encoding="utf-8")
        targets = collect.load_targets(conf)
        self.assertEqual([t[2] for t in targets], [{"routeId": "216000107"}, {"routeId": "200000337"},
                                                   {"routeId": "224000067"}, {"stationId": "204000060"},
                                                   {"stationId": "206000544"}])
        saved, collect.TARGETS = collect.TARGETS, targets
        try:
            recs = collect.collect_once("k", self.out / "raw", "test", None, self.log)
        finally:
            collect.TARGETS = saved
        self.assertEqual(sorted(collect.target_of(r) for r in recs),
                         sorted(next(iter(t[2].values())) for t in targets))
        lines = next((self.out / "raw").glob("*.jsonl")).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 5)

    def test_pubsub_pending_then_resent(self):
        env = {"PUBSUB_ENDPOINT": self.base, "GOOGLE_OAUTH_ACCESS_TOKEN": "t",
               "PUBSUB_PENDING": str(self.out / "pending.jsonl")}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            publish = collect.make_pubsub_publisher(self.log, "projects/p/topics/t")
            Fake.pubsub_up = False
            self.run_once(publish)
            self.run_once(publish)
            pending = self.out / "pending.jsonl"
            self.assertEqual(len(pending.read_text(encoding="utf-8").splitlines()), 4)
            self.assertEqual(sum(1 for e in self.events if e[1] == "pubsub_publish_failed" and e[0] == "ERROR"), 4)
            Fake.pubsub_up = True
            self.run_once(publish)
            self.assertFalse(pending.exists())
            self.assertEqual(len(Fake.published), 6)
            sent = [json.loads(__import__("base64").b64decode(m["data"])) for m in Fake.published]
            self.assertEqual(len({(r["api"], r["requested_at"]) for r in sent}), 6)
            publish.flush()
            counts = next(e[2] for e in self.events if e[1] == "pubsub_counts")
            self.assertEqual(counts, {"published": 2, "failed": 4, "resent": 4})
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


if __name__ == "__main__":
    unittest.main()
