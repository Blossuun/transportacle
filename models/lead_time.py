"""실시간 예측(M2)을 도착 몇 분 전에 할 수 있나 (TASKS 3-4).

    uv run --group model models/lead_time.py lead      # 도착 T분 전 빈자리 특징(1~8월, 수 분)
    uv run --group model models/lead_time.py eval      # T별 LightGBM 학습·평가(검증 기간)
    uv run --group model models/lead_time.py lead full # 최종 모델(3-6)용 1~10월, 평소 감소 전체 OOF + 실시간용 표 저장
    uv run --group model models/lead_time.py gap       # F038 앞차 간격 특징 비교(시험 창, lead full 뒤)

- seat_tT: 이 정류장 도착 T분 전까지 지난 정류장들의 마지막 빈자리. 실시간에서는 "지금 버스 빈자리"이고
  도착까지 T분 남았다는 뜻이다. 정거장 수(seat_k3)보다 실제 사용(시각 기준)과 맞는다.
- 같은 특징 표(features_val), 같은 모델 설정(compare.py)으로 T만 바꿔 비교한다. 시험 기간은 쓰지 않는다.
- rem_tT, drop_tT(3-4b): 그 빈자리를 본 정류장과 내 정류장 사이 정류장 수, 그 정류장들의 평소 좌석 감소 합
  (1~6월 노선×정류장×출발 10분 평균). 실시간에서도 버스 위치와 노선표로 알 수 있다.
"""
import json
import sys
import time
from pathlib import Path

import duckdb
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data/lake/work"
VISITS = (ROOT / "data/lake/silver/stop_visit/*/*.parquet").as_posix()
LEAD = WORK / "lead_seats.parquet"
LEAD_FULL = WORK / "lead_seats_full.parquet"
MODEL_DIR = ROOT / "data/lake/gold/model/m2"
LEADS = [5, 10, 15, 20, 30, 45]
DROP_TRAIN_END = "2026-07-01"  # 평소 좌석 감소는 검증 창의 학습 기간에서만
EXTRA = ["rem", "drop", "hw", "pseat"]  # 3-4b: 남은 정류장 수, 평소 좌석 감소 합. F038: 앞차 간격(분), 앞차 빈자리


