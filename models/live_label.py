"""실시간 정답 기록 (TASKS S-4, 설계 docs/design/0008-live-label.md, 결정 0017).

    uv run --group model models/live_label.py [--date YYYY-MM-DD ...] [--redo]

편(serve_predict.responses()·Replay로 나눈 편) 하나마다 정답 한 행을 만든다. 노선마다 따로 한다(F027b).
- 목표: 노선의 핵심 정류장(stop_map.json routes[r].key_stop, 3103은 화랑공원 stop_index 25·stationSeq 34).
- 앞 값: 목표를 처음 관측한 응답 이전, 목표 순번보다 앞선 관측(silver에 없는 지점 포함) 가운데 순번이 가장 큰 것의
  remainSeatCnt. 그 순번이 board_min_seq(목표 앞 실제 정류장 3개 중 첫 순번, 3103은 31) 미만이면 '승차 정류장 미관측'.
  silver 정류장만 쓰면 고속도로 구간 노선(5100·7800 등)은 빈자리 편이 5분 규칙에 걸려 만석 편만 남는다(findings F027b).
- y = 앞 값 <= 1 (status = '정답'일 때만). 제외 사유는 status에 남긴다. 목표 자신의 값은 진단 열로만 둔다.
- trip_key: 3103은 "날짜:차량:편"(예측 기록과 같은 키), 다른 노선은 "날짜:노선:차량:편".
- 입력: data/lake/raw/live_vm/YYYY-MM-DD.jsonl(또는 --raw-dir 아래 날짜 폴더의 *.jsonl),
  data/lake/gold/prediction_m2/service_date=D/rows.parquet(없으면 has_prediction=False). 네트워크 호출 없음.
- 출력: data/lake/gold/live_label/service_date=D/labels.parquet, summary.json(마지막에 쓴다).
"""
import argparse
import json
import os
import sys
from collections import Counter, namedtuple
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import eta_recent as er  # noqa: E402
import predict_daily as pdl  # noqa: E402
import serve_predict as sp  # noqa: E402
import trip_logic as tl  # noqa: E402
from runlog import KST, run, save_result  # noqa: E402

OUT = ROOT / "data/lake/gold/live_label"
ROUTE = int(sp.ROUTE_ID)  # 3103
MIN_TRIPS = 10  # 5-3a-3(c) 편 수 기준
Obs = namedtuple("Obs", "t idx seq rem")
Target = namedtuple("Target", "route stop idx seq board_min")
COLUMNS = ["service_date", "route_id", "veh", "trip_no", "trip_key", "target_stop_id", "target_stop_index", "status", "y",
           "seat_before", "before_stop_index", "before_station_seq", "before_at", "target_first_at", "target_last_at",
           "gap_sec", "n_target", "seat_target_first", "seat_target_last", "max_station_seq", "has_prediction"]


class _StopMapOnly:
    """Replay가 쓰는 번들 자리. 정류장 매핑만 있다(모델·ETA는 쓰지 않는다)."""

    def __init__(self, stop_map):
        self.stop_map = stop_map


class LabelReplay(sp.Replay):
    """Replay와 같은 편 분할을 쓰고, 편마다 관측 (시각, 정류장 index, stationSeq, remainSeatCnt) 목록을 남긴다."""

    def __init__(self, stop_map, route=ROUTE):
        super().__init__(_StopMapOnly(stop_map), every=False, route=route)
        self.obs = {}  # (veh, trip_no) -> [Obs] (시간순)

    def _evaluate(self, trip, t, idx, veh):
        return "정답 전용", None

    def feed(self, t, buses):
        super().feed(t, buses)  # 편 상태(seat, obs, target_seen)는 부모가 갱신한다
        for bus in buses:
            veh, seq = sp._int(bus.get("vehId")), sp._int(bus.get("stationSeq"))
            if veh is None or seq is None:
                continue
            sid = sp._int(bus.get("stationId"))
            idx = self.b.stop_map.get(sid) if sid is not None else None
            trip = self.cur[veh]
            self.obs.setdefault((veh, trip.no), []).append(Obs(t, idx, seq, sp._int(bus.get("remainSeatCnt"))))
        return []


