"""최종 실시간 모델(M2) 학습·저장 (TASKS 3-6).

재학습(1~10월, 약 2시간):
    uv run models/features.py window full && uv run --group model models/lead_time.py lead full && uv run --group model models/train_final.py

- 모델: calibrate.py와 같은 LightGBM 하나. 입력은 출발 전 특징(compare.NUMS·CATS) + 도착까지 남은 분(lead_min)과
  그 시점 빈자리·남은 정류장 수(calibrate.LEAD_COLS). 학습 행마다 남은 분을 5~45분 중 하나로 무작위 배정.
- 마지막 21일은 조기 종료용. 그 기간 예측·정답을 재보정 D(직전 28일 중 같은 조건, findings 12-06)의 첫 자료로 저장한다.
- 산출물은 data/lake/gold/model/m2/(Git 제외): model.txt, meta.json, recalib_seed.parquet,
  te_*.parquet·cap.parquet·encodings.json(features.py). drop.parquet(lead_time.py)는 아직 모델 입력이 아니다(3-4h).
"""
import json
import platform
import sys
import time
from pathlib import Path

import duckdb
import lightgbm as lgb
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibrate  # noqa: E402
import compare  # noqa: E402
import lead_time  # noqa: E402
import recalibrate  # noqa: E402

MODEL_DIR = lead_time.MODEL_DIR
GAP = "--gap" in sys.argv  # F038: 앞차 간격·앞차 빈자리를 더한 M3를 gold/model/m3/에(M2는 그대로)
SHARED = ["te_l0", "te_b0", "te_b1", "te_stop", "cap", "eta", "drop"]  # features.py·lead_time.py 산출물(M2와 같은 표)


def main():
    global MODEL_DIR
    sys.stdout.reconfigure(encoding="utf-8")
    if GAP:
        import shutil
        src, MODEL_DIR = MODEL_DIR, MODEL_DIR.parent / "m3"
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        for f in [f"{n}.parquet" for n in SHARED] + ["encodings.json"]:
            shutil.copy2(src / f, MODEL_DIR / f)
    fit, calib, _, nums = compare.load("full", "m1")
    fit, calib = lead_time.attach_leads(fit, calib, path=lead_time.LEAD_FULL)
    rng = np.random.default_rng(0)
    fit = calibrate.assign_lead(fit, rng.choice(calibrate.LEADS, len(fit)))
    calib = calibrate.assign_lead(calib, rng.choice(calibrate.LEADS, len(calib)))
    cols = nums + calibrate.LEAD_COLS + (calibrate.GAP_COLS if GAP else []) + compare.CATS
    t0 = time.time()
    model = lgb.train(compare.LGB_PARAMS | {"objective": "binary"}, lgb.Dataset(fit[cols], fit.y), 2000,
                      valid_sets=[lgb.Dataset(calib[cols], calib.y)], callbacks=[lgb.early_stopping(50, verbose=False)])
    seconds = round(time.time() - t0)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    model.save_model(str(MODEL_DIR / "model.txt"), num_iteration=model.best_iteration)

    p = model.predict(calib[cols], num_iteration=model.best_iteration)
    seed = calib[["service_date", "route_id", "stop_id", "lead_min", "te_b0", "y"]].assign(
        p=p, cond=recalibrate.condition(calib).to_numpy())
    seed.to_parquet(MODEL_DIR / "recalib_seed.parquet", index=False)

    risky = (calib.te_b0 >= 0.05).to_numpy()
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import _commit
    meta = {
        "task": "F038" if GAP else "3-6", "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "commit": _commit(),
        "train_dates": [str(fit.service_date.min().date()), str(fit.service_date.max().date())],
        "early_stop_dates": [str(calib.service_date.min().date()), str(calib.service_date.max().date())],
        "rows": {"fit": len(fit), "early_stop": len(calib)},
        "features": cols, "categorical": {c: list(fit[c].cat.categories) for c in compare.CATS},
        "leads_min": calibrate.LEADS, "label": "도착 때 빈자리(seat_before) ≤ 1",
        "params": compare.LGB_PARAMS, "best_iteration": model.best_iteration, "train_seconds": seconds,
        "early_stop_scores": {"all": compare.scores(p, calib.y.to_numpy()),
                              "risky_te_b0_ge_5pct": compare.scores(p[risky], calib.y.to_numpy()[risky])},
        "recalibration": "매일 등위 회귀, 직전 28일 중 같은 조건(recalibrate.condition). 첫 자료 recalib_seed.parquet(21일)",
        "versions": {"python": platform.python_version(), "lightgbm": lgb.__version__, "numpy": np.__version__,
                     "pandas": pd.__version__, "duckdb": duckdb.__version__},
    }
    (MODEL_DIR / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("학습", seconds, "초, 나무", model.best_iteration, "| 조기 종료 기간", meta["early_stop_scores"], flush=True)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("train_final", gap=GAP):
        main()
