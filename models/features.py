"""모델 비교용 특징 표 (docs/decisions/0007-model-selection.md).

    uv run models/features.py base           # 전체 기간 기본 행(1회, 수 분)
    uv run models/features.py window val     # 1~6월 학습 / 7~8월 평가
    uv run models/features.py window test    # 1~8월 학습 / 9~10월 평가
    uv run models/features.py window full    # 최종 모델(3-6): 1~10월 전체 학습, 평가 없음. 실시간용 조회표도 저장
    uv run models/features.py eta            # ETA 조회표(노선별 핵심 정류장)만 다시 만든다

- 정답 y: 정류장에 왔을 때 빈자리(직전까지 마지막 카드 태그 값) 1석 이하 (결정 0006과 같음). seat_before는 빈자리 수 예측 후보용.
- 과거 만석률 특징(te_*)은 학습 기간에서만 계산한다. 학습 행은 날짜를 5묶음(compare.FOLD_SQL)으로 나눠 자기 묶음을 뺀 값을 쓴다(정답 누출 방지).
- 후보 행: 학습 기간 B0 칸(노선×정류장×출발 10분) 만석률 0.5% 이상. 나머지는 기준선 값을 쓴다.
- seat_k3: 3정거장 전까지의 마지막 빈자리(실시간 모델 M2 전용). 미리 예측(M1)에는 쓰지 않는다.
- 학습 행은 모든 후보 모델에 같은 무작위 표본(SAMPLE_TRAIN)을 쓴다.
"""
import json
import sys
from pathlib import Path

import duckdb

import feature_rules as fr  # 학습·서빙 공통 규칙(SQL 식, 상수, 날씨 변환)

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "data/lake/work"
VISITS = fr.SILVER_VISITS
CALENDAR = (ROOT / "data/lake/silver/calendar_day/data.parquet").as_posix()
BASE = WORK / "features_base.parquet"
WINDOWS = {"val": ("2026-07-01", "2026-08-31"), "test": ("2026-09-01", "2026-10-31"),
           "full": ("2026-11-01", "2026-10-31")}  # 평가 시작이 끝보다 뒤 = 모든 행이 학습
STOP_MAP = ROOT / "data/lake/gold/serving/stop_map.json"  # 노선별 핵심 정류장(build_stop_map)
MODEL_DIR = ROOT / "data/lake/gold/model/m2"  # 최종 모델 산출물(Git 제외: 차량ID별 좌석 수 포함)
SAMPLE_TRAIN = 4_000_000
SMOOTH, CANDIDATE = fr.SMOOTH, fr.CANDIDATE


def connect():
    con = duckdb.connect((WORK / "features.duckdb").as_posix())
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET memory_limit = '12GB'")
    con.execute("SET preserve_insertion_order = false")
    return con


def build_base(con):
    con.execute("CREATE OR REPLACE TABLE wx(tm VARCHAR, rn DOUBLE, ta DOUBLE, snow DOUBLE)")
    con.executemany("INSERT INTO wx VALUES (?, ?, ?, ?)",
                    fr.load_weather())
    con.execute(f"""
    COPY (
      WITH v AS (
        SELECT service_date, route_id, stop_id, vehicle_key, trip_key, stop_index, arrival_time,
               min(departure_time) OVER w_all AS trip_start,
               last_value(remain_seat_after IGNORE NULLS) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS seat_before,
               last_value(remain_seat_after IGNORE NULLS) OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND 3 PRECEDING) AS seat_k3
        FROM read_parquet('{VISITS}')
        WINDOW w AS (PARTITION BY trip_key ORDER BY stop_index), w_all AS (PARTITION BY trip_key))
      SELECT v.service_date, v.route_id, v.stop_id, v.vehicle_key, v.stop_index,
             {fr.slot_sql("v.trip_start")} AS slot,
             {fr.start_min_sql("v.trip_start")} AS start_min,
             date_diff('second', v.trip_start, v.arrival_time) / 60.0 AS minutes,
             {fr.DTYPE_SQL} AS dtype,
             c.univ_state, c.univ_week, c.is_bridge, c.is_labor_day, c.is_year_end,
             coalesce(c.days_before_long_break, {fr.BREAK_DEFAULT}) AS days_before_break,
             coalesce(c.days_after_long_break, {fr.BREAK_DEFAULT}) AS days_after_break,
             {fr.EV_TRANSIT_SQL} AS ev_transit, c.ev_snow,
             {fr.RAIN_SQL} AS rain_mm, {fr.TEMP_SQL} AS temp_c, {fr.SNOW_SQL} AS snow_cm,
             v.seat_k3, v.seat_before, (v.seat_before <= 1)::INT AS y
      FROM v JOIN read_parquet('{CALENDAR}') c ON c.date = v.service_date
      LEFT JOIN wx ON wx.tm = {fr.weather_key_sql("v.arrival_time")}
      WHERE v.seat_before IS NOT NULL AND v.arrival_time >= v.trip_start
    ) TO '{BASE.as_posix()}' (FORMAT parquet)""")