def load_stop_map():
    """노선 → (정류장 → stop_index, 목표). 서빙용 stop_map.json(build_stop_map)을 쓴다: 배치 VM에 silver를 올리지 않기 위해(F010).
    편 시작 규칙(Replay)도 이 파일을 읽으므로 없으면 실패한다."""
    if not sp.STOP_MAP.exists():
        raise FileNotFoundError(f"{sp.STOP_MAP} 없음. uv run models/build_stop_map.py 로 만든다")
    routes = json.loads(sp.STOP_MAP.read_text(encoding="utf-8")).get("routes") or {}
    if any("board_min_seq" not in v for v in routes.values()) or str(ROUTE) not in routes:
        raise ValueError(f"{sp.STOP_MAP}에 노선별 핵심 정류장(key_stop) 없음. build_stop_map을 다시 돌린다")
    return {int(r): ({int(k): i for k, i in v["stops"].items()}, Target(int(r), v["key_stop"], v["key_index"], v["key_seq"], v["board_min_seq"]))
            for r, v in routes.items()}


def _ms(t):
    return int(t.timestamp() * 1000)


def _utc(t):
    return t.astimezone(UTC)


def _kst(ms):
    return datetime.fromtimestamp(ms / 1000, KST).isoformat(timespec="seconds")


def _polls(lines, route=ROUTE):
    """노선 위치 요청 시각(ms): api=location, 상태 200, 본문 있는 줄(버스 0대 응답 포함). 정렬된 목록."""
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if tl.is_route_location(r, route) and r.get("status") == 200 and r.get("body") and r.get("requested_at"):
            out.append(tl.to_ms(r["requested_at"]))
    return sorted(out)


def _collector_gap(polls, kind, event_ms, gap_ms=0):
    """trip_logic.mark_collector_gaps를 가상 이벤트 하나에 적용한다(설계 0008 선택 4-A)."""
    ev = {"event_type": kind, "event_ms": event_ms, "gap_ms": gap_ms}
    return tl.mark_collector_gaps([ev], polls)[0]["collector_gap"]


def _judge(obs, polls, tg):
    """편 하나의 관측 목록 -> (status, 앞 관측, 목표 첫 관측, 목표 관측 목록). 규칙은 설계 0008 '정답 규칙' 표.
    tg: 노선 목표(Target). 앞 값 구간은 tg.board_min ~ tg.seq − 1(silver에 없는 지점 관측도 쓴다, F027b V3)."""
    target = [o for o in obs if o.idx == tg.idx]
    first = target[0] if target else None
    prior = [o for o in obs if (first is None or o.t < first.t) and o.seq < tg.seq and o.rem is not None]
    before = max(prior, key=lambda o: (o.seq, o.t)) if prior else None
    max_seq = max(o.seq for o in obs)
    if before is None:
        status = "목표 앞 관측 없음"
    elif first is None:
        if max_seq > tg.seq:
            status = "목표 미관측(뒤 정류장 관측)"
        elif _collector_gap(polls, "lost", _ms(max(o.t for o in obs))):
            status = "목표 미도착(수집 공백·종료)"
        else:
            status = "목표 미도착(사라짐)"
    elif before.seq < tg.board_min:
        status = "승차 정류장 미관측"
    else:
        ok_seat = before.rem <= 1  # 예외: 31~33 값이 1석 이하면 공백·미관측이 있어도 정답
        if not ok_seat and _collector_gap(polls, "reappeared", _ms(first.t), gap_ms=_ms(first.t) - _ms(before.t)):
            status = "수집 공백"
        elif not ok_seat and (first.t - before.t).total_seconds() >= tl.LOST_AFTER_MS / 1000:
            status = "사라짐(5분 이상 미관측)"
        else:
            status = "정답"
    return status, before, first, target


