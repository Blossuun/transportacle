"""lead_min(도착까지 남은 분)에 무엇을 넣어야 M2 확률이 정확한가 (troubleshooting #144, 결정 0036).

    uv run --group model models/lead_source_exp.py prep   # PC, DuckDB 수 분: 핵심 정류장 검증 행 × 리드별 위치·ETA 추정
    uv run --group model models/lead_source_exp.py run    # 스팟 VM(run_spot.ps1): calibrate.py와 같은 학습 후 lead_min만 바꿔 평가
    uv run --group model models/lead_source_exp.py summarize  # pred.parquet → 결과 json(PC, 수십 초)

- 후보: oracle(실제 남은 분 = 학습 정의, 상한), T(1~6월 silver로 만든 ETA 표 + serve_predict.eta_lookup과 같은 대체),
  L7·L14·L28(엄격히 과거 N일 중 같은 요일 종류·위치 정류장·시각 ±10분의 실제 소요 중앙값, 없으면 T).
- 평가 행: 7~8월(features_val is_eval) 중 노선별 핵심 정류장(stop_map key_index) 행 × LEADS. 서빙처럼 5~45분으로 자른다.
- 같은 조건: 같은 모델(1~6월, 무작위 리드, compare.LGB_PARAMS, seed 0), 같은 Platt 보정(실제 리드로 맞춤), 같은 행.
- 위치 s·시각 τ: lead_time.build_lead와 같은 ASOF(도착 T분 전까지 빈자리가 알려진 마지막 앞 정류장), τ = 도착 − T분.
"""
import json
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data/lake/work"
VISITS = (ROOT / "data/lake/silver/stop_visit/*/*.parquet").as_posix()
CAL = (ROOT / "data/lake/silver/calendar_day/data.parquet").as_posix()
STOP_MAP = ROOT / "data/lake/gold/serving/stop_map.json"
EST = WORK / "lead_source_est.parquet"
OUT = WORK / "lead_source" / "lead_source_val.json"  # 스팟 VM 출력 폴더 하나에 모은다
SMOKE = "--smoke" in sys.argv
LEADS = [5, 10, 15, 20, 30, 45]
NS = (7, 14, 28)
VARIANTS = ["oracle", "T"] + [f"L{n}" for n in NS] + ["T_el"] + [f"L{n}_el" for n in NS]
FIT_END = "2026-07-01"  # T 표는 학습 기간만
MIN_ETA_N = 5


def eta_lookup_vec(tab, route, s, slot_min):
    """serve_predict.eta_lookup과 같은 순서: 칸(n≥5) → ±10·20·30분 칸 평균 → 정류장 중앙값."""
    cell = {(r, i, m): (v, n) for r, i, m, v, n in tab[["route_id", "stop_index", "slot", "eta_min", "n"]].itertuples(index=False)}
    stop_med = tab.groupby(["route_id", "stop_index"]).eta_min.median().to_dict()
    out = np.full(len(route), np.nan)
    for k, (r, i, m) in enumerate(zip(route, s, slot_min, strict=True)):
        c = cell.get((r, i, m))
        if c and c[1] >= MIN_ETA_N:
            out[k] = c[0]
            continue
        for d in (10, 20, 30):
            v = [cell[(r, i, x)][0] for x in (m - d, m + d) if (r, i, x) in cell and cell[(r, i, x)][1] >= MIN_ETA_N]
            if v:
                out[k] = float(np.mean(v))
                break
        else:
            out[k] = stop_med.get((r, i), np.nan)
    return out