def build_eta(con):
    """실시간용 ETA 조회표(설계 0002 (4)·선택 3): 노선·정류장 stop_index·도착 10분 칸(KST)별, 목표 정류장 도착까지 걸린 분의 중앙값.
    1~10월 silver 전체. 목표는 노선별 핵심 정류장(stop_map.json routes[r].key_index, F027c). 목표 정류장에 도착한 편만 센다."""
    routes = json.loads(STOP_MAP.read_text(encoding="utf-8"))["routes"]
    keys = ", ".join(f"({int(r)}, {int(v['key_index'])})" for r, v in sorted(routes.items()))
    con.execute(f"""COPY (
      WITH k(route_id, key_index) AS (VALUES {keys}),
      tgt AS (SELECT v.route_id, v.trip_key, v.arrival_time AS tarr FROM read_parquet('{VISITS}') v
              JOIN k ON v.route_id = k.route_id AND v.stop_index = k.key_index)
      SELECT v.route_id, v.stop_index, {fr.slot_sql("v.arrival_time")} AS slot,
             median(date_diff('second', v.arrival_time, t.tarr) / 60.0) AS eta_min, count(*) AS n
      FROM read_parquet('{VISITS}') v JOIN tgt t USING (route_id, trip_key) JOIN k USING (route_id)
      WHERE v.stop_index < k.key_index AND v.arrival_time < t.tarr
      GROUP BY ALL ORDER BY ALL
    ) TO '{(MODEL_DIR / 'eta.parquet').as_posix()}' (FORMAT parquet)""")


