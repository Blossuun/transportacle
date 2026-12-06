"""보정에 어떤 날을 쓸까: 고정·최근·비슷한 조건 비교 (TASKS 3-5).

    uv run --group model models/recalibrate.py

7~8월을 운영처럼 하루씩 지나가며, 그날 예측을 보정할 등위 회귀를 다음 날짜들로 맞춘다.
- A 고정: 학습 직후 21일(6월 중순~말)
- B 최근: 그날 직전 14일(이미 결과가 나온 날. 처음에는 6월 보정 기간에서 채움)
- C 비슷한 조건: 1~6월 중 같은 조건(학사 상태, 평일/주말)인 날. 날짜 5묶음 교차 예측(자기 묶음을 빼고 학습한 모델의 예측)
- D 최근+비슷한 조건: 직전 28일 중 같은 조건인 날. MIN_ROWS보다 적으면 C로 채움
모델은 calibrate.py와 같다(남은 분 + 그 시점 빈자리를 넣은 LightGBM 하나). 평가 행마다 남은 분을 무작위로 하나 배정한다.
"""
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibrate  # noqa: E402
import compare  # noqa: E402
import lead_time  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/lake/gold/model_compare/recalibration_val.json"
FOLDS = 5
OOF_SAMPLE = 0.5   # 교차 예측 모델은 메모리 때문에 학습 행 절반으로
MIN_ROWS = 20_000
RECENT_B, RECENT_D = 14, 28


def condition(d):
    weekend = d.dtype.astype(str).isin(["sat", "sun_holiday"])
    return d.univ_state.astype(str) + np.where(weekend, ":주말", ":평일")


