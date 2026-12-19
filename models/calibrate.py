"""실시간 예측(M2)의 확률 보정 비교 (TASKS 3-5).

    uv run --group model models/calibrate.py

- 모델 하나: '도착까지 남은 분(lead_min)'과 그 시점까지 알려진 빈자리(seat_lead), 남은 정류장 수·평소 감소(rem·drop, 3-4b)를 입력으로 받는 LightGBM.
  학습 행마다 남은 분을 5·10·15·20·30·45 중 하나로 무작위 배정한다(결정 0007과 같은 특징·설정).
- 보정 후보: 없음, Platt(로짓 위 로지스틱), Beta, 등위 회귀(isotonic), Venn-Abers(IVAP).
  모두 학습 기간 마지막 21일(보정 전용)에서 맞추고 7~8월 검증 행에서 평가한다. 시험 기간(9~10월)은 보지 않는다.
- 고르는 순서: 위험 칸 보정 오차(예측 10개 구간의 |예측-실제| 행 수 가중 평균, ECE) → 위험 칸 Brier.
  목표는 TASKS 4-1의 '구간별 2%p 안'.
"""
import sys
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from venn_abers import VennAbers

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare  # noqa: E402
import lead_time  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/lake/gold/model_compare/calibration_val.json"
LEADS = lead_time.LEADS


# 12-06: 3-4b 남은 정류장 수 추가. drop·exp_seat는 칸 오류로 0이었다(troubleshooting #40), 다시 시험할 때까지 뺀다(3-4h)
LEAD_COLS = ["seat_lead", "rem_lead", "lead_min"]
GAP_COLS = ["hw_lead", "pseat_lead"]  # F038: 그 시점 빈자리를 잡은 정류장의 앞차 간격(분)·앞차 빈자리


def assign_lead(d, leads):
    idx = np.searchsorted(LEADS, leads)
    rows = np.arange(len(d))
    pick = lambda c: np.column_stack([d[f"{c}_t{t}"].to_numpy("float32") for t in LEADS])[rows, idx]
    d = d.copy()
    d["seat_lead"], d["lead_min"] = pick("seat"), leads.astype("float32")
    d["rem_lead"], d["drop_lead"] = pick("rem"), pick("drop")
    d["exp_seat_lead"] = d.seat_lead - d.drop_lead
    if "hw_t5" in d:
        d["hw_lead"], d["pseat_lead"] = pick("hw"), pick("pseat")
    return d


class Platt:
    def fit(self, p, y):
        self.m = LogisticRegression(C=1e6, max_iter=1000).fit(compare.logit(p)[:, None], y)
        return self

    def predict(self, p):
        return self.m.predict_proba(compare.logit(p)[:, None])[:, 1]


class Isotonic:
    def fit(self, p, y):
        self.m = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p, y)
        return self

    def predict(self, p):
        return self.m.predict(p)


class IVAP:
    def fit(self, p, y):
        self.m = VennAbers().fit(np.c_[1 - p, p], y)
        return self

    def predict(self, p, width=False):
        q, p01 = self.m.predict_proba(np.c_[1 - p, p])
        return (q[:, 1], p01[:, 1] - p01[:, 0]) if width else q[:, 1]


def calib_table(p, y):
    bins = np.minimum((p * 10).astype(int), 9)
    rows = []
    for b in range(10):
        m = bins == b
        if m.any():
            rows.append({"bin": b / 10, "rows": int(m.sum()), "predicted": round(float(p[m].mean()), 3),
                         "observed": round(float(y[m].mean()), 3)})
    ece = sum(r["rows"] * abs(r["predicted"] - r["observed"]) for r in rows) / len(p)
    worst = max((abs(r["predicted"] - r["observed"]) for r in rows if 0.1 <= r["bin"] <= 0.7 and r["rows"] >= 1000), default=None)
    return {"ece": round(ece, 4), "worst_gap_10_80": None if worst is None else round(worst, 3), "table": rows}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    fit, calib, ev, nums = compare.load("val", "m1")
    fit, calib, ev = lead_time.attach_leads(fit, calib, ev)
    rng = np.random.default_rng(0)
    fit = assign_lead(fit, rng.choice(LEADS, len(fit)))
    calib = assign_lead(calib, rng.choice(LEADS, len(calib)))
    cols = nums + LEAD_COLS + compare.CATS
    t0 = time.time()
    model = lgb.train(compare.LGB_PARAMS | {"objective": "binary"}, lgb.Dataset(fit[cols], fit.y), 2000,
                      valid_sets=[lgb.Dataset(calib[cols], calib.y)], callbacks=[lgb.early_stopping(50, verbose=False)])
    train_seconds = round(time.time() - t0)
    print("학습", train_seconds, "초, 나무", model.best_iteration, flush=True)

    pc, yc = model.predict(calib[cols]), calib.y.to_numpy()
    methods = {"none": None, "platt": Platt().fit(pc, yc), "beta": compare.BetaCalibrator().fit(pc, yc),
               "isotonic": Isotonic().fit(pc, yc), "venn_abers": IVAP().fit(pc, yc)}
    risky = (ev.te_b0 >= 0.05).to_numpy()
    case = ((ev.route_id == compare.CASE[0]) & (ev.stop_id == compare.CASE[1])).to_numpy()
    result = {"train_seconds": train_seconds, "trees": model.best_iteration, "rows": {"fit": len(fit), "calib": len(calib), "eval": len(ev)}}
    pooled = {k: ([], []) for k in methods}
    for t in LEADS:
        e = assign_lead(ev, np.full(len(ev), t))
        raw, y = model.predict(e[cols]), e.y.to_numpy()
        result[f"lead_{t}"] = {}
        for name, m in methods.items():
            p = raw if m is None else m.predict(raw)
            r = {"risky": compare.scores(p[risky], y[risky]) | calib_table(p[risky], y[risky]),
                 "case_3103": compare.scores(p[case], y[case])}
            if name == "venn_abers":
                r["mean_interval_width_risky"] = round(float(m.predict(raw[risky], width=True)[1].mean()), 4)
            r["risky"].pop("table") if t != 5 and t != 15 else None
            result[f"lead_{t}"][name] = r
            pooled[name][0].append(p[risky]), pooled[name][1].append(y[risky])
        line = {n: (v["risky"]["brier"], v["risky"]["ece"], v["risky"]["worst_gap_10_80"]) for n, v in result[f"lead_{t}"].items()}
        print(t, "분 전 (Brier, ECE, 최대 구간 차):", line, flush=True)
    result["pooled_risky"] = {n: compare.scores(np.concatenate(a), np.concatenate(b)) | calib_table(np.concatenate(a), np.concatenate(b))
                              for n, (a, b) in pooled.items()}
    print("전체 시점 합침:", {n: (v["brier"], v["ece"], v["worst_gap_10_80"]) for n, v in result["pooled_risky"].items()})
    from runlog import save_result
    save_result(OUT, result, inputs=[compare.WORK / "features_val.parquet", lead_time.LEAD])


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("calibrate"):
        main()