def build_lead(end="2026-08-31", drop_end=DROP_TRAIN_END, out=LEAD, save_drop=None):
    """seat_tT = 도착 T분 전까지 '출발을 마친'(태그가 끝난) 앞 정류장의 마지막 빈자리.

    12-05 검증에서 도착 시각 기준 창은 그 정류장 태그가 끝나기 전 값을 쓸 수 있음을 발견해(troubleshooting #37)
    출발 시각(없으면 도착 시각) 기준 ASOF 조인으로 바꿨다. 앞 정류장의 출발은 이 정류장 도착보다 앞서므로 자기 값은 들어오지 않는다.
    """
    con = duckdb.connect((WORK / "features.duckdb").as_posix())
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET memory_limit = '12GB'")
    con.execute("SET preserve_insertion_order = false")
    # 3-4b: 정류장별 평소 좌석 감소(앞 정류장 빈자리 - 이 정류장 빈자리, 태그 없으면 0). 학습 기간(7월 전)만으로 계산
    # 하루 중 10분 칸(0~143). 12-06 전에는 날짜까지 들어간 time_bucket이라 칸이 편 하나였다(troubleshooting #40)
    slot = "(hour(trip_start + INTERVAL 9 HOUR) * 60 + minute(trip_start + INTERVAL 9 HOUR)) // 10"
    con.execute(f"""CREATE OR REPLACE TABLE lead_v AS
      SELECT service_date, route_id, vehicle_key, stop_index, stop_id, trip_key, arrival_time, departure_time, remain_seat_after,
             min(departure_time) OVER (PARTITION BY trip_key) AS trip_start,
             last_value(remain_seat_after IGNORE NULLS) OVER (PARTITION BY trip_key ORDER BY stop_index
                 ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_seat,
             last_value(arrival_time) OVER (PARTITION BY trip_key ORDER BY stop_index ROWS BETWEEN 3 PRECEDING AND 3 PRECEDING) AS arr_k3
      FROM read_parquet('{VISITS}') WHERE service_date <= '{end}'""")
    # 12-06(troubleshooting #39): 학습 기간 행은 자기 날짜를 뺀 평균(날짜 단위 OOF), 검증 행은 학습 기간 전체 평균
    con.execute(f"""CREATE OR REPLACE TABLE lead_drop_day AS
      SELECT route_id, stop_id, {slot} AS slot, service_date,
             sum(coalesce(prev_seat - remain_seat_after, 0)) AS s, count(*) AS n
      FROM lead_v WHERE service_date < '{drop_end}' GROUP BY ALL""")
    con.execute("""CREATE OR REPLACE TABLE lead_drop AS
      SELECT route_id, stop_id, slot, sum(s) AS s, sum(n) AS n FROM lead_drop_day GROUP BY ALL""")
    vslot = slot.replace("trip_start", "v.trip_start")
    con.execute(f"""CREATE OR REPLACE TABLE lead_c AS
      WITH j AS (
        SELECT v.*, coalesce(CASE WHEN v.service_date < '{drop_end}'
                                  THEN (d.s - coalesce(dd.s, 0)) / nullif(d.n - coalesce(dd.n, 0), 0)
                                  ELSE d.s / d.n END, 0) AS drop_avg
        FROM lead_v v
        LEFT JOIN lead_drop d ON d.route_id = v.route_id AND d.stop_id = v.stop_id AND d.slot = {vslot}
        LEFT JOIN lead_drop_day dd ON dd.route_id = v.route_id AND dd.stop_id = v.stop_id AND dd.slot = {vslot}
                                  AND dd.service_date = v.service_date)
      SELECT *, sum(drop_avg) OVER (PARTITION BY trip_key ORDER BY stop_index ROWS UNBOUNDED PRECEDING) AS cum_drop,
             -- F038: 같은 날·노선·정류장을 바로 앞서 지난 편(앞차)과의 통과 시각 차, 앞차가 그 정류장을 떠날 때 빈자리
             -- 시각은 빈자리 known_at과 같은 출발(없으면 도착). 서빙은 그 정류장을 처음 본 시각(serve_predict.gap_at)
             date_diff('second', lag(coalesce(departure_time, arrival_time)) OVER pw, coalesce(departure_time, arrival_time)) / 60.0 AS hw,
             lag(coalesce(remain_seat_after, prev_seat)) OVER pw AS pseat
      FROM j WINDOW pw AS (PARTITION BY service_date, route_id, stop_index ORDER BY coalesce(departure_time, arrival_time))""")
    con.execute("DROP TABLE lead_v; DROP TABLE lead_drop_day")
    if save_drop:  # 실시간용: drop_avg = s / n (노선×정류장×출발 10분, KST)
        con.execute(f"COPY lead_drop TO '{save_drop.as_posix()}' (FORMAT parquet)")
    con.execute("""CREATE OR REPLACE TABLE lead_src AS
      SELECT trip_key, coalesce(departure_time, arrival_time) AS known_at, remain_seat_after AS seat, stop_index, cum_drop, hw, pseat
      FROM lead_c WHERE remain_seat_after IS NOT NULL""")
    joins = "\n".join(f"ASOF LEFT JOIN lead_src s{t} ON s{t}.trip_key = r.trip_key AND r.arrival_time - INTERVAL {t} MINUTE >= s{t}.known_at"
                      for t in LEADS)
    # 12-06 checks.py: 시각이 정류장 순서와 어긋난 편(대부분 키 중복, 0.03%)은 뒤 정류장 값을 가져왔다. 앞 정류장 값만 쓴다
    ok = "s{t}.stop_index < r.stop_index"
    cols = ", ".join(f"CASE WHEN {ok.format(t=t)} THEN s{t}.seat END AS seat_t{t}, "
                     f"CASE WHEN {ok.format(t=t)} THEN r.stop_index - s{t}.stop_index - 1 END AS rem_t{t}, "
                     f"CASE WHEN {ok.format(t=t)} THEN r.cum_drop - r.drop_avg - s{t}.cum_drop END AS drop_t{t}, "
                     f"CASE WHEN {ok.format(t=t)} THEN s{t}.hw END AS hw_t{t}, "
                     f"CASE WHEN {ok.format(t=t)} THEN s{t}.pseat END AS pseat_t{t}" for t in LEADS)
    con.execute(f"""COPY (
      SELECT r.service_date, r.route_id, r.vehicle_key, r.stop_index,
             hour(r.trip_start + INTERVAL 9 HOUR) * 60 + minute(r.trip_start + INTERVAL 9 HOUR) AS start_min,
             date_diff('second', r.arr_k3, r.arrival_time) / 60.0 AS lead_k3_min, {cols}
      FROM lead_c r {joins} WHERE r.arrival_time IS NOT NULL) TO '{out.as_posix()}' (FORMAT parquet)""")
    con.execute("DROP TABLE lead_c; DROP TABLE lead_src; DROP TABLE lead_drop")
    print(con.execute(f"SELECT count(*) FROM read_parquet('{out.as_posix()}')").fetchall())
    import checks
    checks.check_lead(out, LEADS)


