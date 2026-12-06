# 0005. 데이터 구조: 과거 자료와 실시간을 같은 표준 구조로

- **상태**: 채택 (2026-12-04)
- **결정자**: 사용자

## 배경

과거 자료(경기 좌석버스 잔여좌석·운행기록 406개 노선, 서울 승하차, 날씨, 공휴일)를 ML용으로 쌓는다. 지금 실시간 파이프라인은 원본(`raw_response`, `bus_location`)과 Flink 이벤트(`trip_event`)를 각자의 모양으로 저장한다. 과거와 실시간의 모양이 다르면 학습과 서비스의 특징 계산이 갈라진다.

## 근거

| 근거 | 내용 | 출처 (2026-12-04 조회) |
|---|---|---|
| GTFS Schedule `stop_times` | 편(`trip_id`)과 정류장 순서(`stop_sequence`)가 기본키. 순서는 증가만 하면 되고 연속일 필요 없음. 자정 넘은 시각은 서비스일 기준 24시 초과(`25:35:00`)로 표기 | gtfs.org/documentation/schedule/reference (2026-11-26 개정) |
| GTFS-Realtime | `VehiclePosition`은 측정 시각의 차량 위치·상태·혼잡(`occupancy_percentage`), `StopTimeEvent`는 과거 사건이면 측정값(불확실성 0), 미래면 예측값 | gtfs.org/documentation/realtime/reference |
| Medallion | bronze는 원본을 그대로 보존해 재처리 가능하게, silver는 정제·중복 제거·정규화, gold는 용도별 집계 | docs.databricks.com/aws/en/lakehouse/medallion (2026-11-19 갱신) |
| 학습·서빙 차이 방지 | 학습과 서빙이 같은 특징 원천을 쓰게 해 training-serving skew를 피함. 개발과 운영의 파이프라인 구현을 같게 | Google Cloud MLOps 아키텍처 문서 |
| 분할 크기 | 작은 분할이 많으면 비쌈. 분할당 최소 100MB 권장 | DuckDB 2.0 partitioned writes 문서 |
| 실제 데이터 | 좌석 이력의 노선·정류소·차량 ID가 실시간 API와 같은 값이라고 데이터셋 설명에 명시. 카드태그 시각은 24시 초과로 표기 | 경기데이터드림 데이터셋 설명 |

## 결정

### 1. 계층 (Medallion)

| 계층 | 위치 | 내용 |
|---|---|---|
| bronze | `data/lake/raw/`, `data/raw/`, Kafka `bus.raw.*`, `raw_response` | 받은 그대로. 해시와 출처를 `data/lake/manifest.jsonl`에 기록 |
| silver | `data/lake/silver/<표>/` (Parquet), 실시간은 PostgreSQL 같은 이름의 표 | 아래 표준 표. **과거와 실시간이 같은 열** |
| gold | `data/lake/gold/` | 모델링 때 정한다. 특징 계산 코드는 학습과 서빙이 함께 쓴다 |

### 2. silver 표준 표

**`stop_visit`** (GTFS `stop_times` + GTFS-RT 과거 `StopTimeEvent`의 의미): 편이 정류장을 지난 기록

| 열 | 뜻 |
|---|---|
| `service_date` | 운행일(서비스일, 한국 날짜) |
| `route_id`, `stop_id` | 경기도 API ID |
| `trip_key` | `route_id:service_date:vehicle_key:편번호` |
| `vehicle_key` | 경기도 `vehId` (차량번호는 쓰지 않음) |
| `stop_sequence` | 경기도 `staOrder` (증가 순서) |
| `arrival_time`, `departure_time` | UTC 시각 |
| `remain_seat_after` | 정류장에서 탄 뒤 빈자리 |
| `time_quality` | `measured`(운행기록·카드태그) 또는 `estimated`(실시간 1분 간격 보간) |
| `source` | `gg_operation_2026`, `gg_seat_history_2026`, `live_poll` |

- 과거: 운행기록표(도착·출발 측정)와 잔여좌석 이력(탄 뒤 빈자리)을 편·정류장으로 합친다.
- 실시간: Flink의 `stop_passed` 이벤트를 같은 열로 바꿔 쓴다. 지금의 `trip_event`는 이벤트 원장으로 두고, `stop_visit`을 함께 만든다.

**`vehicle_position`** (GTFS-RT `VehiclePosition`의 의미): 실시간 관측 원장. `observed_at`, `route_id`, `vehicle_key`, `stop_sequence`, `stop_id`, `current_status`, `remain_seat`, `crowded`. 과거 자료에는 없다.

**참조 표**: `calendar_day`(공휴일), `weather_hourly`(관측소·시각), `demand_*`(승하차 집계). 시각은 UTC로 저장하고 한국 날짜 열을 함께 둔다.

### 3. 저장 규칙

- 시각은 UTC `timestamptz`, 날짜 경계는 `service_date`로 판단한다(GTFS의 서비스일 규칙).
- 분할은 `service_month=YYYYMM` 하나만 쓰고, 파일 안은 `route_id, service_date` 순으로 정렬한다. 노선별로 나누면 406×10개의 작은 파일이 생겨 권장 크기(분할당 100MB 이상)를 크게 밑돈다. 월 분할이 100MB에 못 미치면 연 분할로 바꾼다. **첫 달을 변환해 실제 크기로 정한다.**
- 개인정보(운행사원ID, 차량번호)는 silver부터 넣지 않는다.

## 적용 결과 (2026-12-04)

- 2026-01: 운행기록 11,155개 파일 → `stop_visit` 21,404,138행, 편 448,075개, 382개 노선. 차량 연결 99.2%, 순번 대응 99.6%, 좌석 이력 원본의 98.5%가 겹치지 않고 연결.
- 월 분할 파일이 265MB로 권장 하한(100MB)을 넘어 **월 분할로 확정**했다.
- 3103번 18:10편 1월 평일 21편, 탈 수 있었던 비율 67%, 화랑공원남편 도착 중앙 18:26으로 기존 안내표(`analysis/bus_guide.py`)와 같다.
- 2026-01~10 전체: 10개 파티션, 209,249,921행, 2.4GB. 달마다 차량 연결 99.1~99.2%, 순번 대응 99.6~99.7%. 3103번 18:10편(평일 201편) 탈 수 있었던 비율 78.6%로 검증된 안내표(202일 78.7%)와 같다.
- 빈자리가 있는 행은 42.9%. 카드 태그가 없던 정류장은 원본에 기록이 없다.

## 버린 대안

| 대안 | 이유 |
|---|---|
| 출처별 모양 그대로 Parquet로만 변환 | 과거와 실시간의 특징 계산이 갈라진다 |
| 노선별 분할 | 작은 파일이 지나치게 많아진다 |
| GTFS 파일 형식 그대로 생성 | 정적 시각표가 아니라 관측 기록이라 의미만 따르고 열 이름은 이 프로젝트에 맞춘다 |

## 남은 위험

- 운행기록표에는 `vehId`가 없고 차량번호만 있다. 잔여좌석 이력과 시각으로 맞춰 `vehId`를 붙이며, 맞추지 못한 편은 `vehicle_key`를 비운다.
- 실시간 `stop_visit`은 1분 간격 보간이라 과거의 측정값보다 부정확하다. `time_quality`로 구분하고 모델에서 따로 평가한다.
- GTFS 필드 정의 일부(`timepoint` 기본값, `OccupancyStatus` 목록)는 요약본으로만 확인했다.
