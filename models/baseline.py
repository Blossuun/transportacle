"""기준선: 과거 같은 조건에서 만석이었던 비율과 걸린 시간 중앙값 (docs/decisions/0006-baseline-evaluation.md).

    uv run models/baseline.py            # 표 만들기 + 검증(1~6월 학습, 7~8월)으로 축소 강도 고르기 + 시험(1~8월 학습, 9~10월)
    uv run models/baseline.py --reuse    # 만들어 둔 학습 행(work)을 다시 씀

예측 대상(편 × 정류장):
- 못 탈 확률: 정류장에 왔을 때 빈자리(직전까지의 마지막 값)가 1석 이하일 확률. 안내표의 '2석 이상이면 탈 수 있음'과 같은 기준.
- 도착: 첫 정류장 출발부터 이 정류장 도착까지 걸린 분의 중앙값(1분 단위).
조건(칸): 노선 × 정류장 × 첫 정류장 출발 10분 단위(시각표 대신) 위에 B1 요일 유형, B2 학기·특수일을 더한다.
표본이 적은 칸은 윗단계 값으로 당긴다: p = (만석 수 + m × 윗단계 p) / (편 수 + m).

계산 방식: 행 1억여 개를 한 번만 읽어 (B2 칸 × 기간 × 걸린 분) 집계표 `hist`를 만든다. 이후 학습·예측·평가는
모두 이 표에서 한다. 같은 칸의 행은 예측이 같으므로 Brier·로그 손실·보정·AUC를 칸 합계로 정확히 계산할 수 있다.
도착 중앙값과 절대오차는 걸린 시간을 1분 단위로 반올림해 계산한다.
"""
import argparse
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
VISITS = (ROOT / "data/lake/silver/stop_visit/*/*.parquet").as_posix()
CALENDAR = (ROOT / "data/lake/silver/calendar_day/data.parquet").as_posix()
ROWS = ROOT / "data/lake/work/baseline_rows.parquet"
OUT = ROOT / "data/lake/gold/baseline"
CASE = {"route_id": 216000107, "stop_id": 206000544}  # 3103 화랑공원남편
M_CANDIDATES = [1, 3, 10, 30, 100]
LEVELS = {  # 이름: (칸 열, 윗단계 이름)
    "L0": (["route_id", "stop_id"], None),
    "B0": (["route_id", "stop_id", "slot"], "L0"),
    "B1": (["route_id", "stop_id", "slot", "dtype"], "B0"),
    "B2": (["route_id", "stop_id", "slot", "dtype", "term", "special"], "B1"),
}


def build_rows(con):
    """편 × 정류장 학습 행. 빈자리를 모르는 행(편의 첫 카드 태그 전)은 뺀다."""
    ROWS.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"""
    COPY (
      WITH v AS (
        SELECT service_date, route_id, stop_id, trip_key, stop_index,
               arrival_time, min(departure_time) OVER (PARTITION BY trip_key) AS trip_start,
               last_value(remain_seat_after IGNORE NULLS) OVER (
                 PARTITION BY trip_key ORDER BY stop_index ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS seat_before
        FROM read_parquet('{VISITS}'))
      SELECT v.service_date, v.route_id, v.stop_id,
             strftime(time_bucket(INTERVAL 10 MINUTE, v.trip_start + INTERVAL 9 HOUR), '%H:%M') AS slot,
             CASE WHEN c.is_offday AND c.dow = 6 AND NOT c.is_holiday THEN 'sat'
                  WHEN c.is_offday THEN 'sun_holiday'
                  WHEN c.dow = 1 THEN 'mon' WHEN c.dow = 5 THEN 'fri' ELSE 'tue_thu' END AS dtype,
             c.univ_state IN ('학기', '중간고사', '기말고사') AS term,
             NOT c.is_offday AND (c.is_bridge OR c.is_labor_day OR c.is_year_end
                                  OR c.days_before_long_break = 1 OR c.days_after_long_break = 1) AS special,
             (v.seat_before <= 1)::INT AS y,
             date_diff('second', v.trip_start, v.arrival_time) / 60.0 AS minutes
      FROM v JOIN read_parquet('{CALENDAR}') c ON c.date = v.service_date
      WHERE v.seat_before IS NOT NULL AND v.arrival_time IS NOT NULL AND v.arrival_time >= v.trip_start
    ) TO '{ROWS.as_posix()}' (FORMAT parquet)""")