def attach_leads(*frames, path=LEAD):
    """특징 표에 seat_t5~45와 lead_k3_min을 붙인다(lead_seats.parquet, 1~8월만 있음).

    같은 키(날짜·노선·차량·출발 분·정류장 순서)가 여러 번인 행(약 0.2%)은 어느 편인지 가릴 수 없어 빈 값으로 둔다.
    """
    keys = ["service_date", "route_id", "vehicle_key", "start_min", "stop_index"]
    lead = duckdb.sql(f"""SELECT service_date, route_id, vehicle_key, start_min, stop_index,
                          CASE WHEN count(*) = 1 THEN any_value(lead_k3_min) END lead_k3_min,
                          {", ".join(f"CASE WHEN count(*) = 1 THEN any_value({c}_t{t}) END {c}_t{t}" for t in LEADS for c in ["seat"] + EXTRA)}
                          FROM read_parquet('{path.as_posix()}') GROUP BY ALL""").df()
    lead["service_date"] = lead.service_date.astype(frames[0].service_date.dtype)
    return tuple(d.merge(lead, on=keys, how="left") for d in frames)


def evaluate():
    fit, calib, ev, nums = compare.load("val", "m1")
    fit, calib, ev = attach_leads(fit, calib, ev)
    risky = (ev.te_b0 >= 0.05).to_numpy()
    case = ((ev.route_id == compare.CASE[0]) & (ev.stop_id == compare.CASE[1])).to_numpy()
    result = {"lead_k3_minutes": {"risky_median": float(np.nanmedian(ev.lead_k3_min[risky])),
                                  "case_3103_median": float(np.nanmedian(ev.lead_k3_min[case]))}}
    print("3정거장 전 = 도착 몇 분 전(중앙값):", result["lead_k3_minutes"], flush=True)
    for t in ["k3"] + LEADS:
        col = "seat_k3" if t == "k3" else f"seat_t{t}"
        for d in (fit, calib, ev):
            d["seat_lead"] = d[col].astype("float32")
            for c in EXTRA:
                d[f"{c}_lead"] = (d[f"{c}_t{t}"] if t != "k3" else np.nan)
                d[f"{c}_lead"] = d[f"{c}_lead"].astype("float32")
            d["exp_seat_lead"] = d.seat_lead - d.drop_lead
        t0 = time.time()
        pc, pe = compare.train_predict("lightgbm", fit, calib, ev, nums + ["seat_lead"] + ([] if t == "k3" else ["rem_lead", "drop_lead", "exp_seat_lead"]))
        r = compare.report(pe, ev)
        r["seconds"] = round(time.time() - t0)
        r["seat_known_share_risky"] = round(float(ev.seat_lead[risky].notna().mean()), 3)
        # 이미 관측: 그 시점 빈자리가 정답 근거(seat_before)와 같다 = 남은 승차 정류장이 없다. 나머지가 진짜 예측.
        settled = (ev.seat_lead == ev.seat_before).to_numpy()
        y = ev.y.to_numpy()
        r["settled_share_risky"] = round(float(settled[risky].mean()), 3)
        r["risky_settled"] = compare.scores(pe[risky & settled], y[risky & settled])
        r["risky_open"] = compare.scores(pe[risky & ~settled], y[risky & ~settled])
        r["risky_open_baseline_te_b1"] = compare.scores(ev.te_b1.to_numpy()[risky & ~settled], y[risky & ~settled])
        result[str(t)] = r
        print(t, r["seconds"], "초 | 위험 칸", r["risky_te_b0_ge_5pct"], "빈자리 있는 비율", r["seat_known_share_risky"],
              "| 이미 관측 비율", r["settled_share_risky"], "예측 부분", r["risky_open"], "같은 행 기준선", r["risky_open_baseline_te_b1"],
              "| 3103", r["case_3103"], flush=True)
    out = ROOT / "data/lake/gold/model_compare/lead_time_val.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


