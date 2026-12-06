"""처음 정의한 두 문제(차량이 사라짐, 태우지 않고 지나감)를 데이터로 보여주는 자료를 만든다.

    uv run analysis/problem_evidence.py

입력: data/raw/2026-12-04.jsonl(실시간 수집), data/lake/silver/stop_visit(2026-01~10 운행·좌석 이력),
      data/calendar/holidays.json, data/lake/silver/route_map.json, 2025 경기 광역버스 승하차(정류장 이름)
출력: data/lake/gold/evidence/*.json ({rows, meta}). meta에 이 파일의 코드가 들어간다.

"통과"의 정의: 직전 정류장을 지난 뒤 빈자리가 1석 이하이고, 이 정류장에서 카드 태그(탄 기록)가 없는 도착.
카드 태그 기록이라 버스가 실제로 섰는지는 알 수 없다(docs/findings.md).
"""
import json
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "lake" / "gold" / "evidence"
CODE = Path(__file__).read_text(encoding="utf-8")
VISITS = (ROOT / "data/lake/silver/stop_visit/*/*.parquet").as_posix()
BOARDING = (ROOT / "data/lake/raw/gg/broad_bus_boarding_2025/*_2512.csv").as_posix()
CASE_ROUTE, CASE_STOP, CASE_DAY = 200000115, 203000123, "2026-07-14"  # 5100번 영통역


def save(name, rows, inputs):
    OUT.mkdir(parents=True, exist_ok=True)
    meta = [{"label": "problem_evidence.py", "value": CODE, "type": "code", "lang": "python"},
            {"label": "Input", "value": inputs}]
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, default=str),
                                      encoding="utf-8")
    print(name, len(rows))


def vanish():
    """2026-12-04 20:38~20:56, 3103번 제2테크노밸리 도착 예측과 그 버스의 위치."""
    rows, positions = {}, {}
    for line in (ROOT / "data/raw/2026-12-04.jsonl").open(encoding="utf-8"):
        record = json.loads(line)
        minute = record["requested_at"][11:16]
        if not ("20:38" <= minute <= "20:56"):
            continue
        body = (json.loads(record["body"])["response"].get("msgBody") or {})
        if record["api"] == "location":
            buses = body.get("busLocationList") or []
            for bus in buses if isinstance(buses, list) else [buses]:
                if bus["vehId"] == 216001125:
                    positions[minute] = bus["stationSeq"]
        else:
            buses = body.get("busArrivalList") or []
            bus = next(b for b in (buses if isinstance(buses, list) else [buses]) if b["routeId"] == 216000107)
            rows[minute] = {"time": minute, "shown_wait_min": round(bus["predictTimeSec1"] / 60, 1),
                            "shown_bus_is_nearest": bus["vehId1"] == 216001125}
    for minute, row in rows.items():
        seq = positions.get(minute)
        row["nearest_bus_stops_away"] = None if seq is None else 31 - seq
    save("vanish", [rows[k] for k in sorted(rows)], "data/raw/2026-12-04.jsonl (경기도 버스위치·도착 API)")


