"""F011 날씨 효과: 1~8월 학습, 9~10월 평가에서 관측 날씨 / 결측 규칙 / 날씨 없이 학습의 Brier를 비교한다.

    uv run --group model models/wx_effect.py prep   # 특징 표 + 앞선 시각 좌석 결합 결과를 저장(PC 1,417초)
    uv run --group model models/wx_effect.py run    # 저장본을 읽어 학습 2번·평가 → data/lake/work/f011/wx_effect.json

학습 설정은 train_final.py(M2)와 같다(LGB_PARAMS, 조기 종료 50, 남은 분 무작위 배정 seed 0).
눈은 평가 구간(9~10월)에 없어 잴 수 없다.
"""
import json
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibrate  # noqa: E402
import compare  # noqa: E402
import lead_time  # noqa: E402

CACHE = compare.WORK / "f011"
PARTS = ("fit", "calib", "ev")
WX = ["rain_mm", "temp_c", "snow_cm"]


def prep():
    t0 = time.time()
    fit, calib, ev, _ = compare.load("test", "m1")
    frames = lead_time.attach_leads(fit, calib, ev, path=lead_time.LEAD_FULL)
    CACHE.mkdir(parents=True, exist_ok=True)
    for name, d in zip(PARTS, frames):
        d.to_parquet(CACHE / f"{name}.parquet", index=False)
        print(name, len(d), flush=True)
    print("prep", round(time.time() - t0), "s", flush=True)


def _brier(p, y):
    return round(float(np.mean((p - y) ** 2)), 6) if len(y) else None


def run():
    t0 = time.time()
    fit, calib, ev = (pd.read_parquet(CACHE / f"{n}.parquet") for n in PARTS)
    rng = np.random.default_rng(0)
    fit, calib, ev = (calibrate.assign_lead(d, rng.choice(calibrate.LEADS, len(d))) for d in (fit, calib, ev))
    print("load", round(time.time() - t0), "s", len(fit), len(calib), len(ev), flush=True)
    cols = compare.NUMS + calibrate.LEAD_COLS + compare.CATS
    cols_nowx = [c for c in cols if c not in WX]

    def train(c):
        return lgb.train(compare.LGB_PARAMS | {"objective": "binary"}, lgb.Dataset(fit[c], fit.y), 2000,
                         valid_sets=[lgb.Dataset(calib[c], calib.y)], callbacks=[lgb.early_stopping(50, verbose=False)])

    m = train(cols)
    print("train wx", round(time.time() - t0), "s", m.best_iteration, flush=True)
    m0 = train(cols_nowx)
    print("train nowx", round(time.time() - t0), "s", m0.best_iteration, flush=True)
    ev_rt = ev.assign(rain_mm=np.float32(0), snow_cm=np.float32(0), temp_c=np.float32(np.nan))  # 결정 0011 결측 규칙
    p = {"obs": m.predict(ev[cols], num_iteration=m.best_iteration),
         "rt": m.predict(ev_rt[cols], num_iteration=m.best_iteration),
         "nowx": m0.predict(ev[cols_nowx], num_iteration=m0.best_iteration)}
    y = ev.y.to_numpy(float)
    risky, rain = (ev.te_b0 >= 0.05).to_numpy(), (ev.rain_mm > 0).to_numpy()
    case = ((ev.route_id == compare.CASE[0]) & (ev.stop_id == compare.CASE[1])).to_numpy()
    groups = {"all": np.ones(len(ev), bool), "risky_te_b0_ge_5pct": risky, "rain_gt0": rain,
              "rain_ge3": (ev.rain_mm >= 3).to_numpy(), "risky_and_rain": risky & rain,
              "3103": (ev.route_id == compare.CASE[0]).to_numpy(), "3103_case_stop": case, "3103_case_rain": case & rain}
    out = {"train_dates": [str(fit.service_date.min())[:10], str(fit.service_date.max())[:10]],
           "eval_dates": [str(ev.service_date.min())[:10], str(ev.service_date.max())[:10]],
           "best_iteration": {"wx": m.best_iteration, "nowx": m0.best_iteration}}
    for g, mask in groups.items():
        r = {"n": int(mask.sum()), "pos": int(y[mask].sum())}
        r |= {f"brier_{k}": _brier(v[mask], y[mask]) for k, v in p.items()}
        r["mean_abs_obs_rt"] = round(float(np.mean(np.abs(p["obs"][mask] - p["rt"][mask]))), 5) if mask.any() else None
        out[g] = r
        print(g, r, flush=True)
    # 날 단위 부트스트랩 500회: 결측 규칙 - 관측, 날씨 없이 학습 - 관측의 Brier 차 95% 구간
    dates = ev.service_date.to_numpy()
    ud = np.unique(dates)
    idx_by = {d: np.flatnonzero(dates == d) for d in ud}
    se = {k: (v - y) ** 2 for k, v in p.items()}
    br = np.random.default_rng(1)
    for g in ("all", "risky_te_b0_ge_5pct", "rain_gt0", "risky_and_rain"):
        mask, diffs = groups[g], {"rt": [], "nowx": []}
        for _ in range(500):
            ii = np.concatenate([idx_by[d] for d in br.choice(ud, len(ud))])
            ii = ii[mask[ii]]
            for k in diffs:
                diffs[k].append(se[k][ii].mean() - se["obs"][ii].mean())
        for k, v in diffs.items():
            out[g][f"delta_{k}_minus_obs_ci95"] = [round(float(np.percentile(v, q)), 6) for q in (2.5, 50, 97.5)]
        print(g, {k: out[g][f"delta_{k}_minus_obs_ci95"] for k in diffs}, flush=True)
    imp = dict(zip(m.feature_name(), m.feature_importance("gain")))
    out["gain_share_pct"] = {k: round(100 * imp[k] / sum(imp.values()), 2) for k in WX}
    out["seconds"] = round(time.time() - t0)
    (CACHE / "wx_effect.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"prep": prep, "run": run}[sys.argv[1]]()
