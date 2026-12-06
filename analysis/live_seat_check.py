"""실시간 remainSeatCnt가 과거 카드 태그 빈자리와 같은 의미인지 확인 (TASKS 3-3).

    uv run analysis/live_seat_check.py

겹치는 날이 없으므로 같은 노선·정류장·시간대의 분포로 비교한다.
- 실시간: data/raw 버스위치 응답에서 차량별로 각 정류장 순번에 머문 동안의 마지막 빈자리 값
- 과거: 2026-10 평일 stop_visit의 정류장별 빈자리(카드 태그 값, 없으면 앞 정류장 값)
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw"
VISITS = (ROOT / "data/lake/silver/stop_visit/service_month=202610/*.parquet").as_posix()
ROUTE = 216000107
SEQS = range(28, 46)  # 회차 전후와 안산 방향 승차 구간


def live_rows():
    for f in sorted(RAW.glob("*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            if r["api"] != "location" or r["status"] != 200 or not r["body"]:
                continue
            body = json.loads(r["body"])["response"].get("msgBody") or {}
            buses = body.get("busLocationList") or []
            if isinstance(buses, dict):
                buses = [buses]
            ts = datetime.fromisoformat(r["requested_at"])
            for b in buses:
                yield (ts.isoformat(), f.stem, r.get("tag"), int(b["vehId"]), int(b["stationSeq"]), int(b["stationId"]),
                       None if b.get("remainSeatCnt") in ("", None) else int(b["remainSeatCnt"]),
                       int(b.get("stateCd", -9)), int(b.get("crowded", -9)), int(b.get("taglessCd", -9)))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    con = duckdb.connect()
    con.execute("SET TimeZone = 'Asia/Seoul'")
    con.execute("""CREATE TABLE live(ts TIMESTAMPTZ, d VARCHAR, tag VARCHAR, veh BIGINT, seq INT, stop BIGINT,
                   seat INT, state INT, crowded INT, tagless INT)""")
    con.executemany("INSERT INTO live VALUES (?,?,?,?,?,?,?,?,?,?)", list(live_rows()))
    q = lambda s: con.sql(s).fetchall()

    print("## 1. 값 범위")
    print("행, 차량, 빈값, 음수, 최소, 최대:", q("SELECT count(*), count(DISTINCT veh), count(*) FILTER (seat IS NULL), count(*) FILTER (seat < 0), min(seat), max(seat) FROM live"))
    print("차량별 최대 빈자리(과거 좌석 수 42/44/46/45와 비교):", q("SELECT veh, max(seat), count(*) FROM live GROUP BY 1 ORDER BY 1"))
    print("stateCd·crowded·taglessCd 분포:", q("SELECT state, crowded, tagless, count(*) FROM live GROUP BY ALL ORDER BY 4 DESC"))

    print("\n## 2. 바뀌는 모양")
    # 같은 차량이 같은 정류장 순번에 있는 동안 값이 바뀌는가, 정류장이 바뀔 때만 바뀌는가
    con.execute("""CREATE TABLE ch AS SELECT *, lag(seat) OVER w AS prev_seat, lag(seq) OVER w AS prev_seq,
                   date_diff('second', lag(ts) OVER w, ts) AS gap FROM live WINDOW w AS (PARTITION BY veh ORDER BY ts)""")
    print("값이 바뀐 관측: 정류장 같음 / 정류장 바뀜:",
          q("SELECT count(*) FILTER (seat <> prev_seat AND seq = prev_seq), count(*) FILTER (seat <> prev_seat AND seq <> prev_seq), count(*) FILTER (prev_seat IS NOT NULL) FROM ch WHERE gap <= 120"))
    print("승차 구간(31~34)에서 줄어든/늘어난 관측:",
          q("SELECT count(*) FILTER (seat < prev_seat), count(*) FILTER (seat > prev_seat) FROM ch WHERE gap <= 120 AND seq BETWEEN 31 AND 34"))
    print("하차 구간(41~)에서 줄어든/늘어난 관측:",
          q("SELECT count(*) FILTER (seat < prev_seat), count(*) FILTER (seat > prev_seat) FROM ch WHERE gap <= 120 AND seq >= 41"))

    print("\n## 3. 정류장 순번별 분포 비교 (17~21시 출발 쪽, 평일)")
    # 실시간: 차량이 그 순번에 있던 마지막 값. 편 구분은 같은 차량의 순번이 작아지면 새 편
    con.execute("""CREATE TABLE lv AS
        WITH t AS (SELECT *, sum(CASE WHEN seq < prev_seq THEN 1 ELSE 0 END) OVER (PARTITION BY veh ORDER BY ts) AS trip FROM ch)
        SELECT d, veh, trip, seq, arg_max(seat, ts) AS seat, min(ts) AS t0 FROM t GROUP BY ALL""")
    con.execute(f"""CREATE TABLE hv AS
        WITH v AS (SELECT service_date, trip_key, vehicle_key, stop_sequence AS seq, arrival_time,
                          last_value(remain_seat_after IGNORE NULLS) OVER (PARTITION BY trip_key ORDER BY stop_sequence) AS seat
                   FROM read_parquet('{VISITS}') WHERE route_id = {ROUTE})
        SELECT * FROM v WHERE isodow(service_date) <= 5""")
    hours = "hour(t0) BETWEEN 17 AND 21"
    print("순번 | 실시간 편수 중앙값 평균 ≤1석비율 | 과거10월 편수 중앙값 평균 ≤1석비율")
    for s in SEQS:
        a = q(f"SELECT count(*), median(seat), round(avg(seat),1), round(avg((seat<=1)::INT),3) FROM lv WHERE seq={s} AND {hours} AND d='2026-12-04'")[0]
        b = q(f"SELECT count(*), median(seat), round(avg(seat),1), round(avg((seat<=1)::INT),3) FROM hv WHERE seq={s} AND hour(arrival_time) BETWEEN 17 AND 21")[0]
        print(s, "|", *a, "|", *b)
    print("\n과거 차량별 최대 빈자리(10월):", q("SELECT vehicle_key, max(seat) FROM hv GROUP BY 1 ORDER BY 1"))


if __name__ == "__main__":
    main()
