"""날짜별 모델 품질 지표와 경고(F029, 결정 0030).

예측 기록(gold/prediction_m2)과 실시간 정답(gold/live_label)을 결정 0022 방식(대상 첫 관측 L=10분 전 이하
가장 늦은 응답, 간격 120초 이내)으로 붙여, 그날 정류장별 지표 행을 gold/quality/service_date=D/에 남긴다.
경고는 고정 지표값이 아니라 통계 검정·기준 기간에서 나온 선을 쓴다.
  1. 보정 어긋남: 최근 7일 Spiegelhalter Z, 양측 p < 0.01
  2. 기준표보다 나쁨: 최근 28일 ΔBrier(M2 − te_b1) 날짜 묶음 부트스트랩 95% 하한 > 0 (만석 < 20이면 보류)
  3. 평소와 다름: 정답 첫 14일(기준 기간)의 날짜별 Brier 평균 + 3σ를 그날 Brier가 넘음(기준 기간 전엔 보류)
경고는 WARNING 로그 한 줄(JSON)로 남기고, 종료 코드는 0이다(배치를 멈추지 않는다).
"""
import argparse
import json
import logging
import math
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "data" / "lake" / "gold"
ROUTE_ID = "216000107"
LEAD = 10
CALIB_DAYS, CALIB_ALPHA = 7, 0.01
BASE_DAYS, BASE_MIN_POS, BOOT_B = 28, 20, 10_000
REF_DAYS, SPC_K = 14, 3.0
log = logging.getLogger("quality")


def matched(gold=GOLD, upto=None):
    """정답 편마다 L분 전 예측 한 행: service_date, route_id, target_stop_id, y(1=만석), p(p_cal_rt), b(te_b1).
    노선으로도 붙인다(#146: 핵심 정류장을 여러 노선이 같이 쓴다). 다노선 전(12-14까지) 파일은 route_id가 없어 3103으로 본다."""
    con = duckdb.connect()
    con.sql("SET TimeZone = 'UTC'")
    lab = f"read_parquet('{(gold / 'live_label/*/labels.parquet').as_posix()}', union_by_name = true)"
    pr = f"read_parquet('{(gold / 'prediction_m2/*/rows.parquet').as_posix()}', union_by_name = true)"
    route = lambda a: f"coalesce({a}.route_id::VARCHAR, '{ROUTE_ID}')"
    if not list(gold.glob("live_label/*/labels.parquet")) or not list(gold.glob("prediction_m2/*/rows.parquet")):
        return con.sql("SELECT NULL::DATE service_date, NULL::VARCHAR route_id, NULL::BIGINT target_stop_id, NULL::INT y, "
                       "NULL::DOUBLE p, NULL::DOUBLE b WHERE false").df()
    cut = f"AND l.service_date <= DATE '{upto}'" if upto else ""
    df = con.sql(f"""
        WITH j AS (
          SELECT l.service_date, {route('l')} AS route_id, l.target_stop_id, l.y, p.p_cal_rt AS p, p.te_b1 AS b,
                 epoch(l.target_first_at - p.pred_at) / 60 AS lead,
                 row_number() OVER (PARTITION BY l.service_date, {route('l')}, l.trip_key, l.target_stop_id ORDER BY p.pred_at DESC) AS rn
          FROM {lab} l JOIN {pr} p ON p.trip_key = l.trip_key AND p.target_stop_id = l.target_stop_id
            AND p.service_date = l.service_date AND {route('p')} = {route('l')}
          WHERE l.status = '정답' AND p.p_cal_rt IS NOT NULL AND p.te_b1 IS NOT NULL {cut}
            AND p.pred_at <= l.target_first_at - INTERVAL {LEAD} MINUTE)
        SELECT service_date, route_id, target_stop_id, y, p, b FROM j WHERE rn = 1 AND lead <= {LEAD} + 2
        ORDER BY service_date, route_id, target_stop_id""").df()
    df["service_date"] = [x.date() if hasattr(x, "date") else x for x in df.service_date]
    return df


def brier(p, y):
    return float(np.mean((p - y) ** 2)) if len(y) else None


def ece(p, y, bins=10):
    if not len(y):
        return None
    k = np.minimum((p * bins).astype(int), bins - 1)
    return float(sum(abs(p[k == i].mean() - y[k == i].mean()) * (k == i).sum() for i in np.unique(k)) / len(y))


def spiegelhalter(p, y):
    """Z와 양측 p값. 분산이 0이면(모든 p가 0·0.5·1) None."""
    var = np.sum((1 - 2 * p) ** 2 * p * (1 - p))
    if len(y) == 0 or var <= 0:
        return None, None
    z = float(np.sum((y - p) * (1 - 2 * p)) / math.sqrt(var))
    return z, math.erfc(abs(z) / math.sqrt(2))


