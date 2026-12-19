"""실시간 예측 함수 (TASKS 5-3a-3, 설계 docs/design/0002-live-prediction-serving.md).

    uv run --group model models/serve_predict.py data/raw/2026-12-03.jsonl --from 23:00 --to 23:59

raw 파일의 위치 응답을 시간순으로 읽어 편 상태를 만들고, 편마다 화랑공원남편(목표 정류장) 도착 때
빈자리 1석 이하 확률을 낸다. 편당 한 행(처음으로 ETA 45분 이하이고 예측 가능해진 응답의 수신 시각).
- p_raw: M2 원시 확률, p_cal: 서빙 초기 재보정(seed 21일) 적용 값. 합격은 p_cal로 본다.
- 입력 처리·라벨·제외 사유는 설계 0002의 "입력 처리 규정", "라벨 규칙", "선택 6"을 따른다.
- 결과는 data/lake/gold/model_compare/serve_*.json에 저장하고 logs/runs에 남는다.
"""
import argparse
import json
import os
import sys
from collections import Counter, namedtuple
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import feature_rules as fr  # noqa: E402
import recalibrate  # noqa: E402  재보정 조건 키(condition)와 최소 행 수(MIN_ROWS)
from trip_logic import ROUTE_ID, is_front_start, is_new_trip, is_route_location  # noqa: E402  편 분할 규칙은 trip_logic 한 곳

MODEL_DIR = ROOT / "data/lake/gold/model" / os.environ.get("TRANSPORTACLE_MODEL", "m2")  # F038: m3 비교·전환
CALENDAR = (ROOT / "data/lake/silver/calendar_day/data.parquet").as_posix()
OUT = ROOT / "data/lake/gold/model_compare"
STOP_MAP = ROOT / "data/lake/gold/serving/stop_map.json"  # models/build_stop_map.py가 만든다
TARGET = fr.TARGET_STOP_INDEX
TARGET_ID = fr.TARGET_STOP_ID
MIN_ETA, MAX_ETA = 5, 45
MIN_ETA_N = 5  # ETA 칸 최소 표본(결정 0018). 칸 n이 이보다 작으면 대체한다
ETA_NEIGHBOR = (10, 20, 30)  # 대체 단계: 같은 정류장의 slot ± d분 칸(d 순서대로)
ROUTE = int(ROUTE_ID)
Target = namedtuple("Target", "route stop idx")  # 노선, 핵심 정류장 stationId, silver stop_index(F027c)
MAIN_TARGET = Target(ROUTE, TARGET_ID, TARGET)


def route_targets():
    """노선 → (정류장 → stop_index, Target). stop_map.json routes(build_stop_map, F027b의 key_stop). 3103은 기존 top-level stops."""
    m = json.loads(STOP_MAP.read_text(encoding="utf-8"))
    out = {int(r): ({int(k): i for k, i in v["stops"].items()}, Target(int(r), int(v["key_stop"]), int(v["key_index"])))
           for r, v in (m.get("routes") or {}).items() if "key_stop" in v}
    if ROUTE in out and out[ROUTE][1] != MAIN_TARGET:
        raise ValueError(f"stop_map 3103 핵심 정류장 {out[ROUTE][1]}이 {MAIN_TARGET}과 다름")
    out[ROUTE] = ({int(sid): idx for sid, idx in m["stops"].items()}, MAIN_TARGET)
    return out