def evaluate_split():
    """3-4c: 남은 정류장이 없는 행(rem_lead == 0)은 그 시점 빈자리가 곧 정답 근거이므로 `seat ≤ 1` 규칙,
    모델은 나머지 행만 학습. 같은 행에서 전체 학습 모델(3-4b)과 비교한다.

    실시간에서 알 수 있는 기준은 rem_lead == 0뿐이다(중간 정류장에 태그가 없을지는 미리 모름).
    """
    fit, calib, ev, nums = compare.load("val", "m1")
    fit, calib, ev = attach_leads(fit, calib, ev)
    risky = (ev.te_b0 >= 0.05).to_numpy()
    case = ((ev.route_id == compare.CASE[0]) & (ev.stop_id == compare.CASE[1])).to_numpy()
    y = ev.y.to_numpy()
    cols = nums + ["seat_lead", "rem_lead", "drop_lead", "exp_seat_lead"]
    rule = lambda d: ((d.rem_lead == 0) & d.seat_lead.notna()).to_numpy()
    result = {}
    for t in LEADS:
        for d in (fit, calib, ev):
            d["seat_lead"] = d[f"seat_t{t}"].astype("float32")
            for c in EXTRA:
                d[f"{c}_lead"] = d[f"{c}_t{t}"].astype("float32")
            d["exp_seat_lead"] = d.seat_lead - d.drop_lead
        t0 = time.time()
        _, p_all = compare.train_predict("lightgbm", fit, calib, ev, cols)
        rf, rc, re_ = rule(fit), rule(calib), rule(ev)
        _, p_rest = compare.train_predict("lightgbm", fit[~rf], calib[~rc], ev[~re_], cols)
        p_split = np.empty(len(ev))
        p_split[re_] = np.where(ev.seat_lead.to_numpy()[re_] <= 1, 0.999, 0.001)
        p_split[~re_] = p_rest
        rest = risky & ~re_
        r = {"seconds": round(time.time() - t0),
             "rule_share_risky": round(float(re_[risky].mean()), 3),
             "rule_exact_risky": round(float((y[risky & re_] == (ev.seat_lead.to_numpy()[risky & re_] <= 1)).mean()), 5),
             "risky_all_model": compare.scores(p_all[risky], y[risky]),
             "risky_split": compare.scores(p_split[risky], y[risky]),
             "rule_rows_all_model": compare.scores(p_all[risky & re_], y[risky & re_]),
             "rest_all_model": compare.scores(p_all[rest], y[rest]),
             "rest_split_model": compare.scores(p_split[rest], y[rest]),
             "rest_baseline_te_b1": compare.scores(ev.te_b1.to_numpy()[rest], y[rest]),
             "case_3103_all_model": compare.scores(p_all[case], y[case]),
             "case_3103_split": compare.scores(p_split[case], y[case])}
        result[str(t)] = r
        print(t, r, flush=True)
    out = ROOT / "data/lake/gold/model_compare/lead_split_val.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


