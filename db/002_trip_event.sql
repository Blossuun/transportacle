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

-- 수집 공백 표시 (pipeline/trip_logic.mark_collector_gaps와 같은 규칙). 분석은 collector_gap = false인 사라짐만 쓴다.
CREATE OR REPLACE VIEW trip_event_checked AS
WITH polls AS (
    SELECT requested_at AS a, lead(requested_at) OVER (ORDER BY requested_at) AS b
    FROM raw_response WHERE api = 'location'
), gaps AS (
    SELECT a, coalesce(b, 'infinity'::timestamptz) AS b FROM polls
    WHERE b IS NULL OR b - a > interval '2 minutes'
)
SELECT e.*,
       CASE e.event_type
         WHEN 'lost' THEN EXISTS (SELECT 1 FROM gaps g WHERE g.a < e.event_time + interval '5 minutes' AND g.b > e.event_time)
         WHEN 'reappeared' THEN EXISTS (SELECT 1 FROM gaps g WHERE g.a < e.event_time
                                        AND g.b > e.event_time - make_interval(secs => e.gap_seconds))
       END AS collector_gap
FROM trip_event e;