class Bundle:
    """서빙에 필요한 산출물을 한 번만 읽는다."""

    def __init__(self):
        self.meta = json.loads((MODEL_DIR / "meta.json").read_text(encoding="utf-8"))
        self.cols = self.meta["features"]
        self.cats = self.meta["categorical"]
        self.model = lgb.Booster(model_file=str(MODEL_DIR / "model.txt"))
        self.g = json.loads((MODEL_DIR / "encodings.json").read_text(encoding="utf-8"))["prior"]
        if not STOP_MAP.exists():
            raise FileNotFoundError(f"{STOP_MAP} 없음. uv run models/build_stop_map.py 로 만든다")
        self.routes = route_targets()  # 노선 → (정류장 → stop_index, Target)
        self.stop_map = self.routes[ROUTE][0]
        self.te = {}
        for name, keys in fr.TE_KEYS.items():
            cols = [k.strip() for k in keys.split(",")]
            # 서빙이 조회하는 te 키는 모두 노선별 목표 정류장 키라 그 행만 읽는다(설계 0012 S-3a-2, F009, F027c)
            filters = [("stop_id", "in", sorted({tg.stop for _, tg in self.routes.values()}))]
            filters += [("route_id", "in", sorted(self.routes))] if "route_id" in cols else []
            df = pd.read_parquet(MODEL_DIR / f"{name}.parquet", filters=filters)
            self.te[name] = {tuple(k): (int(n), float(p)) for *k, n, p in
                             zip(*[df[c] for c in cols], df["n"], df["pos"])}
        cap = pd.read_parquet(MODEL_DIR / "cap.parquet")
        self.cap = dict(zip(cap.vehicle_key.astype(int), cap.cap.astype(float)))
        eta = pd.read_parquet(MODEL_DIR / "eta.parquet")
        route_ids = eta.route_id if "route_id" in eta.columns else [ROUTE] * len(eta)  # F027c 전 표는 3103만
        self.eta = {(int(r), int(s), str(t)): (float(m), int(n)) for r, s, t, m, n in
                    zip(route_ids, eta.stop_index, eta.slot, eta.eta_min, eta.n)}  # (노선, 정류장, 칸) -> (분 중앙값, 표본 n)
        vals = {}  # (노선, 정류장) -> n >= MIN_ETA_N 칸 분 값들
        for (r, s, _), (m, n) in self.eta.items():
            if n >= MIN_ETA_N:
                vals.setdefault((r, s), []).append(m)
        self.eta_stop = {k: float(np.median(v)) for k, v in vals.items()}  # 대체 마지막 단계
        cal = duckdb.sql(f"SELECT * FROM read_parquet('{CALENDAR}')").df()
        cal["date"] = pd.to_datetime(cal["date"]).dt.date
        self.cal = {r["date"]: r for r in cal.to_dict("records")}
        self.weather = {tm: (rn, ta, snow) for tm, rn, ta, snow in fr.load_weather()}
        seed = pd.read_parquet(MODEL_DIR / "recalib_seed.parquet")
        self.seed = seed
        self._iso = {}

    def recal(self, cond):
        """서빙 초기 재보정: 같은 조건 행이 MIN_ROWS 이상이면 조건별, 아니면 seed 전체(설계 0002 선택 5)."""
        if cond not in self._iso:
            same = self.seed[self.seed.cond == cond]
            src = same if len(same) >= recalibrate.MIN_ROWS else self.seed
            self._iso[cond] = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(src.p, src.y)
        return self._iso[cond]


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _na(v):
    return v is None or (isinstance(v, float) and np.isnan(v))


def _num(v):
    return np.nan if _na(v) else float(v)


def kst_datetime(s):
    """--from/--to 값: ISO 날짜·시각. 시간대가 없으면 KST로 본다."""
    t = datetime.fromisoformat(s)
    return t.replace(tzinfo=fr.KST) if t.tzinfo is None else t.astimezone(fr.KST)


def responses(lines, t_from=None, t_to=None, route=ROUTE_ID):
    """raw 줄 -> (KST 수신 시각, 노선 버스 목록) 시간순. 입력 처리 규정 1~5. 버린 줄 수를 센다. route: 노선(기본 3103, F027b)."""
    stats = Counter()
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            stats["파싱 실패"] += 1
            continue
        if not isinstance(r, dict) or r.get("api") != "location":
            stats["위치 아님"] += 1
            continue
        if not is_route_location(r, route):  # 다노선 수집(F026): 다른 노선 위치 응답
            stats["다른 노선 위치"] += 1
            continue
        if r.get("status") != 200 or not r.get("body"):
            stats["상태 200 아님 또는 본문 없음"] += 1
            continue
        try:
            msg = (json.loads(r["body"]).get("response") or {}).get("msgBody") or {}
        except (ValueError, AttributeError):
            stats["본문 파싱 실패"] += 1
            continue
        if msg.get("busLocationList") is None:
            stats["버스 목록 없음(버스 0대, 상태 갱신 안 함)"] += 1
            continue
        try:
            t = datetime.fromisoformat(r["requested_at"]).astimezone(fr.KST)
        except (KeyError, TypeError, ValueError):
            stats["수신 시각 없음"] += 1
            continue
        if (t_from and t < t_from) or (t_to and t > t_to):
            stats["시간 범위 밖"] += 1
            continue
        bl = msg["busLocationList"]
        bl = [bl] if isinstance(bl, dict) else (bl if isinstance(bl, list) else [])
        buses = [b for b in bl if isinstance(b, dict) and _int(b.get("routeId")) == int(route)]
        stats["버스 목록 응답"] += 1
        out.append((t, buses))
    out.sort(key=lambda x: x[0])
    return out, stats


