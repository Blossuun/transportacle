"""후보 모델 비교 (docs/decisions/0007-model-selection.md).

    uv run --group model models/compare.py val m1          # 1~6월 학습 → 7~8월 평가, 미리 예측(M1)
    uv run --group model models/compare.py val m2          # 실시간 예측(M2, 3정거장 전 빈자리 추가)
    uv run --group model models/compare.py test m1 --only lightgbm   # 고른 모델만 최종 시험

모든 후보가 같은 특징 표(models/features.py), 같은 학습 표본, 같은 평가 행을 쓴다.
학습 기간 마지막 21일은 조기 종료와 사후 보정(Beta 보정) 전용으로 떼어 둔다.
비교 대상 '기준선'은 te_b1(노선×정류장×출발 10분×요일 유형의 학습 기간 만석률)이다.
"""
import argparse
import sys
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import poisson
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data/lake/work"
OUT = ROOT / "data/lake/gold/model_compare"
CALIB_DAYS = 21
FOLDS = 5
# 날짜 묶음(OOF) 규칙 하나를 모든 단계가 쓴다(12-06 점검: DuckDB hash와 pandas hash 두 체계였음).
# '1월 1일부터 날 수 % 5'도 시험했으나 검증 M2 위험 칸 Brier 0.06695 → 0.06816으로 나빠져 기존 DuckDB hash를 기준으로 통일한다.
FOLD_SQL = f"(hash(service_date::DATE) % {FOLDS})"


def date_fold(dates):
    """FOLD_SQL과 같은 값(DuckDB로 계산). 날짜 열(pandas)을 받아 numpy 배열."""
    con = duckdb.connect()
    con.register("d", pd.DataFrame({"service_date": pd.to_datetime(dates).dt.date.to_numpy()}))
    return con.sql(f"SELECT {FOLD_SQL} AS f FROM d").df().f.to_numpy()
CASE = (216000107, 206000544)  # 3103 화랑공원남편
CATS = ["dtype", "univ_state"]
NUMS = ["start_min", "stop_index", "univ_week", "is_bridge", "is_labor_day", "is_year_end", "days_before_break",
        "days_after_break", "ev_transit", "ev_snow", "rain_mm", "temp_c", "snow_cm", "cap",
        "te_l0", "te_b0", "te_b1", "te_stop", "te_l0_n", "te_b0_n", "te_b1_n", "te_stop_n"]
LGB_PARAMS = {"learning_rate": 0.05, "num_leaves": 127, "min_data_in_leaf": 200, "feature_fraction": 0.8,
              "verbose": -1, "num_threads": 6}
MODELS = ["logistic", "lightgbm", "xgboost", "catboost", "lightgbm_count"]


