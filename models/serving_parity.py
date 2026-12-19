"""5-3a-4 학습·서빙 특징 일치 자동 비교 (설계 docs/design/0002-live-prediction-serving.md).

    uv run --group model models/serving_parity.py [날짜=2026-09-09]

학습 쪽: features_base의 3103 화랑공원 행(날짜 하루). 서빙 쪽: 같은 편의 silver 방문을 방문당 관측 1건(시각 = 도착 + 60초,
도착이 없으면 도착, 출발 우선)으로 바꿔 serve_predict의 편 상태 규칙에 넣고, 목표 도착 시각 - lead 시각의 상태로 features_at을 부른다.
- (가) te는 날짜 묶음을 뺀 학습 값이 아니라 te_*_t 조회 값끼리 비교한다(양쪽 모두 같은 조회표).
- (나) 날씨는 학습과 같은 도착 시각의 정시 값을 양쪽에 넣는다.
- (다) lead_min은 학습 쪽 무작위 배정 값을 양쪽에 넣는다(ETA는 비교하지 않는다).
- (라) 27개 전부, 허용오차 1e-9, 결측 위치 같음. 불일치가 1개 이상이거나 비교 행이 대상 행 수와 다르면 종료 코드 1(결정 0013 5).
features_full.parquet은 후보 칸·표본만 있어(3103 화랑 87행) 전체 행이 있는 features_base를 쓴다.
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import feature_rules as fr  # noqa: E402
import serve_predict as sp  # noqa: E402

BASE = (ROOT / "data/lake/work/features_base.parquet").as_posix()
LEAD_FULL = (ROOT / "data/lake/work/lead_seats_full.parquet").as_posix()
SILVER = fr.SILVER_VISITS
LEADS = [5, 10, 15, 20, 30, 45]
TOL = 1e-9
OUT = ROOT / "data/lake/gold/model_compare"
KST = fr.KST


def lead_pairs(con, day):
    """학습 쪽 seat_tL·rem_tL·hw_tL·pseat_tL(F038). attach_leads와 같은 규칙: 같은 키가 여러 번이면 빈 값."""
    gap = {r[0] for r in con.sql(f"DESCRIBE SELECT * FROM read_parquet('{LEAD_FULL}')").fetchall()} >= {"hw_t5", "pseat_t5"}
    cols = ", ".join(f"seat_t{t}, rem_t{t}" + (f", hw_t{t}, pseat_t{t}" if gap else "") for t in LEADS)
    df = con.sql(f"""SELECT vehicle_key, start_min, count(*) OVER (PARTITION BY vehicle_key, start_min) AS k, {cols}
                     FROM read_parquet('{LEAD_FULL}') WHERE service_date = '{day}' AND route_id = {sp.ROUTE}
                     AND stop_index = {sp.TARGET}""").df()
    out = {}
    for row in df.itertuples(index=False):
        for t in LEADS:
            have = ("seat", "rem", "hw", "pseat") if gap else ("seat", "rem")
            vals = [getattr(row, f"{c}_t{t}") if row.k == 1 and c in have else np.nan for c in ("seat", "rem", "hw", "pseat")]
            out[(int(row.vehicle_key), int(row.start_min), t)] = tuple(vals)
    return out


def visit_obs(v):
    """방문 1건 -> 관측 1건. 시각 = 출발, 출발이 없으면 도착(HEAD lead_time known_at과 같은 규칙). 정류장 순번은 stop_sequence(응답 stationSeq와 같은 척도)."""
    arr, dep = v["arrival_time"], v["departure_time"]
    if not pd.isna(dep):
        t = pd.Timestamp(dep)
    elif not pd.isna(arr):
        t = pd.Timestamp(arr)
    else:
        return []
    remain = v["remain_seat_after"]
    return [(t.tz_convert(KST).to_pydatetime(), "obs", {
        "routeId": sp.ROUTE, "vehId": int(v["vehicle_key"]), "stationId": int(v["stop_id"]),
        "stationSeq": int(v["stop_sequence"]), "remainSeatCnt": None if pd.isna(remain) else int(remain)})]


def learning_features(r, lead, seat, rem, b, hw=np.nan, pseat=np.nan):
    feats = {"start_min": float(r.start_min), "stop_index": float(sp.TARGET),
             "univ_week": np.nan if pd.isna(r.univ_week) else float(r.univ_week),
             "is_bridge": float(r.is_bridge), "is_labor_day": float(r.is_labor_day), "is_year_end": float(r.is_year_end),
             "days_before_break": float(r.days_before_break), "days_after_break": float(r.days_after_break),
             "ev_transit": float(r.ev_transit), "ev_snow": float(r.ev_snow),
             "rain_mm": float(r.rain_mm), "temp_c": np.nan if pd.isna(r.temp_c) else float(r.temp_c),
             "snow_cm": float(r.snow_cm), "cap": float(b.cap[int(r.vehicle_key)]),
             "seat_lead": np.nan if pd.isna(seat) else float(seat), "rem_lead": np.nan if pd.isna(rem) else float(rem),
             "lead_min": float(lead), "dtype": r.dtype, "univ_state": r.univ_state,
             "hw_lead": np.nan if pd.isna(hw) else float(hw), "pseat_lead": np.nan if pd.isna(pseat) else float(pseat)}
    keys = {"te_l0": (sp.ROUTE, sp.TARGET_ID), "te_b0": (sp.ROUTE, sp.TARGET_ID, r.slot),
            "te_b1": (sp.ROUTE, sp.TARGET_ID, r.slot, r.dtype), "te_stop": (sp.TARGET_ID, r.slot)}
    for name, key in keys.items():
        n, pos = b.te[name].get(key, (0, 0.0))
        feats[name] = fr.te_value(pos, n, b.g)
        feats[name + "_n"] = float(n)
    return feats


def same(a, c):
    if isinstance(a, str) or isinstance(c, str):
        return a == c
    if pd.isna(a) and pd.isna(c):
        return True
    if pd.isna(a) or pd.isna(c):
        return False
    return abs(float(a) - float(c)) <= TOL


def main(day):
    b = sp.Bundle()
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    base = con.sql(f"""SELECT * FROM read_parquet('{BASE}') WHERE service_date = '{day}'
                       AND route_id = {sp.ROUTE} AND stop_id = {sp.TARGET_ID}""").df()
    vis = con.sql(f"""SELECT trip_key, vehicle_key, stop_index, stop_id, stop_sequence, arrival_time, departure_time,
                      remain_seat_after FROM read_parquet('{SILVER}') WHERE service_date = '{day}' AND route_id = {sp.ROUTE}""").df()
    leads = lead_pairs(con, day)
    trips = {k: g.sort_values("stop_sequence") for k, g in vis.groupby("trip_key")}
    rng = np.random.default_rng(0)
    pick = rng.choice(LEADS, len(base))  # 학습(train_final)과 같은 무작위 배정 방식
    report = {f: 0 for f in b.cols}
    rows_ok, causes, examples = 0, {}, []
    for i, r in enumerate(base.itertuples(index=False)):
        lead = int(pick[i])
        seat, rem, hw, pseat = leads.get((int(r.vehicle_key), int(r.start_min), lead), (np.nan,) * 4)
        learn = learning_features(r, lead, seat, rem, b, hw, pseat)
        # 같은 차량·출발 분의 편 찾기(silver 방문)
        cand = [k for k, g in trips.items() if (g.vehicle_key == r.vehicle_key).any()
                and (g[g.stop_index == sp.TARGET].shape[0] == 1)]
        match = None
        for k in cand:
            g = trips[k]
            dep = g.departure_time.dropna()  # 편 시작 = 편 최소 출발 시각(HEAD features 규칙)
            if not len(dep):
                continue
            d0 = pd.Timestamp(dep.min()).tz_convert(KST)
            if d0.hour * 60 + d0.minute == r.start_min:
                match = k
                break
        if match is None:
            causes["silver 편 대응 없음"] = causes.get("silver 편 대응 없음", 0) + 1
            continue
        g = trips[match]
        tgt = g[g.stop_index == sp.TARGET].iloc[0]
        t_arr = pd.Timestamp(tgt.arrival_time).tz_convert(KST).to_pydatetime()
        t_cut = t_arr - pd.Timedelta(minutes=lead)
        # F038: 앞차를 찾도록 같은 노선 모든 편의 방문을 시각 순으로 넣는다(대상 편은 전과 같은 관측)
        obs = sorted([o for _, v in vis.iterrows() for o in visit_obs(v) if o[0] <= t_cut], key=lambda o: o[0])
        rep = sp.Replay(b)
        for t, _, bus in obs:
            rep.feed(t, [bus])
        trip = rep.cur.get(int(r.vehicle_key))
        if trip is None or trip.start is None:
            causes["서빙: 편 첫 정류장 미관측(T 이전)"] = causes.get("서빙: 편 첫 정류장 미관측(T 이전)", 0) + 1
            continue
        serve, why = sp.features_at(b, trip, lead, wx_time=t_arr, others=rep.trips + list(rep.cur.values()))
        if serve is None:
            causes[f"서빙: {why}"] = causes.get(f"서빙: {why}", 0) + 1
            continue
        rows_ok += 1
        bad = [f for f in b.cols if not same(learn[f], serve[f])]
        for f in bad:
            report[f] += 1
        if bad and len(examples) < 6:
            examples.append({"vehicle": int(r.vehicle_key), "lead": lead, "bad": bad,
                             "learn": {f: learn[f] for f in bad}, "serve": {f: serve[f] for f in bad}})
    mism = {f: n for f, n in report.items() if n}
    ok = not mism and rows_ok == len(base)  # 판정(결정 0013 5): 불일치 0 AND 비교 행 = 대상 행
    result = {"day": day, "base_rows": len(base), "compared_rows": rows_ok, "features": len(b.cols),
              "mismatch_by_feature": mism, "not_compared": causes, "examples": examples,
              "status": "일치" if ok else "불일치 또는 비교 행 부족"}
    print(result["status"], "| 비교 행", rows_ok, "/", len(base), "| 불일치 특징", mism, "| 비교 못 한 사유", causes)
    for ex in examples[:6]:
        print(ex)
    return result, (0 if ok else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    from runlog import run, save_result  # logs/runs/에 시작·종료·시간·최대 메모리

    day = sys.argv[1] if len(sys.argv) > 1 else "2026-09-09"
    with run("serving_parity"):
        result, code = main(day)
        save_result(OUT / f"serving_parity_{day}.json", result, inputs=[Path(BASE), Path(LEAD_FULL)])
    sys.exit(code)
