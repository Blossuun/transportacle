-- 원본 응답: 해석이 틀려도 다시 계산할 수 있게 그대로 둔다.
CREATE TABLE raw_response (
    api           text        NOT NULL,
    requested_at  timestamptz NOT NULL,
    received_at   timestamptz,
    tag           text,
    status        integer,
    error         text,
    result_code   integer,
    body          jsonb,
    body_text     text,
    loaded_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (api, requested_at)
);

-- 위치 API: 요청 시각마다 3103번 차량별 위치와 빈자리.
CREATE TABLE bus_location (
    requested_at  timestamptz NOT NULL,
    query_time    timestamp,
    route_id      bigint      NOT NULL,
    veh_id        bigint      NOT NULL,
    station_id    bigint,
    station_seq   integer,
    state_cd      integer,
    remain_seat   integer,
    crowded       integer,
    PRIMARY KEY (requested_at, veh_id)
);

-- 도착 API: 요청 시각마다 정류장의 3103번 도착 예측.
CREATE TABLE bus_arrival (
    requested_at       timestamptz NOT NULL,
    query_time         timestamp,
    station_id         bigint      NOT NULL,
    route_id           bigint      NOT NULL,
    sta_order          integer,
    flag               text,
    veh_id1            bigint,
    predict_time_sec1  integer,
    location_no1       integer,
    remain_seat1       integer,
    veh_id2            bigint,
    predict_time_sec2  integer,
    location_no2       integer,
    remain_seat2       integer,
    PRIMARY KEY (requested_at, station_id, route_id)
);

CREATE INDEX bus_location_veh_time ON bus_location (veh_id, requested_at);