@dataclass
class Trip:
    veh: int
    no: int
    seq: int
    first_seq: int | None = None  # 편을 처음 관측한 stationSeq(편 시작 인정 판단용)
    start: datetime | None = None
    obs: dict = field(default_factory=dict)   # 정류장 index -> 관측한 stationSeq
    seat: dict = field(default_factory=dict)  # 정류장 index -> 머문 동안 마지막 remainSeatCnt
    at: dict = field(default_factory=dict)    # 정류장 index -> 처음 본 시각(F038 앞차 간격)
    target_seen: bool = False
    passed: bool = False
    pred: dict | None = None
    reason: str = "관측 없음"


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def eta_lookup(b, idx, t, route=ROUTE):
    """서빙 ETA 조회(결정 0018). 반환: (eta_source, 원래 칸 n, 고른 ETA 분 또는 None).
    칸(n >= MIN_ETA_N) -> 같은 정류장 ±10·±20·±30분 칸(n >= MIN_ETA_N, 양쪽이면 평균) -> 같은 정류장 칸 값 중앙값 -> 없음."""
    slot = fr.slot_of(t)
    cell = b.eta.get((route, idx, slot))
    cell_n = cell[1] if cell else 0
    if cell and cell[1] >= MIN_ETA_N:
        return "칸", cell_n, cell[0]
    m = int(slot[:2]) * 60 + int(slot[3:])
    for d in ETA_NEIGHBOR:
        vals = []
        for mm in (m - d, m + d):
            c = b.eta.get((route, idx, _hhmm(mm))) if 0 <= mm < 1440 else None
            if c and c[1] >= MIN_ETA_N:
                vals.append(c[0])
        if vals:
            return f"인접{d}", cell_n, float(np.mean(vals))
    if (route, idx) in b.eta_stop:
        return "정류장", cell_n, b.eta_stop[(route, idx)]
    return "없음", cell_n, None


def start_rule(route=ROUTE_ID):
    """노선의 편 시작 정류장과 front_max_seq(stop_map.json, build_stop_map이 학습 첫 방문 정류장으로 만든다. F027a)."""
    if not STOP_MAP.exists():
        raise FileNotFoundError(f"{STOP_MAP} 없음. uv run models/build_stop_map.py 로 만든다")
    r = json.loads(STOP_MAP.read_text(encoding="utf-8")).get("routes", {}).get(str(route))
    if r is None:
        raise ValueError(f"{STOP_MAP}에 노선 {route} 시작 규칙 없음. build_stop_map을 다시 돌린다")
    return frozenset(r["start_stops"]), r["front_max_seq"]


