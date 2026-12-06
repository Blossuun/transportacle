"""경기 좌석버스 운행기록표와 잔여좌석 이력을 silver `stop_visit`으로 만든다 (docs/decisions/0005-data-model.md).

    python pipeline/curate.py stop_visit --month 202601
    python pipeline/curate.py stop_visit --all

- 운행기록표: 편별 정류장 도착·출발 측정 시각(정차 정류장만, CP949, 편이 열로 펼쳐진 형식)
- 잔여좌석 이력: 정류장을 지날 때의 차량 ID와 탄 뒤 빈자리(UTF-8, '|' 구분)
- 정류장 순서는 잔여좌석 이력의 (정류장, 순번) 쌍에 운행기록표 순서를 앞에서부터 맞춰 `staOrder`로 바꾼다.
- 차량번호와 운행사원ID는 읽지 않는다.
"""
import argparse
import csv
import io
import shutil
import sys
import time
import zipfile
from collections import defaultdict
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "gg_seat_history"
OPERATION_ZIP = SOURCE / "operation_2026.zip"
SEAT_ZIP = SOURCE / "routes_2026.zip"
SILVER = ROOT / "data" / "lake" / "silver" / "stop_visit"
WORK = ROOT / "data" / "lake" / "work"
KST = timezone(timedelta(hours=9))
MATCH_BEFORE_S, MATCH_AFTER_S = 120, 300

OPERATION_SCHEMA = pa.schema([
    ("service_date", pa.date32()), ("route_id", pa.int64()), ("trip_col", pa.int32()), ("run_no", pa.int32()),
    ("stop_index", pa.int32()), ("stop_id", pa.int64()),
    ("arrival_time", pa.timestamp("us", tz="UTC")), ("departure_time", pa.timestamp("us", tz="UTC")),
])


def clock(service_day, text, previous):
    """'HH:MM:SS'를 UTC 시각으로. 24시 이상이거나 앞 시각보다 작아지면 다음 날로 본다."""
    text = text.strip()
    if len(text) != 8 or text[2] != ":":
        return None
    hour, minute, second = int(text[:2]), int(text[3:5]), int(text[6:])
    moment = datetime(service_day.year, service_day.month, service_day.day, tzinfo=KST) + timedelta(
        hours=hour, minutes=minute, seconds=second)
    if previous is not None and moment < previous - timedelta(hours=12):
        moment += timedelta(days=1)
    return moment.astimezone(UTC)


def parse_operation(raw, name):
    """운행기록표 한 파일을 (편, 정류장) 행으로 펼친다."""
    route_id = int(name.split("/")[-1].split("_")[0])
    rows = list(csv.reader(io.StringIO(raw.decode("cp949"))))
    service_day = datetime.strptime(rows[0][1].strip(), "%Y%m%d").date()
    trips = len(rows[0]) - 4
    runs = [int(x) if x.strip().isdigit() else None for x in rows[1][4:4 + trips]]
    visits = [dict() for _ in range(trips)]
    order, last, previous_kind = [], [None] * trips, None
    for row in rows[10:]:
        if len(row) < 5 or not row[1].strip().isdigit():
            continue
        stop_id, kind = int(row[1]), row[2].strip()
        # 정류장마다 '도착' 다음 '출발'이 오고, 첫 정류장은 '출발'만 있다. 같은 정류장을 두 번 지나도 행 순서로 구분된다.
        if kind == "도착" or previous_kind != "도착":
            order.append(stop_id)
        previous_kind = kind
        index = len(order) - 1
        field = "arrival_time" if kind == "도착" else "departure_time"
        for col in range(trips):
            moment = clock(service_day, row[4 + col], last[col]) if 4 + col < len(row) else None
            if moment is not None:
                visits[col].setdefault(index, {})[field] = moment
                last[col] = moment
    out = []
    for col in range(trips):
        for index, times in sorted(visits[col].items()):
            out.append({
                "service_date": service_day, "route_id": route_id, "trip_col": col, "run_no": runs[col],
                "stop_index": index, "stop_id": order[index],
                "arrival_time": times.get("arrival_time"), "departure_time": times.get("departure_time"),
            })
    return out


def operation_table(month):
    rows = []
    prefix = f"{month[4:]}/"
    with zipfile.ZipFile(OPERATION_ZIP) as z:
        names = [n for n in z.namelist() if n.startswith(prefix) and n.endswith(".csv") and f"_{month}" in n]
        for name in names:
            rows += parse_operation(z.read(name), name)
    return pa.Table.from_pylist(rows, schema=OPERATION_SCHEMA), len(names)


def extract_seat(month, folder):
    """잔여좌석 이력의 해당 월 CSV를 작업 폴더에 푼다(DuckDB가 압축 안 CSV를 바로 읽지 못함)."""
    target = folder / f"seat_{month}.csv"
    if not target.exists():
        with zipfile.ZipFile(SEAT_ZIP) as z, z.open(f"{month}.csv") as src, open(target, "wb") as dst:
            shutil.copyfileobj(src, dst, 16 * 1024 * 1024)
    return target