PERIODS = "CASE WHEN service_date < '2026-07-01' THEN 1 WHEN service_date < '2026-09-01' THEN 2 ELSE 3 END"
B2 = LEVELS["B2"][0]


def build_hist(con):
    """(B2 칸, 기간, 걸린 분) 집계. 기간 1 = 1~6월, 2 = 7~8월, 3 = 9~10월."""
    k = ", ".join(B2)
    con.execute(f"""CREATE OR REPLACE TABLE hist AS
        SELECT {k}, {PERIODS} AS period, round(minutes)::INT AS minute, count(*) n, sum(y) pos
        FROM read_parquet('{ROWS.as_posix()}') GROUP BY ALL""")


def fit_counts(con, periods):
    """학습 기간의 단계별 편 수·만석 수와 도착 중앙값. m과 무관하므로 학습 기간마다 한 번만 계산한다."""
    where = f"period IN ({','.join(map(str, periods))})"
    for name, (keys, _) in LEVELS.items():
        k = ", ".join(keys)
        con.execute(f"""CREATE OR REPLACE TABLE raw_{name} AS
            WITH h AS (SELECT {k}, minute, sum(n) n, sum(pos) pos FROM hist WHERE {where} GROUP BY ALL),
            c AS (SELECT *, sum(n) OVER (PARTITION BY {k} ORDER BY minute) cum, sum(n) OVER (PARTITION BY {k}) tot FROM h)
            SELECT {k}, sum(n) n, sum(pos) pos, min(minute) FILTER (WHERE cum * 2 >= tot) med_min FROM c GROUP BY ALL""")


def fit(con, m):
    """편 수·만석 수 표에 축소 공식을 적용한다."""
    for name, (keys, parent) in LEVELS.items():
        k = ", ".join(keys)
        if parent is None:
            g = con.execute(f"SELECT sum(pos) / sum(n) FROM raw_{name}").fetchall()[0][0]
            con.execute(f"""CREATE OR REPLACE TABLE fit_{name} AS
                SELECT {k}, n, (pos + {m} * {g}) / (n + {m}) p, med_min FROM raw_{name}""")
        else:
            pk = LEVELS[parent][0]
            on = " AND ".join(f"r.{c} = f.{c}" for c in pk)
            con.execute(f"""CREATE OR REPLACE TABLE fit_{name} AS
                SELECT {", ".join("r." + c for c in keys)}, r.n, (r.pos + {m} * f.p) / (r.n + {m}) p,
                       CASE WHEN r.n >= 5 THEN r.med_min ELSE f.med_min END med_min
                FROM raw_{name} r JOIN fit_{parent} f ON {on}""")


def predict(con, period):
    """시험 기간의 (B2 칸, 걸린 분)마다 단계별 예측을 붙인다. 학습에 없던 칸은 윗단계 값을 쓴다."""
    joins, cols = [], []
    for name, (keys, _) in LEVELS.items():
        on = " AND ".join(f"t.{c} = {name}.{c}" for c in keys)
        joins.append(f"LEFT JOIN fit_{name} {name} ON {on}")
    # 학습에 없던 노선·정류장은 학습 전체 만석률과 전체 중앙값으로 채운다.
    g, gm = con.execute("SELECT sum(pos) / sum(n), (SELECT median(med_min) FROM raw_L0) FROM raw_L0").fetchall()[0]
    chain = []
    for name in LEVELS:
        chain.insert(0, name)
        cols.append(f"coalesce({', '.join(c + '.p' for c in chain)}, {g}) p_{name}")
        cols.append(f"coalesce({', '.join(c + '.med_min' for c in chain)}, {gm}) m_{name}")
    con.execute(f"""CREATE OR REPLACE TABLE pred AS
        SELECT t.route_id, t.stop_id, t.minute, t.n, t.pos, {", ".join(cols)}
        FROM (SELECT {", ".join(B2)}, minute, sum(n) n, sum(pos) pos FROM hist WHERE period = {period} GROUP BY ALL) t
        {" ".join(joins)}""")