class Replay:
    def __init__(self, bundle, every=False, route=ROUTE_ID):
        self.b = bundle
        self.route = int(route)
        self.start_stops, self.front_max_seq = start_rule(route)
        routes = getattr(bundle, "routes", None)  # 정답 전용 번들(live_label)은 정류장 매핑만 있고 목표는 스스로 판정한다
        self.stops, self.target = routes[self.route] if routes else (bundle.stop_map, MAIN_TARGET)
        self.every = every  # True면 응답마다 닿은 편 전부를 판정한다(record). 기본값은 편당 첫 예측 1회(serve)
        self.cur = {}
        self.trips = []
        self.eta_info = None  # 마지막 _evaluate의 ETA 조회 결과(없으면 None). every=True의 feed가 행에 붙인다

    def _finish(self, trip):
        self.trips.append(trip)

    def feed(self, t, buses):
        touched = {}
        for bus in buses:
            veh, seq = _int(bus.get("vehId")), _int(bus.get("stationSeq"))
            if veh is None or seq is None:
                continue
            sid, remain = _int(bus.get("stationId")), _int(bus.get("remainSeatCnt"))
            trip = self.cur.get(veh)
            if trip is None or is_new_trip(trip.seq, seq):
                if trip is not None:
                    self._finish(trip)
                trip = Trip(veh, 1 if trip is None else trip.no + 1, seq, first_seq=seq)
                self.cur[veh] = trip
            elif seq > trip.seq:
                trip.seq = seq
            idx = self.stops.get(sid) if sid is not None else None
            if idx is not None:
                trip.obs[idx] = seq
                trip.at.setdefault(idx, t)
                if remain is not None:
                    trip.seat[idx] = remain
                trip.target_seen |= idx == self.target.idx
                trip.passed |= idx >= self.target.idx
            if trip.start is None and sid in self.start_stops and is_front_start(trip.first_seq, self.front_max_seq):
                trip.start = t
            touched[veh] = (trip, idx, seq)
        if self.every:
            out = []
            for veh, (trip, idx, seq) in touched.items():
                reason, feats = self._evaluate(trip, t, idx, veh)
                trip.reason = reason or "예측"
                out.append((trip, idx, seq, trip.reason, feats, self.eta_info))
            return out
        rows = []
        for veh, (trip, idx, _seq) in touched.items():
            if trip.pred is None:
                reason, feats = self._evaluate(trip, t, idx, veh)
                trip.reason = reason or "예측"
                if feats is not None:
                    trip.pred = {**feats, "pred_at": t}
                    rows.append(trip)
        return rows

    def _evaluate(self, trip, t, idx, veh):
        b = self.b
        self.eta_info = None  # 조회 전 제외 행은 ETA 열이 null
        if trip.start is None:
            return "편 첫 정류장 미관측", None
        if idx is None:
            return "현재 정류장 미매핑", None
        if trip.passed:
            return "목표 정류장 통과", None
        src, cell_n, eta = eta_lookup(b, idx, t, self.route)
        self.eta_info = {"eta_source": src, "eta_cell_n": cell_n, "eta_min": eta}
        if eta is None:
            return "ETA 키 없음", None
        if eta > MAX_ETA:
            return "ETA 45분 초과", None
        feats, why = features_at(b, trip, max(MIN_ETA, eta), wx_time=t, target=self.target,
                                 others=self.trips + list(self.cur.values()))
        return (None, feats) if feats is not None else (why, None)


def _pass_time(o, i):
    """편 o가 정류장 i를 지난 시각. 본 적 없으면 앞뒤로 본 정류장 시각을 정류장 수로 선형 보간(둘 다 있을 때만)."""
    if i in o.at:
        return o.at[i]
    lo = max((k for k in o.at if k < i), default=None)
    hi = min((k for k in o.at if k > i), default=None)
    if lo is None or hi is None:
        return None
    return o.at[lo] + (o.at[hi] - o.at[lo]) * ((i - lo) / (hi - lo))


def gap_at(trip, i, others):
    """F038: 정류장 i를 이 편 바로 앞서 지난 편(앞차)과의 간격(분)과 앞차 빈자리(그 정류장, 없으면 그 앞 마지막 값).
    학습(lead_time.build_lead hw·pseat)과 같은 정의. 앞차가 없으면 (nan, nan)."""
    me = trip.at.get(i)
    if me is None:
        return np.nan, np.nan
    best = None
    for o in others:
        if o is trip:
            continue
        ti = _pass_time(o, i)
        if ti is not None and ti < me and (best is None or ti > best[0]):
            best = (ti, o)
    if best is None:
        return np.nan, np.nan
    ti, o = best
    seat = o.seat.get(i)
    if seat is None:
        before = [k for k in o.seat if k < i]
        seat = o.seat[max(before)] if before else None
    return (me - ti).total_seconds() / 60.0, np.nan if seat is None else float(seat)