def prep():
    routes = json.loads(STOP_MAP.read_text(encoding="utf-8"))["routes"]
    keys = ", ".join(f"({int(r)}, {int(v['key_index'])})" for r, v in sorted(routes.items()))
    con = duckdb.connect()
    con.execute("SET TimeZone = 'UTC'")
    tod = lambda c: f"(hour({c} + INTERVAL 9 HOUR) * 60 + minute({c} + INTERVAL 9 HOUR))"
    # 편 시작(start_min)은 lead_time과 같이 편 전체 정류장의 최소 출발로, 위치 후보(src)도 편 전체에서 고른다
    con.execute(f"""CREATE TABLE va AS
      WITH k(route_id, key_index) AS (VALUES {keys})
      SELECT s.service_date, s.route_id, s.vehicle_key, s.stop_index, s.trip_key, s.arrival_time, s.departure_time, s.remain_seat_after,
             k.key_index, min(s.departure_time) OVER (PARTITION BY s.trip_key) AS trip_start
      FROM read_parquet('{VISITS}') s JOIN k USING (route_id) WHERE s.service_date <= '2026-08-31'""")
    con.execute("CREATE TABLE v AS SELECT * FROM va WHERE stop_index <= key_index")
    con.execute("""CREATE TABLE tgt AS SELECT trip_key, arrival_time AS tarr FROM v WHERE stop_index = key_index AND arrival_time IS NOT NULL""")
    con.execute(f"""CREATE TABLE typ AS SELECT date AS service_date, CASE WHEN is_offday THEN 'off' ELSE 'wk' END AS typ FROM read_parquet('{CAL}')""")
    # 위치별 실제 소요(정류장 도착 → 핵심 정류장 도착), T 표와 L의 재료
    con.execute(f"""CREATE TABLE obs AS
      SELECT v.service_date, v.route_id, v.stop_index AS s, {tod('v.arrival_time')} AS tod, y.typ,
             date_diff('second', v.arrival_time, t.tarr) / 60.0 AS rem
      FROM v JOIN tgt t USING (trip_key) JOIN typ y USING (service_date)
      WHERE v.stop_index < v.key_index AND v.arrival_time IS NOT NULL AND v.arrival_time < t.tarr""")
    tab = con.execute(f"""SELECT route_id, stop_index, tod // 10 * 10 AS slot, median(rem) AS eta_min, count(*) AS n FROM
      (SELECT route_id, s AS stop_index, tod, rem FROM obs WHERE service_date < '{FIT_END}') GROUP BY ALL""").df()
    # 평가 행: 7~8월 핵심 정류장 도착 × 리드. 위치는 lead_time과 같은 ASOF(빈자리 있는 앞 정류장, known_at ≤ 도착 − T)
    con.execute("""CREATE TABLE src AS SELECT trip_key, coalesce(departure_time, arrival_time) AS known_at, stop_index FROM va
                   WHERE remain_seat_after IS NOT NULL""")
    con.execute(f"""CREATE TABLE r AS SELECT v.service_date, v.route_id, v.vehicle_key, v.stop_index, v.trip_key, v.arrival_time,
                    {tod('v.trip_start')} AS start_min, y.typ
                    FROM v JOIN typ y USING (service_date) WHERE v.stop_index = v.key_index AND v.arrival_time IS NOT NULL
                    AND v.service_date >= '{FIT_END}'""")
    parts = []
    for t in LEADS:
        parts.append(f"""SELECT r.*, {t} AS lead, CASE WHEN q.stop_index < r.stop_index THEN q.stop_index END AS s,
                         {tod(f"r.arrival_time - INTERVAL {t} MINUTE")} AS tau
                         FROM r ASOF LEFT JOIN src q ON q.trip_key = r.trip_key AND r.arrival_time - INTERVAL {t} MINUTE >= q.known_at""")
    con.execute("CREATE TABLE e0 AS " + " UNION ALL ".join(parts))
    # 경과: 위치 정류장에 도착(없으면 출발)한 뒤 τ까지 지난 분. 서빙에서는 그 순번을 처음 본 뒤 지난 분
    con.execute("""CREATE TABLE e AS SELECT e0.*, date_diff('second', coalesce(a.arrival_time, a.departure_time),
                     e0.arrival_time - to_minutes(e0.lead)) / 60.0 AS elapsed
                   FROM e0 LEFT JOIN va a ON a.trip_key = e0.trip_key AND a.stop_index = e0.s""")
    for n in NS:
        con.execute(f"""CREATE TABLE l{n} AS SELECT e.trip_key, e.lead, median(o.rem) AS L{n}, count(*) AS L{n}_n
          FROM e JOIN obs o ON o.route_id = e.route_id AND o.s = e.s AND o.typ = e.typ
           AND o.service_date < e.service_date AND o.service_date >= e.service_date - INTERVAL {n} DAY AND abs(o.tod - e.tau) <= 10
          GROUP BY ALL""")
    est = con.execute(f"""SELECT e.service_date, e.route_id, e.vehicle_key, e.start_min, e.stop_index, e.lead, e.s, e.tau, e.typ, e.elapsed,
                          {", ".join(f"l{n}.L{n}, l{n}.L{n}_n" for n in NS)}
                          FROM e {" ".join(f"LEFT JOIN l{n} USING (trip_key, lead)" for n in NS)}""").df()
    est["T"] = np.nan
    ok = est.s.notna()
    est.loc[ok, "T"] = eta_lookup_vec(tab, est.route_id[ok].to_numpy(), est.s[ok].astype(int).to_numpy(),
                                      (est.tau[ok] // 10 * 10).astype(int).to_numpy())
    el = est.elapsed.clip(lower=0).fillna(0)
    for c in ["T"] + [f"L{n}" for n in NS]:
        est[f"{c}_el"] = est[c] - el  # 위치 정류장 도착 뒤 지난 분을 뺀다
    est.to_parquet(EST, index=False)
    print("경과 분 분위(10·50·90%):", est.elapsed.quantile([.1, .5, .9]).round(2).tolist())
    print("행", len(est), "위치 없음", int(est.s.isna().sum()), "T 없음", int(est["T"].isna().sum()),
          {f"L{n} 없음": int(est[f"L{n}"].isna().sum()) for n in NS})
    for c in VARIANTS[1:]:
        e = (est[c] - est.lead).dropna()
        print(c, "MAE", round(e.abs().mean(), 2), "중앙", round(e.median(), 2), "리드별 MAE",
              est.assign(err=(est[c] - est.lead).abs()).groupby("lead").err.mean().round(2).to_dict())


def run():
    import calibrate
    import compare
    import lead_time
    import lightgbm as lgb

    fit, calib, ev, nums = compare.load("val", "m1")
    if SMOKE:  # 코드 경로 확인용(PC): 학습 행 1%
        fit, calib = fit.sample(frac=0.01, random_state=0), calib.sample(frac=0.01, random_state=0)
    fit, calib, ev = lead_time.attach_leads(fit, calib, ev)
    rng = np.random.default_rng(0)
    fit = calibrate.assign_lead(fit, rng.choice(LEADS, len(fit)))
    calib = calibrate.assign_lead(calib, rng.choice(LEADS, len(calib)))
    cols = nums + calibrate.LEAD_COLS + compare.CATS
    t0 = time.time()
    model = lgb.train(compare.LGB_PARAMS | {"objective": "binary"}, lgb.Dataset(fit[cols], fit.y), 2000,
                      valid_sets=[lgb.Dataset(calib[cols], calib.y)], callbacks=[lgb.early_stopping(50, verbose=False)])
    print("학습", round(time.time() - t0), "초, 나무", model.best_iteration, flush=True)
    platt = calibrate.Platt().fit(model.predict(calib[cols]), calib.y.to_numpy())
    del fit, calib

    est = pd.read_parquet(EST)
    keys = ["service_date", "route_id", "vehicle_key", "start_min", "stop_index"]
    print("키 빈 값으로 뺀 추정 행:", int(est[keys].isna().any(axis=1).sum()), flush=True)  # 차량 키가 없는 편(silver vehicle_key 결측)
    est = est.dropna(subset=keys)
    for c in keys:
        est[c] = est[c].astype(ev[c].dtype)
    est = est[~est.duplicated(keys + ["lead"], keep=False)]  # 같은 키 여러 편은 어느 편인지 가릴 수 없다(attach_leads와 같음)
    variants = VARIANTS
    rows = []
    for t in LEADS:
        e = calibrate.assign_lead(ev, np.full(len(ev), t)).merge(est[est.lead == t], on=keys, how="inner")
        e["oracle"] = float(t)
        for n in NS:
            e[f"L{n}"] = e[f"L{n}"].fillna(e["T"])
            e[f"L{n}_el"] = e[f"L{n}_el"].fillna(e["T_el"])
        for v in variants:
            x = e.copy()
            x["lead_min"] = np.clip(x[v].fillna(float(t)), 5, 45).astype("float32")  # 추정 없음(위치 없음)은 정답으로 둔다(모든 후보 같음)
            p = platt.predict(model.predict(x[cols]))
            rows.append(pd.DataFrame({"variant": v, "lead": t, "service_date": x.service_date.to_numpy(), "route_id": x.route_id.to_numpy(),
                                      "stop_id": x.stop_id.to_numpy(), "te_b0": x.te_b0.to_numpy(), "y": x.y.to_numpy(), "p": p,
                                      "over45": (x[v] > 45).to_numpy()}))
        print(t, "분 행", len(e), flush=True)
    res = pd.concat(rows, ignore_index=True)
    res["se"] = (res.p - res.y) ** 2
    (WORK / "lead_source").mkdir(parents=True, exist_ok=True)
    res.to_parquet(WORK / "lead_source" / "pred.parquet", index=False)
    if SMOKE:
        return
    summarize()


def summarize():
    """pred.parquet -> 결과 json. 후보끼리 짝은 (리드, 후보 안 행 순서): 같은 리드의 후보들은 같은 e에서 같은 순서로 나온다.
    12-19: 처음 판은 (날짜, 노선, 정류장, 리드, y)로 묶어 첫 행만 남겨(편 여러 개가 한 행) Brier가 0.19로 틀렸다(troubleshooting #151)."""
    import calibrate
    import compare
    import lead_time
    from runlog import save_result

    variants = VARIANTS
    res = pd.read_parquet(WORK / "lead_source" / "pred.parquet")
    res["i"] = res.groupby(["lead", "variant"]).cumcount()
    risky = res[res.te_b0 >= 0.05]
    out = {"rows_per_variant": int((res.variant == "oracle").sum()), "risky_rows_per_variant": int((risky.variant == "oracle").sum())}
    piv = risky.pivot_table(index=["lead", "i"], columns="variant", values="se").join(
        risky[risky.variant == "oracle"].set_index(["lead", "i"])[["service_date", "y"]]).reset_index()
    assert len(piv) == out["risky_rows_per_variant"] and piv[variants].notna().all().all()
    days = piv.service_date.unique()
    b = np.random.default_rng(1)
    daily = piv.groupby("service_date")[variants].agg(["sum", "count"])
    out["risky_brier"] = {v: round(float(piv[v].mean()), 5) for v in variants}
    out["risky_brier_by_lead"] = {int(t): {v: round(float(g[v].mean()), 5) for v in variants} for t, g in piv.groupby("lead")}
    out["risky_mean_p"] = {v: round(float(risky[risky.variant == v].p.mean()), 4) for v in variants}
    out["risky_mean_y"] = round(float(piv.y.mean()), 4)
    boot = {}
    for a, c in [("T", "oracle"), ("T_el", "T"), ("T_el", "oracle")] + [(f"L{n}", "T") for n in NS] + [(f"L{n}_el", "T_el") for n in NS]:
        diffs = []
        for _ in range(2000):
            pick = b.choice(len(days), len(days))
            s = daily.iloc[pick]
            diffs.append(s[(a, "sum")].sum() / s[(a, "count")].sum() - s[(c, "sum")].sum() / s[(c, "count")].sum())
        boot[f"{a}-{c}"] = {"diff": round(float(piv[a].mean() - piv[c].mean()), 6),
                            "ci95": [round(float(np.percentile(diffs, 2.5)), 6), round(float(np.percentile(diffs, 97.5)), 6)]}
    out["paired_diff_date_bootstrap"] = boot
    case = res[(res.route_id == compare.CASE[0]) & (res.stop_id == compare.CASE[1])]
    out["case_3103"] = {"rows": int((case.variant == "oracle").sum()), "y1": int(case[case.variant == "oracle"].y.sum()),
                        "brier": {v: round(float(case[case.variant == v].se.mean()), 5) for v in variants}}
    out["over45_share"] = {v: round(float(res[res.variant == v].over45.mean()), 4) for v in variants}
    out["calib_table_risky"] = {v: calibrate.calib_table(risky[risky.variant == v].p.to_numpy(), risky[risky.variant == v].y.to_numpy())
                                for v in variants}
    print(json.dumps({k: out[k] for k in ("risky_brier", "paired_diff_date_bootstrap", "case_3103", "over45_share")}, ensure_ascii=False, indent=1))
    save_result(OUT, out, inputs=[compare.WORK / "features_val.parquet", lead_time.LEAD, EST, WORK / "lead_source" / "pred.parquet"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(ROOT / "pipeline"))
    from runlog import run as runlog

    with runlog("lead_source_exp", step=sys.argv[1]):
        {"prep": prep, "run": run, "summarize": summarize}[sys.argv[1]]()