def passby(con):
    holidays = [str(x["locdate"]) for x in json.loads((ROOT / "data/calendar/holidays.json").read_text(encoding="utf-8"))
                if x["isHoliday"] == "Y"]
    con.execute("SET TimeZone='UTC'")
    con.execute(f"""
        CREATE TABLE v AS
        SELECT route_id, stop_id, service_date, arrival_time + INTERVAL 9 HOUR AS kst, remain_seat_after,
               last_value(remain_seat_after IGNORE NULLS) OVER (
                   PARTITION BY trip_key ORDER BY stop_index ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prev_seat
        FROM read_parquet('{VISITS}')
        WHERE dayofweek(service_date) BETWEEN 1 AND 5
          AND strftime(service_date, '%Y%m%d') NOT IN ({",".join(repr(h) for h in holidays)})""")
    con.execute(f"""CREATE TABLE names AS SELECT "정류소아이디"::BIGINT stop_id, any_value("정류소명") stop_name
                    FROM read_csv('{BOARDING}', delim='|', header=true, all_varchar=true) GROUP BY 1""")
    route_no = json.loads((ROOT / "data/lake/silver/route_map.json").read_text(encoding="utf-8"))
    con.execute("CREATE TABLE routes(route_id BIGINT, route_no VARCHAR)")
    con.executemany("INSERT INTO routes VALUES (?, ?)", [(int(k), v["route_no"]) for k, v in route_no.items()])

    hourly = con.execute(f"""
        SELECT strftime(kst, '%H:') || lpad(((minute(kst) // 10) * 10)::VARCHAR, 2, '0') AS slot,
               count(*) AS buses, count(*) FILTER (WHERE prev_seat <= 1 AND remain_seat_after IS NULL) AS passed
        FROM v WHERE route_id = {CASE_ROUTE} AND stop_id = {CASE_STOP} AND prev_seat IS NOT NULL
          AND hour(kst) BETWEEN 6 AND 9
        GROUP BY 1 HAVING count(*) >= 20 ORDER BY 1""").fetchall()
    save("yeongtong_by_slot", [{"slot": s, "buses": n, "passed": p, "passed_share": round(p / n, 3)} for s, n, p in hourly],
         "stop_visit (5100번, 영통역, 2026-01~10 평일)")

    day = con.execute(f"""
        SELECT strftime(kst, '%H:%M') AS time, prev_seat, remain_seat_after,
               prev_seat <= 1 AND remain_seat_after IS NULL AS passed
        FROM v WHERE route_id = {CASE_ROUTE} AND stop_id = {CASE_STOP} AND service_date = '{CASE_DAY}'
          AND prev_seat IS NOT NULL AND hour(kst) BETWEEN 6 AND 9 ORDER BY kst""").fetchall()
    save("yeongtong_day", [{"time": t, "seats_before": p, "seats_after": a, "passed": bool(x)} for t, p, a, x in day],
         f"stop_visit (5100번, 영통역, {CASE_DAY})")

    summary = con.execute(f"""
        SELECT count(DISTINCT service_date), count(DISTINCT service_date) FILTER (WHERE prev_seat <= 1 AND remain_seat_after IS NULL),
               count(*) FILTER (WHERE prev_seat <= 1 AND remain_seat_after IS NULL)
        FROM v WHERE route_id = {CASE_ROUTE} AND stop_id = {CASE_STOP}""").fetchall()[0]
    save("yeongtong_summary", [{"weekdays": summary[0], "days_with_pass": summary[1], "passes": summary[2]}],
         "stop_visit (5100번, 영통역, 2026-01~10 평일)")

    top = con.execute("""
        WITH s AS (
            SELECT route_id, stop_id,
                   count(*) FILTER (WHERE prev_seat <= 1) AS full_arrivals,
                   count(*) FILTER (WHERE prev_seat <= 1 AND remain_seat_after IS NULL) AS passed,
                   count(*) FILTER (WHERE prev_seat >= 5) AS free_arrivals,
                   count(*) FILTER (WHERE prev_seat >= 5 AND remain_seat_after IS NULL) AS free_no_board
            FROM v GROUP BY ALL)
        SELECT r.route_no, coalesce(n.stop_name, s.stop_id::VARCHAR) AS stop_name, full_arrivals, passed,
               round(passed / full_arrivals, 3) AS passed_share, round(free_no_board / free_arrivals, 3) AS usual_no_board
        FROM s JOIN routes r USING (route_id) LEFT JOIN names n USING (stop_id)
        WHERE free_arrivals >= 200 AND free_no_board / free_arrivals <= 0.10 AND full_arrivals >= 30
        ORDER BY passed DESC LIMIT 12""").fetchall()
    save("top_stops", [dict(zip(("route_no", "stop_name", "full_arrivals", "passed", "passed_share", "usual_no_board"), r, strict=False))
                       for r in top], "stop_visit (경기 좌석버스 전 노선, 2026-01~10 평일), 정류장 이름은 2025 광역버스 승하차")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    vanish()
    con = duckdb.connect()
    con.execute("SET memory_limit='8GB'")
    passby(con)


if __name__ == "__main__":
    main()