def features_at(b, trip, lead, wx_time, target=MAIN_TARGET, others=()):
    """편 상태와 도착까지 남은 분(lead)으로 특징 27개(+F038 앞차 2개)를 만든다. 제외 판정은 하지 않는다. 사유가 있으면 (None, 사유).
    wx_time: 날씨를 고를 시각(서빙은 수신 시각, 5-3a-4 비교는 도착 시각). target: 노선·목표 정류장(F027c).
    others: 같은 노선의 다른 편들(앞차 찾기). 모델이 쓰지 않으면(M2) 값은 무시된다."""
    known = [(i, trip.seat[i]) for i, s in trip.obs.items() if s < trip.seq and i < target.idx and i in trip.seat]
    if not known:
        return None, "확정 정류장 없음"
    last_i, seat_lead = max(known)
    rem_lead = target.idx - last_i - 1
    veh = trip.veh
    if veh not in b.cap:
        return None, "cap 없음"
    cal = b.cal.get(trip.start.date())
    if cal is None:
        return None, "달력 행 없음"
    slot = fr.slot_of(trip.start)
    dtype = fr.dtype_of(bool(cal["is_offday"]), int(cal["dow"]), bool(cal["is_holiday"]))
    univ_state = cal["univ_state"]
    days_before = cal["days_before_long_break"]
    days_after = cal["days_after_long_break"]
    ev_transit = bool(cal["ev_bus_strike"] or cal["ev_subway_disruption"] or cal["ev_rail_disruption"])
    rain, temp, snow = b.weather.get(fr.weather_hour_key(wx_time), (0.0, None, 0.0))
    feats = {
        "start_min": float(fr.start_min_of(trip.start)), "stop_index": float(target.idx),
        "univ_week": _num(cal["univ_week"]), "is_bridge": float(cal["is_bridge"]),
        "is_labor_day": float(cal["is_labor_day"]), "is_year_end": float(cal["is_year_end"]),
        "days_before_break": float(fr.BREAK_DEFAULT if _na(days_before) else days_before),
        "days_after_break": float(fr.BREAK_DEFAULT if _na(days_after) else days_after),
        "ev_transit": float(ev_transit), "ev_snow": float(cal["ev_snow"]),
        "rain_mm": float(rain), "temp_c": np.nan if temp is None else float(temp), "snow_cm": float(snow),
        "cap": float(b.cap[veh]), "seat_lead": float(seat_lead), "rem_lead": float(rem_lead),
        "lead_min": float(lead), "dtype": dtype, "univ_state": univ_state,
    }
    feats["hw_lead"], feats["pseat_lead"] = gap_at(trip, last_i, others)
    r, sid = target.route, target.stop
    keys = {"te_l0": (r, sid), "te_b0": (r, sid, slot), "te_b1": (r, sid, slot, dtype), "te_stop": (sid, slot)}
    for name, key in keys.items():
        n, pos = b.te[name].get(key, (0, 0.0))
        feats[name] = fr.te_value(pos, n, b.g)
        feats[name + "_n"] = float(n)
    return feats, None


def _model_frame(X, b):
    """학습과 같은 열 순서(meta.json features)와 범주 목록으로 맞춘다."""
    X = X[b.cols].copy()
    for c, cats in b.cats.items():
        X[c] = pd.Categorical(X[c], categories=cats)
    return X


def label_of(trip):
    """라벨: 목표 정류장 도착 시 seat_before(목표 앞 마지막 값) <= 1. 도착 전이거나 값이 없으면 None."""
    if not trip.target_seen:
        return None
    before = [(i, s) for i, s in trip.seat.items() if i < TARGET]
    if not before:
        return None
    return int(max(before)[1] <= 1)


def brier(p, y):
    p, y = np.asarray(p, dtype=float), np.asarray(y, dtype=float)
    return round(float(np.mean((p - y) ** 2)), 8) if len(p) else None


