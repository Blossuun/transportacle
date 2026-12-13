import json
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import trip_logic as T  # noqa: E402

MINUTE = 60 * 1000


def obs(veh, minute, seq, seat=40):
    return {"veh_id": veh, "event_ms": minute * MINUTE, "station_seq": seq,
            "station_id": 1000 + seq, "remain_seat": seat, "state_cd": 0}


def run(sequence):
    state, events = None, []
    for item in sequence:
        state, new, _ = T.step(state, item)
        events += new
    return state, events


class StepTest(unittest.TestCase):
    def test_first_observation_starts_partial_trip(self):
        _, events = run([obs("a", 0, 12)])
        self.assertEqual([(e["event_type"], e["partial"]) for e in events], [("trip_start", True)])

    def test_skipped_stops_are_interpolated(self):
        _, events = run([obs("a", 0, 30), obs("a", 2, 33)])
        passed = [e for e in events if e["event_type"] == "stop_passed"]
        self.assertEqual([e["station_seq"] for e in passed], [31, 32, 33])
        self.assertEqual([e["estimated"] for e in passed], [True, True, False])
        self.assertTrue(passed[0]["event_ms"] < passed[1]["event_ms"] < passed[2]["event_ms"])
        self.assertEqual(passed[2]["remain_seat"], 40)

    def test_drop_of_one_is_jitter(self):
        state, events = run([obs("a", 0, 30), obs("a", 1, 29), obs("a", 2, 30)])
        self.assertEqual(state["trip_no"], 1)
        self.assertEqual([e["event_type"] for e in events], ["trip_start"])

    def test_large_drop_starts_new_trip(self):
        state, events = run([obs("a", 0, 56), obs("a", 1, 1)])
        self.assertEqual(state["trip_no"], 2)
        self.assertEqual([e["event_type"] for e in events], ["trip_start", "trip_end", "trip_start"])

    def test_lost_then_reappeared(self):
        state, _, timer = T.step(None, obs("a", 0, 30))
        state, events = T.on_timer(state, "a", timer)
        self.assertEqual([(e["event_type"], e["event_ms"]) for e in events], [("lost", 0)])
        state, events, _ = T.step(state, obs("a", 12, 31))
        self.assertEqual(events[0]["event_type"], "reappeared")
        self.assertEqual(events[0]["gap_ms"], 12 * MINUTE)

    def test_gap_marks_lost_even_without_timer(self):
        _, events = run([obs("a", 0, 30), obs("a", 12, 31)])
        kinds = [e["event_type"] for e in events]
        self.assertEqual(kinds, ["trip_start", "lost", "reappeared", "stop_passed"])
        self.assertEqual(events[1]["event_ms"], 0)

    def test_timer_then_gap_gives_same_events(self):
        state, first, timer = T.step(None, obs("a", 0, 30))
        state, lost = T.on_timer(state, "a", timer)
        _, rest, _ = T.step(state, obs("a", 12, 31))
        _, by_gap = run([obs("a", 0, 30), obs("a", 12, 31)])
        self.assertEqual([e["event_id"] for e in first + lost + rest], [e["event_id"] for e in by_gap])

    def test_collector_gap_is_marked(self):
        _, events = run([obs("a", 0, 30), obs("a", 12, 31), obs("b", 20, 30), obs("b", 40, 31)])
        polls = [m * MINUTE for m in list(range(0, 3)) + list(range(10, 13)) + list(range(20, 41))]
        marked = {(e["veh_id"], e["event_type"]): e["collector_gap"] for e in T.mark_collector_gaps(events, polls)
                  if e["event_type"] in ("lost", "reappeared")}
        self.assertEqual(marked, {("a", "lost"): True, ("a", "reappeared"): True,
                                  ("b", "lost"): False, ("b", "reappeared"): False})

    def test_lost_after_last_poll_is_unknown(self):
        state, _, timer = T.step(None, obs("a", 0, 30))
        _, lost = T.on_timer(state, "a", timer)
        self.assertTrue(T.mark_collector_gaps(lost, [0, MINUTE])[0]["collector_gap"])

    def test_stale_timer_does_nothing(self):
        state, _, timer = T.step(None, obs("a", 0, 30))
        state, _, _ = T.step(state, obs("a", 3, 30))
        _, events = T.on_timer(state, "a", timer)
        self.assertEqual(events, [])


class MultiRouteTest(unittest.TestCase):
    """다노선 수집(F026): 다른 노선 줄이 섞여도 3103 줄은 남고, 3103 관측만 나온다."""

    def line(self, api, target, at, route=216000107):
        key = "routeId" if api == "location" else "stationId"
        body = {"response": {"msgBody": {"busLocationList": {"routeId": route, "vehId": 1, "stationSeq": 31}}}}
        return json.dumps({"api": api, "params": {key: str(target)}, "requested_at": at,
                           "status": 200, "body": json.dumps(body)})

    def test_duplicate_key_includes_target(self):
        at = "2026-12-13T19:00:05+09:00"
        lines = [self.line("location", 200000337, at, 200000337), self.line("location", 216000107, at),
                 self.line("location", 216000107, at)]
        kept, stats = T.drop_duplicate_polls(lines)
        self.assertEqual(len(kept), 2)
        self.assertEqual(stats["중복 제거"], {"location": 1})

    def test_other_route_location_gives_no_observation(self):
        other = json.loads(self.line("location", 200000337, "2026-12-13T19:00:05+09:00", 200000337))
        mine = json.loads(self.line("location", 216000107, "2026-12-13T19:00:05+09:00"))
        self.assertEqual(T.observations(other), [])
        self.assertEqual(len(T.observations(mine)), 2)


class RealDataTest(unittest.TestCase):
    """data/raw에 수집 기록이 있으면 규칙이 기본 성질을 지키는지 본다."""

    @classmethod
    def setUpClass(cls):
        files = sorted((ROOT / "data" / "raw").glob("*.jsonl"))
        if not files:
            raise unittest.SkipTest("data/raw 없음")
        cls.records = [json.loads(line) for f in files for line in f.open(encoding="utf-8")]
        cls.events = T.replay(cls.records)

    def test_event_ids_are_unique(self):
        counts = Counter(e["event_id"] for e in self.events)
        self.assertEqual([k for k, n in counts.items() if n > 1], [])

    def test_passages_move_forward_within_trip(self):
        by_trip = defaultdict(list)
        for e in self.events:
            if e["event_type"] == "stop_passed":
                by_trip[e["veh_id"], e["trip_no"]].append(e)
        for trip in by_trip.values():
            seqs = [e["station_seq"] for e in trip]
            times = [e["event_ms"] for e in trip]
            self.assertEqual(seqs, sorted(seqs))
            self.assertEqual(times, sorted(times))


if __name__ == "__main__":
    unittest.main()
