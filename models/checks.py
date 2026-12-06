"""특징 표 자동 검사 (12-06 점검 1차). 누출·오류가 두 번(troubleshooting #39 누출, #40 전부 0인 특징) 사람 눈으로만 잡혀서 만든다.

    uv run --group model models/checks.py lead [parquet]   # 시점 특징: 값이 하나뿐인 열, 자기·뒤 정류장 값 사용
    uv run --group model models/checks.py features val     # 특징 표: 값이 하나뿐인 열, 학습·평가 단일 특징 AUC 차

- constant: 값이 하나뿐인(또는 전부 빈) 열은 계산 오류일 가능성이 높다(#40).
- lead_order: rem_tT(사이 정류장 수)가 음수면 자기 또는 뒤 정류장 값을 쓴 것(#37 유형).
- auc_gap: 특징 하나만으로 잰 AUC가 학습 행에서 평가 행보다 크게 높으면 학습 행에만 정답이 섞인 것(#39 유형).
"""
import sys
from pathlib import Path

import duckdb
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data/lake/work"
AUC_GAP = 0.03  # 12-06 측정: 정상 특징의 학습-평가 차 최대 0.012(val·test). 학습 행에만 정답 1/20을 섞은 가짜 누출은 0.036
ALLOW_CONSTANT = {"is_year_end", "ev_snow"}  # 1~10월 자료에 연말·폭설 사건일이 없어 0뿐(정상). 11월 이후 자료가 들어오면 뺀다


class CheckFailed(ValueError):
    pass


def constant(path, cols):
    """값이 하나뿐인 열 목록."""
    q = ", ".join(f"count(DISTINCT {c})" for c in cols)
    counts = duckdb.sql(f"SELECT {q} FROM read_parquet('{Path(path).as_posix()}')").fetchall()[0]
    return [c for c, n in zip(cols, counts, strict=False) if n <= 1]


def lead_order(path, leads):
    q = ", ".join(f"min(rem_t{t})" for t in leads)
    mins = duckdb.sql(f"SELECT {q} FROM read_parquet('{Path(path).as_posix()}')").fetchall()[0]
    return {f"rem_t{t}": m for t, m in zip(leads, mins, strict=False) if m is not None and m < 0}


def _auc(x, y):
    """단일 특징 AUC(방향 무관, 빈 값 제외). 순위 기반."""
    m = ~np.isnan(x)
    x, y = x[m], y[m]
    if len(y) == 0 or y.min() == y.max() or len(np.unique(x)) < 2:
        return None
    r = np.argsort(np.argsort(x, kind="stable"), kind="stable") + 1.0
    pos = y == 1
    auc = (r[pos].sum() - pos.sum() * (pos.sum() + 1) / 2) / (pos.sum() * (~pos).sum())
    return max(auc, 1 - auc)


def auc_gap(train, ev, cols, y="y"):
    """학습 AUC - 평가 AUC가 AUC_GAP을 넘는 특징."""
    out = {}
    for c in cols:
        a = _auc(train[c].to_numpy("float64"), train[y].to_numpy())
        b = _auc(ev[c].to_numpy("float64"), ev[y].to_numpy())
        if a is not None and b is not None and a - b > AUC_GAP:
            out[c] = (round(a, 3), round(b, 3))
    return out


def check_lead(path, leads):
    bad = {"constant": constant(path, [f"{c}_t{t}" for t in leads for c in ("seat", "rem", "drop")]),
           "lead_order": lead_order(path, leads)}
    print("시점 특징 검사", path, bad, flush=True)
    if any(bad.values()):
        raise CheckFailed(f"시점 특징 검사 실패: {bad}")


def check_features(window, nums):
    path = WORK / f"features_{window}.parquet"
    bad = {"constant": [c for c in constant(path, nums) if c not in ALLOW_CONSTANT]}
    df = duckdb.sql(f"SELECT {', '.join(nums)}, y, is_eval FROM read_parquet('{path.as_posix()}') USING SAMPLE 2000000").df()
    if df.is_eval.any() and (~df.is_eval).any():
        bad["auc_gap"] = auc_gap(df[~df.is_eval], df[df.is_eval], nums)
    print("특징 표 검사", window, bad, flush=True)
    if any(bad.values()):
        raise CheckFailed(f"특징 표 검사 실패: {bad}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if sys.argv[1] == "lead":
        import lead_time
        check_lead(sys.argv[2] if len(sys.argv) > 2 else lead_time.LEAD, lead_time.LEADS)
    else:
        import compare
        check_features(sys.argv[2], compare.NUMS + ["seat_k3"])