def serve(lines, t_from=None, t_to=None, bundle=None):
    b = bundle or Bundle()
    recs, stats = responses(lines, t_from, t_to)
    rep = Replay(b)
    pred_trips = []
    for t, buses in recs:
        pred_trips += rep.feed(t, buses)
    for trip in list(rep.cur.values()):
        rep._finish(trip)
    rep.cur = {}
    rows = []
    if pred_trips:
        X = pd.DataFrame([t.pred for t in pred_trips])
        p_raw = b.model.predict(_model_frame(X, b))
        conds = recalibrate.condition(X).to_numpy()
        p_cal = np.array([b.recal(c).predict([p])[0] for c, p in zip(conds, p_raw)])
        for trip, pr, pc, c in zip(pred_trips, p_raw, p_cal, conds):
            f = trip.pred
            rows.append({"veh": trip.veh, "trip_no": trip.no, "trip_start": trip.start.isoformat(),
                         "pred_at": f["pred_at"].isoformat(), "lead_min": f["lead_min"],
                         "p_raw": round(float(pr), 6), "p_cal": round(float(pc), 6),
                         "te_b1": round(f["te_b1"], 6), "cond": str(c), "y": label_of(trip)})
    assert len({(r["veh"], r["trip_no"]) for r in rows}) == len(rows), "편당 한 행이 아님"
    assert all(0 <= r["p_raw"] <= 1 and 0 <= r["p_cal"] <= 1 for r in rows), "확률이 0~1 밖"
    labeled = [r for r in rows if r["y"] is not None]
    reasons = Counter(t.reason for t in rep.trips if t.pred is None)
    summary = {
        "입력 줄 제외": dict(stats),
        "편 수(관측)": len(rep.trips),
        "편 시작 확인": sum(t.start is not None for t in rep.trips),
        "예측 편 수(편당 1행)": len(rows),
        "라벨 있는 예측 편 수": len(labeled),
        "정답 없는 예측 편 수": len(rows) - len(labeled),
        "Brier(p_cal)": brier([r["p_cal"] for r in labeled], [r["y"] for r in labeled]),
        "Brier(p_raw, 참고)": brier([r["p_raw"] for r in labeled], [r["y"] for r in labeled]),
        "Brier(te_b1, 기준선)": brier([r["te_b1"] for r in labeled], [r["y"] for r in labeled]),
        "제외 사유(예측 안 된 편, 마지막 판정)": dict(reasons),
    }
    if len(labeled) < 10:
        verdict = "보류(라벨 있는 편 10 미만)"
    else:
        verdict = "합격" if summary["Brier(p_cal)"] < summary["Brier(te_b1, 기준선)"] else "불합격"
    summary["판정"] = verdict
    for r in rows:
        r["pred_at"] = str(r["pred_at"])
        r["trip_start"] = str(r["trip_start"])
    return {"summary": summary, "rows": rows}


def _calibrate(b, conds, p):
    """조건별 재보정(serve와 같은 규칙: recal(cond).predict)."""
    out = np.empty(len(p), dtype="float64")
    for c in np.unique(conds):
        m = conds == c
        out[m] = b.recal(c).predict(p[m])
    return out


RECORD_COLUMNS = ["service_date", "route_id", "pred_at", "veh", "trip_no", "trip_key", "trip_start", "target_stop_id",
                  "target_stop_index", "cur_stop_index", "station_seq", "status", "lead_min", "seat_lead", "rem_lead",
                  "p_raw_rt", "p_cal_rt", "p_raw", "p_cal", "te_b1", "cond", "wx_missing",
                  "eta_source", "eta_cell_n", "eta_min",  # ETA 조회 출처·칸 n·고른 ETA(결정 0018, 설계 0009)
                  "p_raw_live", "p_cal_live", "wx_live_hour"]  # 그 시각까지 받은 당일 날씨로 낸 확률(F011, 결정 0033)