def metrics(con, where="TRUE"):
    out = {}
    n, pos = con.execute(f"SELECT sum(n), sum(pos) FROM pred WHERE {where}").fetchall()[0]
    out["rows"], out["full_rate"] = int(n), round(pos / n, 4)
    for name in LEVELS:
        p, mm = f"p_{name}", f"m_{name}"
        brier, ll, mae = con.execute(f"""SELECT sum(n * {p} ^ 2 - 2 * {p} * pos + pos) / sum(n),
            -sum(pos * ln(greatest({p}, 1e-6)) + (n - pos) * ln(greatest(1 - {p}, 1e-6))) / sum(n),
            sum(n * abs({mm} - minute)) / sum(n) FROM pred WHERE {where}""").fetchall()[0]
        # AUC: 예측값이 같은 묶음끼리 정렬해, 만석 편보다 낮게 예측된 비만석 편 수를 센다(동점은 절반).
        auc = con.execute(f"""WITH g AS (SELECT {p} p, sum(pos) pos, sum(n - pos) neg FROM pred WHERE {where} GROUP BY 1),
            c AS (SELECT *, coalesce(sum(neg) OVER (ORDER BY p ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0) below FROM g)
            SELECT sum(pos * (below + neg / 2.0)) / (sum(pos) * sum(neg)) FROM c""").fetchall()[0][0]
        out[name] = {"brier": round(brier, 5), "logloss": round(ll, 5), "auc": round(auc, 4) if auc else None,
                     "arrival_mae_min": round(mae, 2)}
    out["brier_climatology"] = round((pos / n) * (1 - pos / n), 5)
    return out


def calibration(con, name, where="TRUE"):
    return [dict(zip(("bin", "rows", "predicted", "observed"), r, strict=False)) for r in con.execute(f"""
        SELECT least(floor(p_{name} * 10), 9) / 10 b, sum(n)::BIGINT, round(sum(n * p_{name}) / sum(n), 3), round(sum(pos) / sum(n), 3)
        FROM pred WHERE {where} GROUP BY 1 ORDER BY 1""").fetchall()]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--reuse", action="store_true")
    args = ap.parse_args()
    db = ROOT / "data/lake/work/baseline.duckdb"
    con = duckdb.connect(db.as_posix())
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET memory_limit = '8GB'")
    con.execute("SET preserve_insertion_order = false")
    if not (args.reuse and ROWS.exists()):
        build_rows(con)
    build_hist(con)
    print("집계 칸", con.execute("SELECT count(*), sum(n) FROM hist").fetchall())

    # 축소 강도 m은 시험 기간을 보지 않고 검증(1~6월 학습 → 7~8월)에서 고른다.
    fit_counts(con, [1])
    val = {}
    for m in M_CANDIDATES:
        fit(con, m)
        predict(con, 2)
        val[m] = metrics(con)["B2"]["brier"]
        print("검증 m", m, val[m])
    m = min(val, key=val.get)

    fit_counts(con, [1, 2])
    fit(con, m)
    predict(con, 3)
    case = f"route_id = {CASE['route_id']} AND stop_id = {CASE['stop_id']}"
    result = {
        "m": m, "validation_brier_B2": {str(k): v for k, v in val.items()},
        "train": "2026-01-01 ~ 2026-08-31", "test": "2026-09-01 ~ 2026-10-31",
        "all": metrics(con), "case_3103_hwarang": metrics(con, case),
        # 학습 기간에 만석률 5% 이상이던 칸(B0)만: 만석이 날 일이 없는 행이 AUC를 부풀리지 않게 한다.
        "risky_cells_B0_ge_5pct": metrics(con, "p_B0 >= 0.05"),
        "unseen_rows": con.execute("SELECT sum(n) FROM pred p WHERE NOT EXISTS (SELECT 1 FROM fit_L0 f WHERE f.route_id = p.route_id AND f.stop_id = p.stop_id)").fetchall()[0][0],
        "calibration_all_B2": calibration(con, "B2"), "calibration_case_B2": calibration(con, "B2", case),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "metrics.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("baseline"):
        main()