def iso(p, y):
    return IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p, y)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    fit, calib, ev, nums = compare.load("val", "m1")
    fit, calib, ev = lead_time.attach_leads(fit, calib, ev)
    rng = np.random.default_rng(0)
    fit, calib, ev = (calibrate.assign_lead(d, rng.choice(calibrate.LEADS, len(d))) for d in (fit, calib, ev))
    cols = nums + calibrate.LEAD_COLS + compare.CATS
    params = compare.LGB_PARAMS | {"objective": "binary"}

    t0 = time.time()
    model = lgb.train(params, lgb.Dataset(fit[cols], fit.y), 2000, valid_sets=[lgb.Dataset(calib[cols], calib.y)],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
    trees = model.best_iteration
    print("본 모델", round(time.time() - t0), "초, 나무", trees, flush=True)

    # 결과가 나온 날의 예측(본 모델이 학습하지 않은 날): 6월 보정 기간 + 7~8월
    seen = pd.concat([calib.assign(p=model.predict(calib[cols])), ev.assign(p=model.predict(ev[cols]))])
    seen = seen[["service_date", "p", "y", "te_b0", "route_id", "stop_id", "lead_min"]].assign(cond=condition(pd.concat([calib, ev])).to_numpy())
    del model

    # C: 1~6월 교차 예측
    train = pd.concat([fit, calib])
    fold = compare.date_fold(train.service_date)  # features.py와 같은 날짜 묶음
    oof = np.empty(len(train), dtype="float64")
    for k in range(FOLDS):
        t0 = time.time()
        rest = np.flatnonzero(fold != k)
        rest = rest[rng.random(len(rest)) < OOF_SAMPLE]
        m = lgb.train(params, lgb.Dataset(train.iloc[rest][cols], train.y.iloc[rest]), trees)
        oof[fold == k] = m.predict(train[fold == k][cols])
        print("묶음", k, round(time.time() - t0), "초", flush=True)
        del m
    hist = pd.DataFrame({"service_date": train.service_date.to_numpy(), "p": oof, "y": train.y.to_numpy(),
                         "cond": condition(train).to_numpy()})
    del train, fit

    calib_end = calib.service_date.max()
    fixed = iso(seen.p[seen.service_date <= calib_end].to_numpy(), seen.y[seen.service_date <= calib_end].to_numpy())
    by_cond = {c: iso(g.p.to_numpy(), g.y.to_numpy()) for c, g in hist.groupby("cond")}
    all_hist = iso(hist.p.to_numpy(), hist.y.to_numpy())
    out = {k: np.empty(len(ev)) for k in ["none", "A_fixed", "B_recent", "C_similar", "D_recent_similar"]}
    ev_seen = seen[seen.service_date > calib_end].sort_values("service_date", kind="stable")
    pos = 0
    sources = []
    for day, g in ev_seen.groupby("service_date", sort=True):
        idx = slice(pos, pos + len(g))
        p, cond = g.p.to_numpy(), g.cond.iloc[0]
        prior = seen[seen.service_date < day]
        recent = prior[prior.service_date >= day - pd.Timedelta(days=RECENT_B)]
        near = prior[(prior.service_date >= day - pd.Timedelta(days=RECENT_D)) & (prior.cond == cond)]
        c_model = by_cond.get(cond, all_hist)
        if len(near) >= MIN_ROWS:
            d_model, d_src = iso(near.p.to_numpy(), near.y.to_numpy()), "recent"
        else:
            c_rows = hist[hist.cond == cond] if cond in by_cond else hist
            pool = pd.concat([near[["p", "y"]], c_rows[["p", "y"]]])
            d_model, d_src = iso(pool.p.to_numpy(), pool.y.to_numpy()), "recent+C"
        out["none"][idx] = p
        out["A_fixed"][idx] = fixed.predict(p)
        out["B_recent"][idx] = iso(recent.p.to_numpy(), recent.y.to_numpy()).predict(p)
        out["C_similar"][idx] = c_model.predict(p)
        out["D_recent_similar"][idx] = d_model.predict(p)
        sources.append({"date": str(day.date()), "cond": cond, "rows": len(g), "recent_same_cond_rows": len(near),
                        "c_has_cond": cond in by_cond, "d_source": d_src})
        pos += len(g)

    ev_sorted = ev_seen.reset_index(drop=True)
    y = ev_sorted.y.to_numpy()
    risky = (ev_sorted.te_b0 >= 0.05).to_numpy()
    case = ((ev_sorted.route_id == compare.CASE[0]) & (ev_sorted.stop_id == compare.CASE[1])).to_numpy()
    early = (ev_sorted.service_date < ev_sorted.service_date.min() + pd.Timedelta(days=14)).to_numpy()
    result = {"trees": trees, "conditions_in_train": hist.cond.value_counts().to_dict(),
              "eval_conditions": ev_seen.cond.value_counts().to_dict(), "days": sources}
    for name, p in out.items():
        r = {"risky": compare.scores(p[risky], y[risky]) | calibrate.calib_table(p[risky], y[risky]),
             "risky_first_14_days": calibrate.calib_table(p[risky & early], y[risky & early]) | {"brier": compare.scores(p[risky & early], y[risky & early])["brier"]},
             "risky_after_14_days": calibrate.calib_table(p[risky & ~early], y[risky & ~early]) | {"brier": compare.scores(p[risky & ~early], y[risky & ~early])["brier"]},
             "case_3103": compare.scores(p[case], y[case])}
        for t in calibrate.LEADS:
            m = risky & (ev_sorted.lead_min.to_numpy() == t)
            r[f"lead_{t}"] = {k: v for k, v in calibrate.calib_table(p[m], y[m]).items() if k != "table"}
        result[name] = r
        print(name, "위험 칸 Brier", r["risky"]["brier"], "ECE", r["risky"]["ece"], "최대 차", r["risky"]["worst_gap_10_80"],
              "| 앞 14일 최대 차", r["risky_first_14_days"]["worst_gap_10_80"], "뒤", r["risky_after_14_days"]["worst_gap_10_80"],
              "| 시점별 최대 차", {t: r[f"lead_{t}"]["worst_gap_10_80"] for t in calibrate.LEADS}, flush=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("recalibrate"):
        main()