def record(lines, bundle, service_date, route=ROUTE):
    """하루 원본을 응답마다 재생해 (응답 × 닿은 편)당 한 행을 만든다(설계 0007 선택 6·10, 열 표). route: 노선(F027c).
    행은 확률("예측") 또는 제외 사유다. 확률은 관측 날씨 값(p_raw·p_cal)과 날씨를 결측 규칙으로 바꾼 값(p_raw_rt·p_cal_rt)을 둘 다 낸다.
    p_*_live: 원본의 날씨 줄(api=kma_asos)에서 그 수신 시각까지 받은 날씨(fr.weather_as_of), 없으면 결측 규칙. 서빙이 보여 주는 값.
    정답(y)은 넣지 않는다. 반환: (rows DataFrame, 요약 dict)."""
    b = bundle
    lines = list(lines)
    seen = fr.live_weather(lines)
    recs, stats = responses(lines, route=route)
    rep = Replay(b, every=True, route=route)
    tg = rep.target
    out = []  # 행마다 dict (feats는 확률 계산 뒤 지운다)
    resp_bus = resp_rec = resp_prob = 0
    for resp_no, (t, buses) in enumerate(recs):
        resp_bus += bool(buses)
        items = rep.feed(t, buses)
        resp_rec += bool(items)
        resp_prob += any(item[3] == "예측" for item in items)
        for trip, idx, seq, status, feats, eta in items:
            out.append({"resp": resp_no, "trip": trip, "t": t, "idx": idx, "seq": seq, "status": status,
                        "feats": feats, "wx_missing": fr.weather_hour_key(t) not in b.weather, "eta": eta})
    assert len({(r["resp"], r["trip"].veh, r["trip"].no) for r in out}) == len(out), "응답 안 편당 한 행이 아님"

    prob = [i for i, r in enumerate(out) if r["status"] == "예측"]
    probs = {k: np.full(len(out), np.nan) for k in ("p_raw", "p_cal", "p_raw_rt", "p_cal_rt", "p_raw_live", "p_cal_live")}
    conds = np.empty(len(out), dtype=object)
    live = [fr.weather_as_of(seen, r["t"]) for r in out]
    if prob:
        X = pd.DataFrame([out[i]["feats"] for i in prob])
        X_rt = X.assign(rain_mm=0.0, snow_cm=0.0, temp_c=np.nan)  # 실시간 결측 규칙(결정 0011): 비 0·적설 0·기온 NaN
        wx = [live[i][1] if live[i] else (0.0, None, 0.0) for i in prob]
        X_live = X.assign(rain_mm=[w[0] for w in wx], snow_cm=[w[2] for w in wx],
                          temp_c=[np.nan if w[1] is None else w[1] for w in wx])
        c = recalibrate.condition(X).to_numpy()
        p_raw = b.model.predict(_model_frame(X, b))
        p_raw_rt = b.model.predict(_model_frame(X_rt, b))
        p_raw_live = b.model.predict(_model_frame(X_live, b))
        vals = {"p_raw": p_raw, "p_raw_rt": p_raw_rt, "p_cal": _calibrate(b, c, p_raw), "p_cal_rt": _calibrate(b, c, p_raw_rt),
                "p_raw_live": p_raw_live, "p_cal_live": _calibrate(b, c, p_raw_live)}
        idx = np.array(prob)
        for k, v in vals.items():
            assert np.all((v >= 0) & (v <= 1)), f"{k}가 0~1 밖"
            probs[k][idx] = v
        conds[idx] = c

    rows = []
    for i, r in enumerate(out):
        trip, f, ok = r["trip"], r["feats"] or {}, r["status"] == "예측"
        e = r["eta"] or {}  # ETA 조회를 한 행만 값이 있다(편 미관측·매핑 실패 등 조회 전 제외는 null)
        rows.append({
            "service_date": service_date, "route_id": tg.route, "pred_at": r["t"].astimezone(UTC), "veh": trip.veh,
            "trip_no": trip.no, "trip_key": (f"{service_date.isoformat()}:{trip.veh}:{trip.no}" if tg.route == ROUTE  # live_label과 같은 키
                                             else f"{service_date.isoformat()}:{tg.route}:{trip.veh}:{trip.no}"),
            "trip_start": trip.start.astimezone(UTC) if trip.start else None,
            "target_stop_id": tg.stop, "target_stop_index": tg.idx, "cur_stop_index": r["idx"],
            "station_seq": r["seq"], "status": r["status"],
            "lead_min": f.get("lead_min") if ok else np.nan, "seat_lead": f.get("seat_lead") if ok else np.nan,
            "rem_lead": f.get("rem_lead") if ok else np.nan,
            "p_raw_rt": probs["p_raw_rt"][i], "p_cal_rt": probs["p_cal_rt"][i],
            "p_raw": probs["p_raw"][i], "p_cal": probs["p_cal"][i],
            "te_b1": f.get("te_b1", np.nan) if ok else np.nan, "cond": conds[i], "wx_missing": r["wx_missing"],
            "eta_source": e.get("eta_source"), "eta_cell_n": e.get("eta_cell_n"), "eta_min": _num(e.get("eta_min")),
            "p_raw_live": probs["p_raw_live"][i], "p_cal_live": probs["p_cal_live"][i],
            "wx_live_hour": live[i][0] if live[i] else None,
        })
    df = pd.DataFrame(rows, columns=RECORD_COLUMNS)
    df = df.astype({"route_id": "int64", "veh": "int64", "trip_no": "int32", "target_stop_id": "int64", "target_stop_index": "int32",
                    "station_seq": "int32", "cur_stop_index": "Int32", "wx_missing": bool, "eta_cell_n": "Int32"})
    looked = df.eta_source.notna()  # ETA 조회를 한 행
    alt = looked & ~df.eta_source.isin(["칸", "없음"])  # 대체 행(결정 0018 선택 3·5)
    is_prob = df.status == "예측"
    thin = {(r["idx"], fr.slot_of(r["t"])) for r in out if r["eta"] and 1 <= r["eta"]["eta_cell_n"] < MIN_ETA_N}
    summary = {
        "ETA 최소 표본": MIN_ETA_N,
        "대체 확률 행 수": int((alt & is_prob).sum()),
        "대체 확률 행 비율": round(float((alt & is_prob).sum()) / len(prob), 6) if len(prob) else None,
        "대체 행 수(전체 상태)": int(alt.sum()),
        "ETA 출처별 행 수": dict(Counter(df.eta_source[looked])),
        "ETA 출처별 확률 행 수": dict(Counter(df.eta_source[looked & is_prob])),
        "표본 부족 칸 수(이날 조회)": len(thin),
        "입력 줄 제외": dict(stats),
        "버스 응답 수": resp_bus,
        "기록 응답 수": resp_rec,
        "확률 행 있는 응답 수": resp_prob,
        "행 수": len(df),
        "확률 행 수": len(prob),
        "편 수": int(df.trip_key.nunique()) if len(df) else 0,
        "제외 사유별 행 수": dict(Counter(df.status)),
        "날씨 결측 행 수": int((df.wx_missing & (df.status == "예측")).sum()),
        "날씨 결측 행 수(전체)": int(df.wx_missing.sum()),
        "당일 날씨 없는 확률 행 수": int((df.wx_live_hour.isna() & is_prob).sum()),
        "달력 제외 행 수": int((df.status == "달력 행 없음").sum()),
    }
    return df, summary


