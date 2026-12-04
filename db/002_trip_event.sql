-- Flink가 만든 차량별 이벤트 (flink/jobs/trip_events.py → bus.trip.events → 적재기)
CREATE TABLE IF NOT EXISTS trip_event (
    event_id     text        PRIMARY KEY,
    event_type   text        NOT NULL,
    veh_id       bigint      NOT NULL,
    event_time   timestamptz NOT NULL,
    trip_no      integer,
    station_seq  integer,
    station_id   bigint,
    remain_seat  integer,
    estimated    boolean,
    partial      boolean,
    gap_seconds  integer,
    detail       jsonb,
    loaded_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS trip_event_seq_time ON trip_event (station_seq, event_time);
