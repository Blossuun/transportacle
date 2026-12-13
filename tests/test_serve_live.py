import base64
import json
import sys
import tempfile
import unittest
from datetime import UTC, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "models"))
import serve_live as sl  # noqa: E402


def line(api, target, at):
    key = "routeId" if api == "location" else "stationId"
    return json.dumps({"api": api, "params": {key: target}, "requested_at": at, "status": 200, "body": "{}"})


class FakeGcp:
    def __init__(self, archive=(), msgs=()):
        self.archive, self.msgs, self.acked, self.seeks = list(archive), list(msgs), [], []

    def archive_lines(self, d):
        return iter(self.archive)

    def seek(self, when):
        self.seeks.append(when)

    def pull(self, n=500):
        out, self.msgs = self.msgs[:n], self.msgs[n:]
        return [{"ackId": str(i), "message": {"data": base64.b64encode(m.encode()).decode()}} for i, m in enumerate(out)]

    def ack(self, ids):
        self.acked += ids


D = date(2026, 12, 13)
A = line("location", "216000107", "2026-12-13T19:00:05.100+09:00")
B = line("arrival", "204000060", "2026-12-13T19:00:05.300+09:00")
C = line("location", "216000107", "2026-12-13T19:01:05.100+09:00")
OTHER = line("location", "200000337", "2026-12-13T19:00:05.200+09:00")


class ServeLiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.spool = Path(self.tmp.name) / "spool.jsonl"

    def tearDown(self):
        self.tmp.cleanup()

    def test_duplicates_and_other_days_are_dropped(self):
        day = sl.Day(D, self.spool)
        self.assertTrue(day.add(A))
        self.assertFalse(day.add(A))
        self.assertTrue(day.add(OTHER))  # 다른 노선은 다른 키
        self.assertFalse(day.add(line("location", "216000107", "2026-12-14T19:00:05+09:00")))
        self.assertEqual((len(day.lines), day.dup), (2, 1))

    def test_sorted_by_requested_at(self):
        day = sl.Day(D)
        for x in (C, B, A):
            day.add(x)
        self.assertEqual(day.sorted_lines(), [A, B, C])

    def test_restart_restores_same_lines_and_seeks_back(self):
        first = sl.Day(D, self.spool)
        _, _, first = sl.drain(first, FakeGcp(msgs=[A, B, A]), None)
        again = sl.Day(D, self.spool)
        gcp = FakeGcp(archive=[A, C])
        counts = sl.restore(again, gcp)
        self.assertEqual(counts, {"spool": 2, "archive": 1})
        self.assertEqual(again.sorted_lines(), [A, B, C])
        self.assertEqual(len(gcp.seeks), 1)

    def test_fresh_only_for_3103_location(self):
        day = sl.Day(D)
        day.add(B)
        self.assertFalse(day.fresh)
        day.add(OTHER)
        self.assertFalse(day.fresh)
        day.add(A)
        self.assertTrue(day.fresh)

    def test_api_serves_latest_state(self):
        import urllib.request
        api = sl.Api("127.0.0.1", 0)
        api.body = b'{"as_of": "x"}'
        port = api.server.server_port
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/state") as r:
            self.assertEqual(json.loads(r.read()), {"as_of": "x"})
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as r:
            self.assertIn("text/html", r.headers["Content-Type"])
            self.assertIn("탈 확률", r.read().decode("utf-8"))
        api.server.shutdown()
        api.server.server_close()

    def test_drain_acks_all_and_rolls_over(self):
        days = []

        def roll(d):
            days.append(d)
            return sl.Day(d)

        gcp = FakeGcp(msgs=[A, line("location", "216000107", "2026-12-14T16:00:05+09:00")])
        got, new, day = sl.drain(sl.Day(D), gcp, roll)
        self.assertEqual((got, new, day.date, days), (2, 2, date(2026, 12, 14), [date(2026, 12, 14)]))
        self.assertEqual(len(gcp.acked), 2)


if __name__ == "__main__":
    unittest.main()


class HistoryTest(unittest.TestCase):
    """F035: 최근 정답 읽기."""

    @staticmethod
    def parquet(rows):
        import io

        import pyarrow as pa
        import pyarrow.parquet as pq
        buf = io.BytesIO()
        pq.write_table(pa.Table.from_pylist(rows), buf)
        return buf.getvalue()

    def rows(self, d):
        from datetime import datetime
        at = datetime(d.year, d.month, d.day, 11, 5, tzinfo=UTC)  # 20:05 KST
        base = {"service_date": d, "target_first_at": at}
        return [base | {"status": "정답", "target_stop_id": 206000544, "y": 1},
                base | {"status": "정답", "target_stop_id": 206000543, "y": 0},   # 다른 정류장
                base | {"status": "관측 없음", "target_stop_id": 206000544, "y": None}]

    def test_only_target_stop_labels_and_missing_days_skipped(self):
        today = date(2026, 12, 14)
        objs = {"live_label/service_date=2026-12-11/labels.parquet": self.parquet(self.rows(date(2026, 12, 11)))}

        class G:
            def gold_object(self, path):
                return objs.get(path)
        h = sl.load_history(G(), today, 206000544)
        self.assertEqual(h, {"days": ["2026-12-11"], "trips": [{"date": "2026-12-11", "at": "20:05", "y": 1}]})

    def test_bucket_error_gives_none(self):
        class G:
            def gold_object(self, path):
                raise OSError("network")
        self.assertIsNone(sl.load_history(G(), date(2026, 12, 14), 206000544))