def build_window(con, tag):
    import compare  # 날짜 묶음 규칙(FOLD_SQL)
    start, end = WINDOWS[tag]
    out = WORK / f"features_{tag}.parquet"
    con.execute(f"""CREATE OR REPLACE TEMP VIEW b AS SELECT *, CASE WHEN service_date < '{start}' THEN {compare.FOLD_SQL} ELSE -1 END AS fold
                    FROM read_parquet('{BASE.as_posix()}') WHERE service_date <= '{end}'""")
    g = con.execute("SELECT avg(y) FROM b WHERE fold >= 0").fetchall()[0][0]
    encodings = fr.TE_KEYS
    for name, keys in encodings.items():
        con.execute(f"""CREATE OR REPLACE TABLE {name}_f AS SELECT {keys}, fold, count(*) n, sum(y) pos FROM b WHERE fold >= 0 GROUP BY ALL""")
        con.execute(f"""CREATE OR REPLACE TABLE {name}_t AS SELECT {keys}, sum(n) n, sum(pos) pos FROM {name}_f GROUP BY ALL""")
    # 차량 좌석 수: 학습 기간에 관측된 최대 빈자리
    con.execute("""CREATE OR REPLACE TABLE cap AS SELECT vehicle_key, max(seat_k3) cap FROM b WHERE fold >= 0 GROUP BY 1""")
    sel, joins = [], []
    for name, keys in encodings.items():
        ks = [k.strip() for k in keys.split(",")]
        on_t = " AND ".join(f"{name}_t.{k} = b.{k}" for k in ks)
        on_f = on_t.replace(f"{name}_t.", f"{name}_f.") + f" AND {name}_f.fold = b.fold"
        joins += [f"LEFT JOIN {name}_t ON {on_t}", f"LEFT JOIN {name}_f ON {on_f}"]
        n = f"(coalesce({name}_t.n, 0) - coalesce({name}_f.n, 0))"
        pos = f"(coalesce({name}_t.pos, 0) - coalesce({name}_f.pos, 0))"
        sel += [f"{fr.te_sql(pos, n, g)} AS {name}", f"{n} AS {name}_n"]
    sel.append("(coalesce(te_b0_t.pos, 0) + " + f"{SMOOTH} * {g}) / (coalesce(te_b0_t.n, 0) + {SMOOTH}) AS te_b0_full")
    if tag == "full":  # 실시간 예측용 조회표: te = (pos + SMOOTH·g) / (n + SMOOTH), cap = 차량ID별 최대 빈자리
        MODEL_DIR.mkdir(parents=True, exist_ok=True)
        for name in encodings:
            con.execute(f"COPY {name}_t TO '{(MODEL_DIR / f'{name}.parquet').as_posix()}' (FORMAT parquet)")
        con.execute(f"COPY cap TO '{(MODEL_DIR / 'cap.parquet').as_posix()}' (FORMAT parquet)")
        (MODEL_DIR / "encodings.json").write_text(json.dumps({"prior": g, "smooth": SMOOTH, "keys": encodings,
                                                              "candidate_te_b0": CANDIDATE}, ensure_ascii=False, indent=1), encoding="utf-8")
        build_eta(con)
    con.execute(f"""CREATE OR REPLACE TABLE feat AS
        SELECT b.*, cap.cap, {", ".join(sel)} FROM b LEFT JOIN cap USING (vehicle_key) {" ".join(joins)}""")
    n_train = con.execute(f"SELECT count(*) FROM feat WHERE fold >= 0 AND te_b0_full >= {CANDIDATE}").fetchall()[0][0]
    keep = int(10000 * min(1.0, SAMPLE_TRAIN / n_train))  # 만분율
    con.execute(f"""COPY (
        SELECT * EXCLUDE (te_b0_full), fold < 0 AS is_eval FROM feat
        WHERE te_b0_full >= {CANDIDATE} AND (fold < 0 OR hash(service_date, route_id, stop_id, start_min, vehicle_key) % 10000 < {keep})
    ) TO '{out.as_posix()}' (FORMAT parquet)""")
    print(tag, con.execute(f"SELECT is_eval, count(*), avg(y) FROM read_parquet('{out.as_posix()}') GROUP BY 1").fetchall())
    import checks
    checks.check_features(tag, compare.NUMS + ["seat_k3"])
    # 후보 밖 평가 행 수와 만석 수(기준선으로 채우는 부분)
    print("후보 밖 평가 행", con.execute(f"SELECT count(*), sum(y) FROM feat WHERE fold < 0 AND te_b0_full < {CANDIDATE}").fetchall())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    con = connect()
    if sys.argv[1] == "base":
        build_base(con)
        print(con.execute(f"SELECT count(*), min(service_date), max(service_date) FROM read_parquet('{BASE.as_posix()}')").fetchall())
    elif sys.argv[1] == "eta":  # ETA 조회표만 다시 만든다(window full 안에서도 만든다)
        build_eta(con)
        print(con.execute(f"""SELECT route_id, count(*), sum(n), count(*) FILTER (WHERE n < 5)
                              FROM read_parquet('{(MODEL_DIR / 'eta.parquet').as_posix()}') GROUP BY 1 ORDER BY 1""").fetchall())
    else:
        build_window(con, sys.argv[2])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("features"):
        main()