def record_routes(lines, bundle, service_date):
    """하루 원본을 노선마다 record()로 처리한다(F027c). 반환: ({노선: rows}, {노선: 요약}).
    3103이 실패하면 예외를 그대로 올린다. 다른 노선은 실패해도 나머지를 계속하고 요약에 {"실패": 사유}를 남긴다."""
    lines = list(lines)
    frames, summaries = {}, {}
    for route in sorted(bundle.routes):
        try:
            frames[route], summaries[route] = record(lines, bundle, service_date, route)
        except Exception as e:
            if route == ROUTE:
                raise
            summaries[route] = {"실패": f"{type(e).__name__}: {e}"}
    return frames, summaries


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("raw")
    ap.add_argument("--from", dest="t_from", type=kst_datetime, help="예: 2026-12-03T23:00")
    ap.add_argument("--to", dest="t_to", type=kst_datetime, help="예: 2026-12-03T23:59:59")
    a = ap.parse_args()
    lines = Path(a.raw).read_text(encoding="utf-8").splitlines()
    result = serve(lines, a.t_from, a.t_to)
    print(json.dumps(result["summary"], ensure_ascii=False, indent=1))
    print("편별 표(처음 30행):")
    for r in result["rows"][:30]:
        print(r["veh"], r["trip_no"], r["trip_start"][11:19], r["pred_at"][11:19], r["lead_min"],
              round(r["p_raw"], 4), round(r["p_cal"], 4), r["te_b1"], r["y"], r["cond"])
    from runlog import save_result
    fmt = lambda t: t.strftime("%H%M%S") if t else "all"  # noqa: E731
    tag = f"{Path(a.raw).stem}_{fmt(a.t_from)}_{fmt(a.t_to)}"
    save_result(OUT / f"serve_{tag}.json", result, inputs=[Path(a.raw)] + [MODEL_DIR / "model.txt"])


if __name__ == "__main__":
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("serve_predict"):
        main()