def _route_rows(lines, service_date, route, stops, tg):
    """노선 하나 -> (행 목록, responses 통계, 폴링, 공백 구간, label_of 차이 수(3103만 센다))."""
    recs, stats = sp.responses(lines, route=route)
    rep = LabelReplay(stops, route)
    for t, buses in recs:
        rep.feed(t, buses)
    polls = _polls(lines, route)
    gaps = [(a, b) for a, b in zip(polls, polls[1:], strict=False) if b - a > tl.MAX_POLL_GAP_MS]
    rows, label_diff, eta_rows = [], 0, []
    for trip in rep.trips + list(rep.cur.values()):
        obs = rep.obs[(trip.veh, trip.no)]
        status, before, first, target = _judge(obs, polls, tg)
        eta_rows += er.obs_rows(route, trip.veh, trip.no, obs, first, tg.seq, gaps)
        y = int(before.rem <= 1) if status == "정답" else None
        if route == ROUTE and status == "정답" and sp.label_of(trip) != y:
            label_diff += 1
        key = (f"{service_date.isoformat()}:{trip.veh}:{trip.no}" if route == ROUTE
               else f"{service_date.isoformat()}:{route}:{trip.veh}:{trip.no}")
        rows.append({
            "service_date": service_date, "route_id": route, "veh": trip.veh, "trip_no": trip.no, "trip_key": key,
            "target_stop_id": tg.stop, "target_stop_index": tg.idx, "status": status, "y": y,
            "seat_before": before.rem if before else None,
            "before_stop_index": before.idx if before else None,
            "before_station_seq": before.seq if before else None,
            "before_at": _utc(before.t) if before else None,
            "target_first_at": _utc(first.t) if first else None,
            "target_last_at": _utc(target[-1].t) if target else None,
            "gap_sec": (first.t - before.t).total_seconds() if before and first else None,
            "n_target": len(target),
            "seat_target_first": first.rem if first else None,
            "seat_target_last": target[-1].rem if target else None,
            "max_station_seq": max(o.seq for o in obs),
        })
    return rows, stats, polls, gaps, label_diff, eta_rows


def label_day(lines, service_date, stop_map=None, pred_keys=()):
    """하루 원본 -> (노선·편당 1행 DataFrame, 요약 dict, 화면 ETA용 실측 소요 DataFrame(eta_recent.obs_rows)).
    pred_keys: S-2 기록에서 status='예측'인 trip_key 집합.
    요약 맨 위 값은 3103(기존 소비자 호환), 노선별 값은 "노선별"에 둔다."""
    if stop_map is None:
        stop_map = load_stop_map()
    pred_keys = set(pred_keys)
    rows, main, eta_rows = [], None, []
    for route, (stops, tg) in sorted(stop_map.items()):
        r_rows, stats, polls, gaps, label_diff, r_eta = _route_rows(lines, service_date, route, stops, tg)
        rows += r_rows
        eta_rows += r_eta
        if route == ROUTE:
            main = (stats, polls, gaps, label_diff)
    for r in rows:
        r["has_prediction"] = r["trip_key"] in pred_keys
    df = pd.DataFrame(rows, columns=COLUMNS)
    df = df.astype({"route_id": "int64", "veh": "int64", "trip_no": "int32", "target_stop_id": "int64", "target_stop_index": "int32",
                    "max_station_seq": "int32", "has_prediction": bool, "gap_sec": "float64", "status": "object"})
    df = df.astype({c: "Int64" for c in ["seat_before", "before_stop_index", "before_station_seq", "n_target",
                                         "seat_target_first", "seat_target_last"]})
    df["y"] = df["y"].astype("Int8")
    for c in ["before_at", "target_first_at", "target_last_at"]:
        df[c] = pd.to_datetime(df[c], utc=True)
    summary = _summary(df[df.route_id == ROUTE], *main, pred_keys)
    summary["노선별"] = {str(r): {"편 수": len(g), "정답 편 수": int((g.status == "정답").sum()),
                               "y=1 편 수": int(((g.status == "정답") & (g.y == 1)).sum()), "상태별 편 수": _counts(g.status)}
                      for r, g in df.groupby("route_id")}
    eta = pd.DataFrame(eta_rows, columns=er.COLUMNS).astype(
        {"route_id": "int64", "veh": "int64", "trip_no": "int32", "station_seq": "int32", "tod_min": "int16", "minutes": "float32"})
    summary["화면 ETA 실측 행 수"] = len(eta)
    return df, summary, eta


