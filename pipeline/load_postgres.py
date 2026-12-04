"""Kafka의 원본 응답을 읽어 PostgreSQL에 적재한다. 같은 메시지를 다시 읽어도 결과가 같다."""
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
from collect import get_logger, result_code, run_logged  # noqa: E402

ROUTE_ID = 216000107
TRIP_TOPIC = "bus.trip.events"
TOPICS = ["bus.raw.location", "bus.raw.arrival", TRIP_TOPIC]
TRIP_COLUMNS = ("station_id", "remain_seat", "estimated", "partial")
BATCH = 100


def as_list(value):
    if not value:
        return []
    return value if isinstance(value, list) else [value]


def number(value):
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse(record):
    """원본 레코드 하나를 테이블별 행으로 나눈다. 데이터베이스 없이 시험할 수 있게 분리했다."""
    try:
        body = json.loads(record["body"]) if record.get("body") else None
    except ValueError:
        body = None
    raw = {
        "api": record["api"],
        "requested_at": record["requested_at"],
        "received_at": record.get("received_at"),
        "tag": record.get("tag"),
        "status": record.get("status"),
        "error": record.get("error"),
        "result_code": result_code(record),
        "body": json.dumps(body, ensure_ascii=False) if body is not None else None,
        "body_text": None if body is not None else record.get("body"),
    }
    response = (body or {}).get("response") or {}
    query_time = (response.get("msgHeader") or {}).get("queryTime")
    message = response.get("msgBody") or {}
    locations, arrivals = [], []
    if record["api"] == "location":
        for bus in as_list(message.get("busLocationList")):
            if number(bus.get("routeId")) != ROUTE_ID or number(bus.get("vehId")) is None:
                continue
            locations.append({
                "requested_at": record["requested_at"], "query_time": query_time,
                "route_id": ROUTE_ID, "veh_id": number(bus.get("vehId")),
                "station_id": number(bus.get("stationId")), "station_seq": number(bus.get("stationSeq")),
                "state_cd": number(bus.get("stateCd")), "remain_seat": number(bus.get("remainSeatCnt")),
                "crowded": number(bus.get("crowded")),
            })
    elif record["api"] == "arrival":
        for bus in as_list(message.get("busArrivalList")):
            if number(bus.get("routeId")) != ROUTE_ID:
                continue
            row = {
                "requested_at": record["requested_at"], "query_time": query_time,
                "station_id": number(bus.get("stationId")), "route_id": ROUTE_ID,
                "sta_order": number(bus.get("staOrder")), "flag": bus.get("flag"),
            }
            for i in ("1", "2"):
                row[f"veh_id{i}"] = number(bus.get(f"vehId{i}"))
                row[f"predict_time_sec{i}"] = number(bus.get(f"predictTimeSec{i}"))
                row[f"location_no{i}"] = number(bus.get(f"locationNo{i}"))
                row[f"remain_seat{i}"] = number(bus.get(f"remainSeatCnt{i}"))
            arrivals.append(row)
    return raw, locations, arrivals


def parse_trip_event(event):
    """Flink 이벤트 하나를 trip_event 행으로 바꾼다."""
    known = {"event_id", "event_type", "veh_id", "event_ms", "trip_no", "station_seq", "gap_ms", *TRIP_COLUMNS}
    gap = event.get("gap_ms")
    return {
        "event_id": event["event_id"],
        "event_type": event["event_type"],
        "veh_id": int(event["veh_id"]),
        "event_time": datetime.fromtimestamp(event["event_ms"] / 1000, timezone.utc).isoformat(),
        "trip_no": event.get("trip_no"),
        "station_seq": event.get("station_seq"),
        **{c: event.get(c) for c in TRIP_COLUMNS},
        "gap_seconds": None if gap is None else gap // 1000,
        "detail": json.dumps({k: v for k, v in event.items() if k not in known}, ensure_ascii=False),
    }


def upsert(cursor, table, rows, keys):
    if not rows:
        return
    columns = list(rows[0])
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in columns if c not in keys)
    cursor.executemany(
        f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({', '.join('%(' + c + ')s' for c in columns)}) "
        f"ON CONFLICT ({', '.join(keys)}) DO UPDATE SET {updates}",
        rows,
    )


def store(connection, records, trip_events=()):
    raws, locations, arrivals = [], [], []
    for record in records:
        raw, location, arrival = parse(record)
        raws.append(raw)
        locations += location
        arrivals += arrival
    trips = [parse_trip_event(e) for e in trip_events]
    with connection.cursor() as cursor:
        upsert(cursor, "raw_response", raws, ["api", "requested_at"])
        upsert(cursor, "bus_location", locations, ["requested_at", "veh_id"])
        upsert(cursor, "bus_arrival", arrivals, ["requested_at", "station_id", "route_id"])
        upsert(cursor, "trip_event", trips, ["event_id"])
    connection.commit()
    return len(raws), len(locations), len(arrivals), len(trips)


def main():
    import psycopg
    from confluent_kafka import Consumer

    log = get_logger("load_postgres")
    consumer = Consumer({
        "bootstrap.servers": os.environ["KAFKA_BOOTSTRAP"],
        "group.id": "postgres-loader",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
        # bus.trip.events는 Flink가 처음 쓸 때 생기므로 새 토픽을 빨리 알아채도록 짧게 둔다.
        "topic.metadata.refresh.interval.ms": 30000,
    })
    consumer.subscribe(TOPICS)
    log.info("started", extra={"data": {"topics": TOPICS}})
    with psycopg.connect(os.environ["POSTGRES_DSN"]) as connection:
        while True:
            messages = consumer.consume(BATCH, timeout=5)
            records, trip_events = [], []
            for message in messages:
                if message.error():
                    log.warning("kafka_message_error", extra={"data": {"error": str(message.error())}})
                    continue
                target = trip_events if message.topic() == TRIP_TOPIC else records
                target.append(json.loads(message.value()))
            if not records and not trip_events:
                continue
            counts = store(connection, records, trip_events)
            consumer.commit(asynchronous=False)
            log.info("loaded", extra={"data": dict(zip(("raw", "location", "arrival", "trip"), counts))})


if __name__ == "__main__":
    run_logged(get_logger("load_postgres"), main)