def evaluate_gap():
    """F038: 앞차 간격·앞차 빈자리(GAP_COLS)를 M2 입력에 더하면 나아지나. 시험 창(1~8월 학습, 9~10월 평가).

    M2와 같은 방식(학습 행마다 5~45분 중 하나 무작위)으로 학습하고, 평가는 시점별(5~45분 고정)로 같은 행에서 비교한다.
    hw·pseat는 그 편·앞차의 관측값이라 lead_seats_full(1~10월)을 써도 평가 기간 정보가 학습에 새지 않는다.
    """
    import calibrate
    fit, calib, ev, nums = compare.load("test", "m1")
    fit, calib, ev = attach_leads(fit, calib, ev, path=LEAD_FULL)
    rng = np.random.default_rng(0)
    fit = calibrate.assign_lead(fit, rng.choice(calibrate.LEADS, len(fit)))
    calib = calibrate.assign_lead(calib, rng.choice(calibrate.LEADS, len(calib)))
    risky = (ev.te_b0 >= 0.05).to_numpy()
    case = ((ev.route_id == compare.CASE[0]) & (ev.stop_id == compare.CASE[1])).to_numpy()
    y = ev.y.to_numpy()
    result = {"rows": {"fit": len(fit), "early_stop": len(calib), "eval": len(ev)},
              "hw_known_share_fit": round(float(fit.hw_lead.notna().mean()), 3)}
    import lightgbm as lgb
    for name, cols in {"m2": nums + calibrate.LEAD_COLS, "m3": nums + calibrate.LEAD_COLS + calibrate.GAP_COLS}.items():
        X = lambda d: d[cols + compare.CATS]
        t0 = time.time()
        m = lgb.train(compare.LGB_PARAMS | {"objective": "binary"}, lgb.Dataset(X(fit), fit.y), 2000,
                      valid_sets=[lgb.Dataset(X(calib), calib.y)], callbacks=[lgb.early_stopping(50, verbose=False)])
        r = {"seconds": round(time.time() - t0), "trees": m.best_iteration}
        for t in calibrate.LEADS:
            e = calibrate.assign_lead(ev, np.full(len(ev), t))
            pe = m.predict(X(e), num_iteration=m.best_iteration)
            r[str(t)] = {"risky": compare.scores(pe[risky], y[risky]), "case_3103": compare.scores(pe[case], y[case]),
                         "risky_exp_pos": round(float(pe[risky].sum()), 1), "risky_pos": int(y[risky].sum())}
            print(name, t, r[str(t)], flush=True)
        if name == "m3":
            r["importance_gain"] = dict(sorted(zip(m.feature_name(), map(float, m.feature_importance("gain"))),
                                               key=lambda kv: -kv[1])[:12])
        result[name] = r
    out = ROOT / "data/lake/gold/model_compare/gap_test.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("lead_time"):
        if sys.argv[1:] == ["lead", "full"]:
            MODEL_DIR.mkdir(parents=True, exist_ok=True)
            build_lead("2026-10-31", "2026-11-01", LEAD_FULL, MODEL_DIR / "drop.parquet")
        else:
            {"lead": build_lead, "eval": evaluate, "split": evaluate_split, "gap": evaluate_gap}[sys.argv[1]]()