def _f(x):
    return None if x is None or pd.isna(x) else float(x)


def _counts(series):
    return {str(k): int(v) for k, v in sorted(Counter(series.dropna().tolist()).items(), key=lambda kv: str(kv[0]))}


def _summary(df, stats, polls, gaps, label_diff, pred_keys):
    ok = df.status == "정답"
    done = df[ok]
    le1 = df.seat_before.fillna(99) <= 1
    gap = done.gap_sec.dropna()
    diff = (done.seat_before - done.seat_target_first).dropna()
    sub = done[done.seat_target_first.notna()]
    return {
        "입력 줄 제외": dict(stats),
        "폴링 수": len(polls),
        "수집 공백 구간": [[_kst(a), _kst(b)] for a, b in gaps],
        "편 수": len(df),
        "상태별 편 수": _counts(df.status),
        "정답 편 수": int(ok.sum()),
        "정답 붙은 편 수": int((ok & df.has_prediction).sum()),
        "y=1 편 수(정답 행)": int((ok & (df.y == 1)).sum()),
        "제외 상태별 seat_before ≤ 1 편 수": _counts(df.status[~ok & le1]),
        "label_of 차이 편 수": label_diff,
        "예측 편 수": len(pred_keys),
        "예측 편 중 정답 없는 편 수": len(pred_keys - set(done.trip_key)),
        "예측 편 중 라벨 행 없는 편 수": len(pred_keys - set(df.trip_key)),
        "gap_sec 중앙값": _f(gap.median()),
        "gap_sec 최댓값": _f(gap.max()),
        "seat_before − seat_target_first 최소·중앙·최대": [_f(diff.min()), _f(diff.median()), _f(diff.max())],
        "y와 (seat_target_first ≤ 1)이 다른 정답 편 수": int(((sub.y == 1) != (sub.seat_target_first <= 1)).sum()),
        "before_station_seq별 편 수": _counts(df.before_station_seq),
        "n_target별 편 수": _counts(df.n_target),
    }


def labeled_total(exclude=None):
    """정답 붙은 편 수 누적(처리 끝난 날짜 전체). exclude 날짜는 뺀다."""
    total = 0
    for p in OUT.glob("service_date=*/summary.json"):
        if exclude is not None and p.parent.name == f"service_date={exclude.isoformat()}":
            continue
        total += json.loads(p.read_text(encoding="utf-8"))["정답 붙은 편 수"]
    return total


def _raw_files(d, raw_dir=None):
    """날짜 원본 파일 목록: --raw-dir이면 그 아래 날짜 폴더의 *.jsonl(다노선 분할 파일), 아니면 LIVE/날짜.jsonl."""
    if raw_dir is not None:
        return sorted((raw_dir / d.isoformat()).glob("*.jsonl"))
    p = pdl.LIVE / f"{d.isoformat()}.jsonl"
    return [p] if p.exists() else []


def _read_lines(files):
    """여러 파일이면 requested_at 순으로 합친다(중복 폴링 제거가 연속 간격을 보므로). 해석 못 하는 줄은 뒤에 둔다."""
    lines = [ln for f in files for ln in f.read_text(encoding="utf-8").splitlines()]
    if len(files) <= 1:
        return lines

    def at(ln):
        try:
            return tl.to_ms(json.loads(ln)["requested_at"])
        except (ValueError, TypeError, KeyError):
            return float("inf")
    return sorted(lines, key=at)