SQL = f"""
WITH seat AS (
    SELECT strptime("운행일", '%Y%m%d')::DATE AS service_date,
           "노선ID"::BIGINT AS route_id, "정류소ID"::BIGINT AS stop_id, "정류소순번"::INTEGER AS stop_sequence,
           "차량ID"::BIGINT AS vehicle_key, "잔여 좌석 수"::INTEGER AS remain_seat,
           (strptime("운행일", '%Y%m%d') + to_seconds(
               substr("카드태그시간",1,2)::INTEGER*3600 + substr("카드태그시간",3,2)::INTEGER*60
               + substr("카드태그시간",5,2)::INTEGER) - INTERVAL 9 HOUR)::TIMESTAMPTZ AS tag_time
    FROM read_csv(?, delim='|', header=true, all_varchar=true)
),
-- 1차: 정류장·시각만으로 가장 가까운 기록을 찾아 편의 차량을 다수결로 정한다.
matched AS (
    SELECT o.service_date, o.route_id, o.trip_col, o.stop_index, s.vehicle_key, s.remain_seat, s.stop_sequence,
           row_number() OVER (PARTITION BY o.service_date, o.route_id, o.trip_col, o.stop_index
                              ORDER BY abs(epoch(s.tag_time) - epoch(coalesce(o.departure_time, o.arrival_time)))) AS rk
    FROM op o JOIN seat s
      ON s.service_date = o.service_date AND s.route_id = o.route_id AND s.stop_id = o.stop_id
     AND s.tag_time BETWEEN coalesce(o.arrival_time, o.departure_time) - INTERVAL {MATCH_BEFORE_S} SECOND
                        AND coalesce(o.departure_time, o.arrival_time) + INTERVAL {MATCH_AFTER_S} SECOND
),
best AS (SELECT * FROM matched WHERE rk = 1),
trip_vehicle AS (
    SELECT service_date, route_id, trip_col, mode(vehicle_key) AS vehicle_key
    FROM best GROUP BY ALL
),
-- 2차: 같은 노선 버스가 잇따라 오면 다른 차량 기록이 붙을 수 있어, 편의 차량 기록만 다시 연결한다.
same_vehicle AS (
    SELECT o.service_date, o.route_id, o.trip_col, o.stop_index, s.remain_seat,
           row_number() OVER (PARTITION BY o.service_date, o.route_id, o.trip_col, o.stop_index
                              ORDER BY abs(epoch(s.tag_time) - epoch(coalesce(o.departure_time, o.arrival_time)))) AS rk
    FROM op o
    JOIN trip_vehicle tv USING (service_date, route_id, trip_col)
    JOIN seat s
      ON s.service_date = o.service_date AND s.route_id = o.route_id AND s.stop_id = o.stop_id
     AND s.vehicle_key = tv.vehicle_key
     AND s.tag_time BETWEEN coalesce(o.arrival_time, o.departure_time) - INTERVAL {MATCH_BEFORE_S} SECOND
                        AND coalesce(o.departure_time, o.arrival_time) + INTERVAL {MATCH_AFTER_S} SECOND
)
SELECT o.service_date, o.route_id, o.stop_id, o.stop_index, o.run_no, o.trip_col,
       tv.vehicle_key, sv.remain_seat AS remain_seat_after,
       o.arrival_time, o.departure_time
FROM op o
LEFT JOIN trip_vehicle tv USING (service_date, route_id, trip_col)
LEFT JOIN (SELECT * FROM same_vehicle WHERE rk = 1) sv USING (service_date, route_id, trip_col, stop_index)
"""


def assign_sequences(table, reference):
    """운행기록표 정류장 순서(stop_index)를 노선의 (정류장, 순번) 목록에 앞에서부터 맞춘다."""
    by_route = defaultdict(list)
    for route_id, stop_id, seq in reference:
        by_route[route_id].append((seq, stop_id))
    for pairs in by_route.values():
        pairs.sort()
    cache = {}
    result = []
    for route_id, service_date, trip_col, _stop_index, stop_id in table:
        key = (route_id, service_date, trip_col)
        state = cache.setdefault(key, {"pos": 0, "seq": {}})
        pairs = by_route.get(route_id, [])
        found = None
        for i in range(state["pos"], len(pairs)):
            if pairs[i][1] == stop_id:
                found, state["pos"] = pairs[i][0], i + 1
                break
        result.append(found)
    return result


# 품질 기준(12-06, 2026-01~10 전체 측정: 2.09억 행 중 (편, 정류장 순서) 중복 453,327건 0.22%, 도착>출발 4건, 음수 빈자리·키 결측 0).
# 중복은 같은 차량·회차 번호 편이 겹치는 기존 문제(모델은 attach_leads에서 빈 값 처리)라 상한만 둔다.
QUALITY_LIMITS = {"dup_share": 0.005, "arrival_after_departure_share": 0.0001, "negative_seat": 0,
                  "null_key": 0, "null_time": 0}