def day_rows(df, d):
    out = []
    day = df[df.service_date == d]
    if "route_id" not in day:
        day = day.assign(route_id=ROUTE_ID)
    for (route, stop), g in day.groupby(["route_id", "target_stop_id"]):
        p, b, y = g.p.to_numpy(), g.b.to_numpy(), g.y.to_numpy().astype(float)
        z, _ = spiegelhalter(p, y)
        out.append({"service_date": d, "route_id": str(route), "target_stop_id": int(stop), "lead_min": LEAD,
                    "n": len(y), "pos": int(y.sum()), "exp_pos": float(p.sum()), "brier_m2": brier(p, y),
                    "brier_te_b1": brier(b, y), "ece10": ece(p, y), "spiegel_z": z})
    return out


def check_calibration(df, d):
    w = df[(df.service_date > d - timedelta(days=CALIB_DAYS)) & (df.service_date <= d)]
    z, pv = spiegelhalter(w.p.to_numpy(), w.y.to_numpy().astype(float))
    if z is None:
        return {"check": "보정 어긋남", "state": "보류", "why": "표본 없음"}
    return {"check": "보정 어긋남", "state": "경고" if pv < CALIB_ALPHA else "정상", "n": len(w),
            "pos": int(w.y.sum()), "exp_pos": round(float(w.p.sum()), 2), "z": round(z, 2), "p": round(pv, 4)}


def check_baseline(df, d, seed=0):
    w = df[(df.service_date > d - timedelta(days=BASE_DAYS)) & (df.service_date <= d)]
    pos = int(w.y.sum())
    if pos < BASE_MIN_POS:
        return {"check": "기준표보다 나쁨", "state": "보류", "why": f"만석 {pos} < {BASE_MIN_POS}", "n": len(w)}
    w = w.assign(diff=(w.p - w.y) ** 2 - (w.b - w.y) ** 2)
    per = w.groupby("service_date")["diff"].agg(["sum", "count"])
    s, c = per["sum"].to_numpy(), per["count"].to_numpy()
    idx = np.random.default_rng(seed).integers(0, len(s), (BOOT_B, len(s)))
    boot = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"check": "기준표보다 나쁨", "state": "경고" if lo > 0 else "정상", "n": len(w), "pos": pos,
            "d_brier": round(float(s.sum() / c.sum()), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}


def check_spc(df, d):
    days = sorted(df.service_date.unique())
    if len(days) <= REF_DAYS or d in days[:REF_DAYS]:
        return {"check": "평소와 다름", "state": "보류", "why": f"기준 기간 {REF_DAYS}일 전(현재 {len(days)}일)"}
    ref = np.array([brier(g.p.to_numpy(), g.y.to_numpy()) for _, g in df[df.service_date.isin(days[:REF_DAYS])]
                    .groupby("service_date")])
    today = df[df.service_date == d]
    if today.empty:
        return {"check": "평소와 다름", "state": "보류", "why": "그날 정답 없음"}
    v, upper = brier(today.p.to_numpy(), today.y.to_numpy()), float(ref.mean() + SPC_K * ref.std(ddof=1))
    return {"check": "평소와 다름", "state": "경고" if v > upper else "정상", "brier": round(v, 4),
            "upper": round(upper, 4), "ref": [str(days[0]), str(days[REF_DAYS - 1])]}


def run(d, gold=GOLD):
    df = matched(gold, upto=d)
    rows = day_rows(df, d)
    checks = [check_calibration(df, d), check_baseline(df, d), check_spc(df, d)]  # 전 노선
    main = df[df.route_id == ROUTE_ID] if "route_id" in df else df
    checks_3103 = [check_calibration(main, d), check_baseline(main, d), check_spc(main, d)]  # 서비스 노선(#146)
    for route, cs in (("all", checks), (ROUTE_ID, checks_3103)):
        for c in cs:
            if c["state"] == "경고":
                log.warning(json.dumps({"alert": "model_quality", "service_date": str(d), "route_id": route} | c,
                                       ensure_ascii=False))
    out = gold / "quality" / f"service_date={d}"
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    import pandas as pd
    frame = pd.DataFrame(rows, columns=["service_date", "route_id", "target_stop_id", "lead_min", "n", "pos",
                                        "exp_pos", "brier_m2", "brier_te_b1", "ece10", "spiegel_z"])
    con.register("f", frame)
    con.sql(f"COPY f TO '{(out / 'metrics.parquet').as_posix()}' (FORMAT parquet)")
    summary = {"service_date": str(d), "rows": len(rows), "checks": checks, "checks_3103": checks_3103}
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    print(json.dumps(run(date.fromisoformat(a.date)), ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