def process(d, stop_map, raw_dir=None):
    files = _raw_files(d, raw_dir)
    pred_summary = pdl.summary_path(d, pdl.GOLD)
    pred_keys = set()
    if pred_summary.exists():
        pred = pd.read_parquet(pdl.GOLD / f"service_date={d.isoformat()}" / "rows.parquet", columns=["trip_key", "status"])
        pred_keys = set(pred.loc[pred.status == "예측", "trip_key"])
    lines, quality = tl.drop_duplicate_polls(_read_lines(files))  # 원본은 그대로(S-4a)
    df, summ, eta = label_day(lines, d, stop_map, pred_keys)
    out = OUT / f"service_date={d.isoformat()}"
    out.mkdir(parents=True, exist_ok=True)
    summary = out / "summary.json"
    if summary.exists():
        summary.unlink()  # 다시 처리할 때: 행 파일을 바꾸는 동안 처리 끝으로 남지 않게
    tmp = out / "labels.parquet.tmp"
    df.to_parquet(tmp, index=False)
    os.replace(tmp, out / "labels.parquet")
    eta.to_parquet(out / "eta_obs.parquet.tmp", index=False)  # 서빙 화면 도착 시각(eta_recent, 결정 0036)
    os.replace(out / "eta_obs.parquet.tmp", out / "eta_obs.parquet")
    cum = labeled_total(exclude=d) + summ["정답 붙은 편 수"]
    raw_info = ({"raw_file": pdl.rel(files[0]), "raw_sha256": pdl.sha256(files[0])} if len(files) == 1 else
                {"raw_dir": pdl.rel(files[0].parent), "raw_files": len(files)})
    result = {"service_date": d.isoformat(), **raw_info,
              "prediction_summary": pdl.rel(pred_summary) if pred_summary.exists() else None, "원본 품질": quality, **summ,
              "누적 정답 붙은 편 수(실행 시점)": cum, "판정 가능(실행 시점)": cum >= MIN_TRIPS}
    save_result(summary, result, inputs=[*files[:1], *([pred_summary] if pred_summary.exists() else []), out / "labels.parquet"])
    print(f"{d} 편 {summ['편 수']}, 정답 {summ['정답 편 수']}, 정답 붙은 편 {summ['정답 붙은 편 수']}, "
          f"상태별 {summ['상태별 편 수']}", flush=True)
    for r, v in summ["노선별"].items():
        print(f"  {r} 편 {v['편 수']}, 정답 {v['정답 편 수']}, y=1 {v['y=1 편 수']}", flush=True)


def print_table():
    rows = []
    for p in sorted(OUT.glob("service_date=*/summary.json")):
        rows.append((p.parent.name.removeprefix("service_date="), json.loads(p.read_text(encoding="utf-8"))["정답 붙은 편 수"]))
    total = sum(n for _, n in rows)
    print("날짜별 정답 붙은 편 수:", flush=True)
    for d, n in rows:
        print(f"  {d}  {n}", flush=True)
    verdict = "판정 가능" if total >= MIN_TRIPS else f"미달({total}/{MIN_TRIPS})"
    print(f"누적 {total}  {verdict}", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", action="append", type=lambda s: datetime.fromisoformat(s).date(), default=[],
                    help="처리할 날짜(여러 번 줄 수 있음)")
    ap.add_argument("--redo", action="store_true", help="이미 처리한 날짜도 다시 처리한다")
    ap.add_argument("--source", choices=["rsync", "pubsub"], default="rsync",
                    help="원본: rsync(live_vm) 또는 pubsub(predict_daily --source pubsub가 모은 live_pubsub)")
    ap.add_argument("--raw-dir", type=Path, default=None,
                    help="다노선 분할 원본 폴더(그 아래 YYYY-MM-DD/*.jsonl). 주면 예측 기록이 없어도 처리한다(has_prediction=False)")
    a = ap.parse_args()
    pdl.use_source(a.source)

    days = a.date or pdl.live_dates()
    candidates = []
    for d in days:
        if a.raw_dir is None and not pdl.summary_path(d, pdl.GOLD).exists():
            if d in a.date:
                print(f"{d} 예측 기록 없음, 건너뜀", flush=True)
            continue
        if not _raw_files(d, a.raw_dir):
            print(f"{d} 원본 없음, 건너뜀", flush=True)
            continue
        candidates.append(d)
    todo, skipped = pdl.pending(candidates, OUT, a.redo)
    for d in skipped:
        print(f"{d} 건너뜀(이미 처리됨: summary.json 있음)", flush=True)
    if todo:
        stop_map = load_stop_map()
        for d in todo:
            process(d, stop_map, a.raw_dir)
    else:
        print("처리할 날짜 없음", flush=True)
    print_table()


if __name__ == "__main__":
    with run("live_label"):
        main()