def quality(con, relation):
    """stop_visit 품질 검사. 기준을 넘으면 위반 항목을 담아 ValueError."""
    r = con.execute(f"""SELECT count(*),
        (count(*) - count(DISTINCT (trip_key, stop_index))) / count(*),
        avg((arrival_time > departure_time)::INT), sum((remain_seat_after < 0)::INT),
        sum((trip_key IS NULL OR stop_id IS NULL OR service_date IS NULL)::INT),
        sum((arrival_time IS NULL AND departure_time IS NULL)::INT) FROM {relation}""").fetchall()[0]
    found = dict(zip(["rows", *QUALITY_LIMITS], r, strict=False))
    bad = {k: v for k, v in found.items() if k in QUALITY_LIMITS and (v or 0) > QUALITY_LIMITS[k]}
    if bad:
        raise ValueError(f"품질 기준 위반 {bad} (기준 {QUALITY_LIMITS})")
    return found


def build_month(month, keep_work=False):
    started = time.monotonic()
    WORK.mkdir(parents=True, exist_ok=True)
    op, files = operation_table(month)
    seat_csv = extract_seat(month, WORK)
    con = duckdb.connect()
    # 세션 시간대가 PC 설정(Asia/Seoul)이면 시간대 없는 값을 다시 KST로 해석해 9시간이 두 번 빠진다.
    con.execute("SET TimeZone = 'UTC'")
    con.register("op", op)
    joined = con.execute(SQL, [str(seat_csv)]).to_arrow_table()
    reference = con.execute("""
        SELECT DISTINCT "노선ID"::BIGINT, "정류소ID"::BIGINT, "정류소순번"::INTEGER
        FROM read_csv(?, delim='|', header=true, all_varchar=true)
        WHERE "노선ID" IS NOT NULL AND "정류소ID" IS NOT NULL AND "정류소순번" IS NOT NULL""",
        [str(seat_csv)]).fetchall()
    ordered = joined.sort_by([("route_id", "ascending"), ("service_date", "ascending"),
                              ("trip_col", "ascending"), ("stop_index", "ascending")])
    keys = zip(*(ordered.column(c).to_pylist() for c in ("route_id", "service_date", "trip_col", "stop_index", "stop_id")), strict=False)
    sequences = assign_sequences(keys, reference)
    con.register("v", ordered.append_column("stop_sequence", pa.array(sequences, pa.int32())))
    final = con.execute("""
        SELECT service_date, route_id,
               route_id || ':' || strftime(service_date, '%Y%m%d') || ':'
                 || coalesce(vehicle_key::VARCHAR, 'col' || trip_col) || ':' || coalesce(run_no, trip_col + 1) AS trip_key,
               vehicle_key, run_no, stop_sequence, stop_index, stop_id,
               arrival_time, departure_time, remain_seat_after,
               'measured' AS time_quality, 'gg_operation_2026' AS source
        FROM v ORDER BY route_id, service_date, trip_key, stop_index
    """).to_arrow_table()
    print(month, "품질", quality(con, "final"), flush=True)  # 위반이면 파일을 쓰기 전에 멈춘다
    out = SILVER / f"service_month={month}"
    out.mkdir(parents=True, exist_ok=True)
    pq.write_table(final, out / "data.parquet", compression="zstd")
    stats = con.execute("""
        SELECT count(*), count(DISTINCT trip_key), avg((vehicle_key IS NOT NULL)::INT),
               avg((stop_sequence IS NOT NULL)::INT), avg((remain_seat_after IS NOT NULL)::INT),
               count(DISTINCT route_id)
        FROM final""").fetchall()[0]
    if not keep_work:
        seat_csv.unlink()
    size = (out / "data.parquet").stat().st_size
    print(f"{month}: 파일 {files}, 행 {stats[0]:,}, 편 {stats[1]:,}, 노선 {stats[5]}, "
          f"차량 연결 {stats[2]:.1%}, 순번 대응 {stats[3]:.1%}, 빈자리 {stats[4]:.1%}, "
          f"{size / 1e6:.0f}MB, {time.monotonic() - started:.0f}초", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("stop_visit")
    p.add_argument("--month")
    p.add_argument("--all", action="store_true")
    p.add_argument("--keep-work", action="store_true")
    sub.add_parser("check", help="저장된 silver stop_visit 전체 품질 검사")
    args = parser.parse_args()
    if args.command == "check":
        con = duckdb.connect()
        print(quality(con, f"read_parquet('{(SILVER / '*/*.parquet').as_posix()}')"))
        return
    months = [f"2026{m:02d}" for m in range(1, 11)] if args.all else [args.month]
    for month in months:
        build_month(month, args.keep_work)


if __name__ == "__main__":
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("curate"):
        main()