def load(window, feature_set):
    df = duckdb.sql(f"SELECT * FROM read_parquet('{(WORK / f'features_{window}.parquet').as_posix()}')").df()
    nums = NUMS + (["seat_k3"] if feature_set == "m2" else [])
    for c in CATS:
        df[c] = df[c].fillna("na").astype("category")
    for c in nums:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float32")
    train = df[~df.is_eval]
    cut = train.service_date.max() - pd.Timedelta(days=CALIB_DAYS)
    fit, calib = train[train.service_date <= cut], train[train.service_date > cut]
    return fit, calib, df[df.is_eval], nums


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class BetaCalibrator:
    """Beta 보정: logit(q) = a·ln p − b·ln(1−p) + c (Kull et al.). 보정 전용 기간에서 맞춘다."""

    def fit(self, p, y):
        self.lr = LogisticRegression(C=1e6, max_iter=1000).fit(self._x(p), y)
        return self

    def _x(self, p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return np.column_stack([np.log(p), -np.log(1 - p)])

    def predict(self, p):
        return self.lr.predict_proba(self._x(p))[:, 1]


def design(df, nums, ref=None):
    """로지스틱용: 수치 표준화 + 범주 원-핫 + 만석률 특징의 로짓."""
    x = df[nums].copy()
    for c in [n for n in nums if n.startswith("te_") and not n.endswith("_n")]:
        x[c] = logit(x[c].to_numpy())
    for c in [n for n in nums if n.endswith("_n")]:
        x[c] = np.log1p(x[c])
    x = x.fillna(x.median() if ref is None else ref["median"])
    x = pd.concat([x, pd.get_dummies(df[CATS], dtype="float32")], axis=1)
    if ref is None:
        ref = {"median": df[nums].median(), "mean": x.mean(), "std": x.std().replace(0, 1), "cols": x.columns}
    x = x.reindex(columns=ref["cols"], fill_value=0)
    return ((x - ref["mean"]) / ref["std"]).to_numpy("float32"), ref


def train_predict(name, fit, calib, ev, nums):
    """학습 후 (보정 기간 예측, 평가 예측)을 돌려준다."""
    X = lambda d: d[nums + CATS]
    if name == "logistic":
        xf, ref = design(fit, nums)
        m = LogisticRegression(max_iter=300).fit(xf, fit.y)
        return m.predict_proba(design(calib, nums, ref)[0])[:, 1], m.predict_proba(design(ev, nums, ref)[0])[:, 1]
    if name in ("lightgbm", "lightgbm_count"):
        import lightgbm as lgb
        count = name == "lightgbm_count"
        target = (lambda d: d.seat_before) if count else (lambda d: d.y)
        params = LGB_PARAMS | {"objective": "poisson" if count else "binary"}
        m = lgb.train(params, lgb.Dataset(X(fit), target(fit)), 2000, valid_sets=[lgb.Dataset(X(calib), target(calib))],
                      callbacks=[lgb.early_stopping(50, verbose=False)])
        pc, pe = m.predict(X(calib)), m.predict(X(ev))
        return (poisson.cdf(1, pc), poisson.cdf(1, pe)) if count else (pc, pe)
    if name == "xgboost":
        import xgboost as xgb
        dm = lambda d: xgb.DMatrix(X(d), d.y, enable_categorical=True)
        dc = dm(calib)
        m = xgb.train({"objective": "binary:logistic", "eta": 0.05, "max_depth": 8, "min_child_weight": 50,
                       "subsample": 0.8, "colsample_bytree": 0.8, "tree_method": "hist", "nthread": 6, "eval_metric": "logloss"},
                      dm(fit), 2000, evals=[(dc, "calib")], early_stopping_rounds=50, verbose_eval=False)
        it = (0, m.best_iteration + 1)
        return m.predict(dc, iteration_range=it), m.predict(dm(ev), iteration_range=it)
    if name == "catboost":
        from catboost import CatBoostClassifier
        m = CatBoostClassifier(iterations=2000, learning_rate=0.08, depth=8, thread_count=6, verbose=0,
                               cat_features=CATS, early_stopping_rounds=50)
        to = lambda d: X(d).assign(**{c: d[c].astype(str) for c in CATS})
        m.fit(to(fit), fit.y, eval_set=(to(calib), calib.y))
        return m.predict_proba(to(calib))[:, 1], m.predict_proba(to(ev))[:, 1]
    raise ValueError(name)


def scores(p, y):
    y = np.asarray(y)
    return {"brier": round(float(np.mean((p - y) ** 2)), 5),
            "logloss": round(float(-np.mean(y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))), 5),
            "auc": round(float(roc_auc_score(y, p)), 4) if 0 < y.sum() < len(y) else None}


def report(p, ev):
    risky = (ev.te_b0 >= 0.05).to_numpy()
    case = ((ev.route_id == CASE[0]) & (ev.stop_id == CASE[1])).to_numpy()
    bins = np.minimum((p * 10).astype(int), 9)
    calib = [{"bin": b / 10, "rows": int((bins == b).sum()), "predicted": round(float(p[bins == b].mean()), 3),
              "observed": round(float(ev.y.to_numpy()[bins == b].mean()), 3)} for b in range(10) if (bins == b).any()]
    return {"candidate": scores(p, ev.y), "risky_te_b0_ge_5pct": scores(p[risky], ev.y[risky]),
            "case_3103": scores(p[case], ev.y[case]) | {"rows": int(case.sum()), "full": int(ev.y[case].sum())},
            "calibration": calib}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("window", choices=["val", "test"])
    ap.add_argument("feature_set", choices=["m1", "m2"])
    ap.add_argument("--only", nargs="*", default=MODELS)
    a = ap.parse_args()
    fit, calib, ev, nums = load(a.window, a.feature_set)
    print("행: 학습", len(fit), "보정", len(calib), "평가", len(ev), "평가 만석률", round(ev.y.mean(), 4))
    result = {"window": a.window, "feature_set": a.feature_set, "rows": {"fit": len(fit), "calib": len(calib), "eval": len(ev)},
              "baseline_te_b1": report(ev.te_b1.to_numpy(), ev)}
    for name in a.only:
        t0 = time.time()
        pc, pe = train_predict(name, fit, calib, ev, nums)
        beta = BetaCalibrator().fit(pc, calib.y.to_numpy())
        result[name] = {"seconds": round(time.time() - t0), "raw": report(pe, ev), "beta": report(beta.predict(pe), ev)}
        r = result[name]
        print(name, r["seconds"], "초 | 위험 칸 raw", r["raw"]["risky_te_b0_ge_5pct"], "beta", r["beta"]["risky_te_b0_ge_5pct"], flush=True)
    print("기준선", result["baseline_te_b1"]["risky_te_b0_ge_5pct"])
    OUT.mkdir(parents=True, exist_ok=True)
    from runlog import save_result
    save_result(OUT / f"{a.window}_{a.feature_set}.json", result, inputs=[WORK / f"features_{a.window}.parquet"])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("compare"):
        main()
