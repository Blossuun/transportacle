# 데이터 카탈로그

`tools/build_catalog.py`가 `catalog/datasets.yaml`과 실제 파일로 만든다. 직접 고치지 않는다. 생성: 2026-12-19 17:33

계층은 `docs/decisions/0005-data-model.md`. bronze는 받은 그대로, silver는 과거·실시간 공통 표준 표다. 찾아본 출처 전체는 `docs/data-sources.md`, 받은 파일별 해시는 `data/lake/manifest.jsonl`.

| 계층 | ID | 데이터 | 기간 | 파일 | 크기 | 행 수 | 이용 조건 | 개인정보 |
|---|---|---|---|---|---|---|---|---|
| silver | `stop_visit` | 정류장 통과 기록 (과거 측정 + 실시간 공통) | 2026-01-01 ~ 2026-10-31 | 10 | 2.4GB | 209,249,921 | - | 없음 |
| bronze | `gg_operation_2026` | 경기도 좌석형 시내버스 운행기록표 (406개 노선) | 2026-01-01 ~ 2026-10-31 (1회성 개방) | 1 | 1.4GB | - | 상업적이용허용 및 콘텐츠변경허용 | 운행사원ID, 차량번호 포함. silver로 옮기지 않는다 |
| bronze | `gg_seat_history_2026` | 경기도 좌석형 시내버스 정류소별 잔여좌석 이력 (노선별 자료) | 2026-01-01 ~ 2026-10-31 (1회성 개방). API(TBGGBUSSEATHISTM)는 2026-12 초 제공 예정 | 1 | 730.4MB | - | 상업적이용허용 및 콘텐츠변경허용 | 없음(차량ID만) |
| bronze | `gg_broad_bus_boarding_2025` | 경기도 광역버스 노선·정류장·시간대·일자별 승하차 | 2025-01 ~ 2025-12, 단 2025-11 없음 | 12 | 4.7GB | - | 상업적이용허용 및 콘텐츠변경허용 | 없음 |
| bronze | `molit_congestion_3103` | 국토부 노선별 혼잡도 (3103번 판교 구간) | 2025-01-01 ~ 2026-11-06 (자료가 있는 날) | 677 | 11.9MB | - | 이용허락범위 제한 없음 | 없음 |
| bronze | `live_raw` | 경기도 버스위치·도착 API 실시간 원본 | 2026-12-03부터 매일 16~22시 | 2 | 15.1MB | - | 이용허락범위 제한 없음 | 없음 |
| bronze | `seoul_bus_stop_daily` | 서울 버스 노선별 정류장별 일별 승하차 | 2023-12 ~ 2026-10 (월 파일) | 35 | 4.7GB | - | 이용허락범위 제한 없음 | 없음 |
| bronze | `seoul_bus_stop_hourly` | 서울 버스 노선별 정류장별 시간대별 승하차 (월 합계) | 2023-12 ~ 2026-10 (월 파일) | 35 | 498.6MB | - | 이용허락범위 제한 없음 | 없음 |
| bronze | `seoul_subway_station_daily` | 서울 지하철 호선별 역별 일별 승하차 | 2023-12 ~ 2026-10 (월 파일) | 35 | 39.8MB | - | 미확인 | 없음 |
| bronze | `kma_asos_hourly` | 기상청 종관기상관측(ASOS) 시간자료, 7개 지점(서울·수원·인천·동두천·파주·양평·이천) | 2023-12-01 ~ 2026-12-10 | 28 | 102.8MB | - | 미확인 | 없음 |
| bronze | `kasi_holidays` | 한국천문연구원 특일 정보(공휴일) | 2023 ~ 2027 | 5 | 9.8KB | - | 미확인 | 없음 |
| bronze | `gbis_past_arrival_3103` | 경기버스정보 과거 도착기록 (3103번, 회차 전후 9개 정류장) | 2026-11-25 ~ 2026-11-30 | 6 | 214.5KB | - | 경기버스정보 이용약관상 상업적 이용·무단 배포 금지 | 없음 |
| bronze | `seoul_living_move_sample` | 수도권 생활이동 (출도착 행정동별 수단), 하루치 표본 | 2026-10-29 하루 | 1 | 87.3MB | - | 분석 결과물 이용 가능(출처 표시), 원본 재배포·유상 제공 금지 | 없음 |
| bronze | `web_incident_report` | 광역버스 이용 문제 경험담·현장 기사 요지 (웹 수집) | 2023-12 ~ 2026-12 작성분 | 1 | 5.7KB | - | 원문은 각 출처 저작권. 요지만 저장하고 원문은 저장하지 않음 | 없음(작성자 정보 저장 안 함) |
| bronze | `web_event_calendar` | 수도권 교통 사건 달력 (파업·준법투쟁·시위·폭설·수능·정책·고속도로 사고) | 2023-12-21 ~ 2026-12-10(예고) | 1 | 11.5KB | - | 사실 정보만 요약 | 없음 |
| bronze | `web_university_calendar` | 경기 남부 대학 학사일정 (개강·시험·종강·계절학기) | 2023-03 ~ 2027-01 | 1 | 18.9KB | - | 사실 정보 | 없음 |
| silver | `calendar_day` | 날짜 참조 표 (공휴일·징검다리·연휴 앞뒤·연말·대학 학기·교통 사건) | 2023-12-01 ~ 2027-12-31 | 1 | 16.0KB | 1,492 | - | 없음 |
| bronze | `live_raw_vm` | 버킷 원본 (VM 수집을 gcloud로 PC에 가져옴, 날짜별 jsonl) | 미확인(가져오기 뒤 채움) | 4 | 40.6MB | - | 이용허락범위 제한 없음 (live_raw와 같은 API) | 없음 |
| bronze | `live_raw_pubsub_objects` | 보관 구독 파일 그대로 (Pub/Sub bus-raw → Cloud Storage, UTC 날짜 폴더, 파일마다 메시지 여러 줄) | 2026-12-13 16:00 이후 | 3480 | 252.2MB | - | 이용허락범위 제한 없음 (live_raw와 같은 API; 기상청 API허브 관측자료는 공공누리 출처표시, 미확인) | 없음 |
| bronze | `live_raw_pubsub` | 보관 구독 파일을 requested_at(KST) 날짜별로 모은 원본 (재전달 같은 줄은 하나) | 2026-12-13 이후 | 3 | 251.8MB | - | 이용허락범위 제한 없음 (live_raw와 같은 API) | 없음 |
| gold | `prediction_m2` | 고정 M2 실시간 예측 기록 (노선 × 응답 × 닿은 편당 1행, 확률 또는 제외 사유) | 2026-12-10 ~ 2026-12-15 | 3 | 1.1MB | 105,762 | - | 없음(차량번호 없음, vehId만) |
| gold | `live_label` | 실시간 정답 (노선·편당 1행, 핵심 정류장 도착 전 마지막 관측 빈자리 ≤ 1, 결정 0017·0034) | 2026-12-10 ~ 2026-12-15 | 3 | 71.9KB | 906 | - | 없음(차량번호 없음, vehId만) |
| gold | `eta_obs` | 화면 도착 시각용 실측 소요 (편마다 핵심 정류장 앞 관측 한 행, 결정 0036) | - | 0 | 0B | - | - | 없음(차량번호 없음, vehId만) |
| gold | `quality` | 날짜·정류장별 모델 품질 지표(10분 전 예측 대 실시간 정답, F029·결정 0030) | 2026-12-10 ~ 2026-12-15 | 3 | 5.7KB | 16 | - | 없음 |
| gold | `public_summary` | 공개 페이지 요약(F039, 결정 0037). live.json 서빙 VM 2분마다, night.json 밤 정리 | - | 0 | 0B | - | - | 없음(허용 키만, 차량 ID·trip_key 없음). 누구나 읽기 |

## 상세

### `stop_visit`

- **위치**: `data/lake/silver/stop_visit/service_month=*/data.parquet`
- **형식**: parquet
- **단위**: 편 × 정류장 1행
- **키**: `trip_key`, `stop_index`
- **만드는 명령**: python pipeline/curate.py stop_visit --all
- **입력**: `gg_operation_2026`, `gg_seat_history_2026`
- **참고**: 실시간 행(live_poll)은 아직 넣지 않았다(TASKS 5-2).

| 열 | 뜻 |
|---|---|
| `service_date` | 운행일(한국 날짜, 자정 넘은 운행도 시작한 날) |
| `route_id` | 경기도 API routeId |
| `trip_key` | route_id:운행일:vehicle_key:운행회차 |
| `vehicle_key` | 경기도 API vehId (차량번호는 쓰지 않음) |
| `run_no` | 그 차량의 그날 운행회차 |
| `stop_sequence` | 경기도 API staOrder. 운행기록 정류장 순서를 좌석 이력의 (정류장, 순번)에 맞춘 값 |
| `stop_index` | 운행기록표 안의 정차 순서(0부터) |
| `stop_id` | 경기도 API stationId |
| `arrival_time` | 도착 시각(UTC) |
| `departure_time` | 출발 시각(UTC) |
| `remain_seat_after` | 이 정류장에서 탄 뒤 빈자리. 카드 태그가 없던 정류장은 비어 있음 |
| `time_quality` | measured(운행기록·카드태그) 또는 estimated(실시간 보간) |
| `source` | gg_operation_2026 또는 live_poll |

### `gg_operation_2026`

- **위치**: `data/gg_seat_history/operation_2026.zip`
- **형식**: zip(CSV, CP949, 편이 열로 펼쳐진 형식)
- **출처**: https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=95606815F8ACB218240439711375&infSeq=2
- **다시 받기**: 경기데이터드림에서 사용자가 직접 받음(자동 접속 차단)

### `gg_seat_history_2026`

- **위치**: `data/gg_seat_history/routes_2026.zip`
- **형식**: zip(월별 CSV, UTF-8, '|' 구분)
- **출처**: https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=95606815F8ACB218240439711375&infSeq=2
- **다시 받기**: 경기데이터드림에서 사용자가 직접 받음

### `gg_broad_bus_boarding_2025`

- **위치**: `data/lake/raw/gg/broad_bus_boarding_2025/*.csv`
- **형식**: CSV(UTF-8, '|' 구분)
- **출처**: https://data.gg.go.kr/portal/data/service/selectServicePage.do?infId=96F1E7F440966B9486CB39084852&infSeq=2
- **다시 받기**: 경기데이터드림에서 사용자가 직접 받음
- **참고**: `_2511` 파일은 `_2510`과 해시까지 같은 2025-10 자료(포털 오류)

### `molit_congestion_3103`

- **위치**: `data/congestion/41007164/*.json`
- **형식**: JSON(API 응답 rows)
- **출처**: https://www.data.go.kr/data/15142068/openapi.do
- **다시 받기**: python collector/backfill_congestion.py

### `live_raw`

- **위치**: `data/raw/*.jsonl`
- **형식**: JSONL(요청 1건 = 1줄)
- **출처**: https://www.data.go.kr/data/15080648/openapi.do, https://www.data.go.kr/data/15080346/openapi.do
- **다시 받기**: docker compose up -d (collector)

### `seoul_bus_stop_daily`

- **위치**: `data/lake/raw/seoul/OA-12912/*.csv`
- **형식**: CSV
- **출처**: https://data.seoul.go.kr/dataList/OA-12912/S/1/datasetView.do
- **다시 받기**: python collector/fetch_history.py seoul OA-12912

### `seoul_bus_stop_hourly`

- **위치**: `data/lake/raw/seoul/OA-12913/*.csv`
- **형식**: CSV
- **출처**: https://data.seoul.go.kr/dataList/OA-12913/S/1/datasetView.do
- **다시 받기**: python collector/fetch_history.py seoul OA-12913

### `seoul_subway_station_daily`

- **위치**: `data/lake/raw/seoul/OA-12914/*.csv`
- **형식**: CSV
- **출처**: https://data.seoul.go.kr/dataList/OA-12914/S/1/datasetView.do
- **다시 받기**: python collector/fetch_history.py seoul OA-12914

### `kma_asos_hourly`

- **위치**: `data/lake/raw/kma/asos_hourly/stn=*/*.json`
- **형식**: JSON(API 응답 rows)
- **출처**: https://www.data.go.kr/data/15057210/openapi.do
- **다시 받기**: python collector/fetch_history.py weather

### `kasi_holidays`

- **위치**: `data/lake/raw/kasi/holidays/*.json`
- **형식**: JSON
- **출처**: https://www.data.go.kr/data/15012690/openapi.do
- **다시 받기**: python collector/fetch_history.py holidays

### `gbis_past_arrival_3103`

- **위치**: `data/past_arrival/3103/*.jsonl`
- **형식**: JSONL
- **출처**: https://m.gbis.go.kr (화면 내부 주소, 공식 API 아님)
- **참고**: 추가 호출은 사용자 확인 후에만. 공개하지 않는다

### `seoul_living_move_sample`

- **위치**: `data/seoul_living_move/*.zip`
- **형식**: zip(CSV)
- **출처**: https://data.seoul.go.kr/dataList/OA-22657/F/1/datasetView.do
- **참고**: 성남이 구 단위라 쓸모 낮음. 더 받지 않는다

### `web_incident_report`

- **위치**: `data/lake/raw/web/incident_report.jsonl`
- **형식**: JSONL
- **출처**: 기사·커뮤니티·기관 자료(행마다 url). source-researcher와 브라우저로 수집
- **참고**: 증상 a 사라짐, b 만석 통과, b_seat 빈자리 있는데 통과, c 지연·몰림, d 결행·고장·파업, e 정체

### `web_event_calendar`

- **위치**: `data/lake/raw/web/event_calendar.jsonl`
- **형식**: JSONL
- **출처**: 기사·기관 보도자료(행마다 url). verified 열에 원문 열람 여부
- **참고**: 날짜 미확인 사건 2건(2025-04 전장연, 2025-09 불꽃축제)은 넣지 않음

### `web_university_calendar`

- **위치**: `data/lake/raw/web/university_calendar.jsonl`
- **형식**: JSONL
- **출처**: 아주대 공식 학사일정(2023~2026 전 학기), 가천·한양·성균관·단국 일부 학기(행마다 url, official 열)
- **참고**: 경희대 국제캠퍼스, 축제는 미확인

### `calendar_day`

- **위치**: `data/lake/silver/calendar_day/data.parquet`
- **형식**: parquet
- **단위**: 날짜 1행
- **키**: `date`
- **만드는 명령**: uv run pipeline/calendar_day.py
- **입력**: `kasi_holidays`, `web_university_calendar`, `web_event_calendar`

| 열 | 뜻 |
|---|---|
| `is_offday` | 주말 또는 공휴일 |
| `offday_run_len` | 쉬는 날 묶음 길이(근로자의날 포함해 계산) |
| `is_bridge` | 쉬는 날 사이에 낀 평일 |
| `days_before_long_break, days_after_long_break` | 3일 이상 연휴까지 남은 날·지난 날(7일 이내) |
| `is_labor_day, is_year_end` | 5-01, 12-24~31 |
| `univ_state` | 기준 대학(아주대) 학기·중간고사·기말고사·계절학기·방학 |
| `univ_week` | 개강 후 주차 |
| `ev_*` | 시행된 사건(파업·준법·시위·폭설·수능·고속도로·행사 통제·정책 변경) |
| `events_cancelled` | 철회·보류·예고된 사건 종류 |

### `live_raw_vm`

- **위치**: `data/lake/raw/live_vm/*.jsonl`
- **형식**: JSONL(요청 1건 = 1줄)
- **출처**: gs://transportacle-raw-1/raw (경기도 버스위치·도착 API 원본, VM 22:15 백업)
- **다시 받기**: uv run --group model models/predict_daily.py (gcloud storage rsync)

### `live_raw_pubsub_objects`

- **위치**: `data/lake/raw/pubsub_bus_raw/*/*.jsonl`
- **형식**: JSONL(메시지 1건 = 1줄, 수집기 원본 줄과 같음). 2026-12-15 22:34 KST부터 api=kma_asos 줄(기상청 API허브 수원 119 직전·현재 정시, body는 고정폭 텍스트, 결정 0033)도 섞인다
- **출처**: gs://transportacle-raw-1/pubsub/bus-raw (구독 bus-raw-archive, 결정 0024; 날씨는 Cloud Run Job weather-job)
- **다시 받기**: uv run --group model models/predict_daily.py --source pubsub

### `live_raw_pubsub`

- **위치**: `data/lake/raw/live_pubsub/*.jsonl`
- **형식**: JSONL(요청 1건 = 1줄)
- **출처**: live_raw_pubsub_objects
- **다시 받기**: uv run --group model models/predict_daily.py --source pubsub

### `prediction_m2`

- **위치**: `data/lake/gold/prediction_m2/service_date=*/rows.parquet`
- **형식**: parquet
- **단위**: 노선 × 응답 × 닿은 편 1행. F027c부터 22노선, 노선 순 정렬·노선마다 row group 하나(결정 0035)
- **키**: `route_id`, `pred_at`, `trip_key`
- **만드는 명령**: uv run --group model models/predict_daily.py
- **입력**: `live_raw_vm`, `kma_asos_hourly`, `calendar_day`

| 열 | 뜻 |
|---|---|
| `route_id` | 경기도 API routeId (F027c) |
| `trip_key` | 3103은 YYYY-MM-DD:veh:trip_no, 다른 노선은 YYYY-MM-DD:route:veh:trip_no (live_label과 같은 편 키) |
| `target_stop_id, target_stop_index` | 노선별 핵심 정류장(stop_map.json routes[r].key_stop·key_index) |
| `status` | 예측 또는 제외 사유 |
| `p_raw_rt, p_cal_rt` | 날씨를 실시간 결측 규칙으로 채운 확률(S-5 판정) |
| `p_raw, p_cal` | 관측 날씨로 낸 확률(참고) |
| `te_b1` | 기준선 |
| `wx_missing` | 수신 시각 직전 정시 날씨 없음 |
| `eta_source` | ETA 조회 출처 칸·인접10·인접20·인접30·정류장·없음(칸 외는 대체 행, 결정 0018). ETA 조회 전 제외 행은 null |
| `eta_cell_n` | 원래 칸(정류장, 응답 수신 시각의 10분 칸)의 학습 표본 n, 칸이 없으면 0, 조회 전 제외 행은 null |
| `eta_min` | 고른 ETA 분(5분 하한 적용 전). 없음과 조회 전 제외 행은 null |

### `live_label`

- **위치**: `data/lake/gold/live_label/service_date=*/labels.parquet`
- **형식**: parquet
- **단위**: 노선·편 1행 (정답 제외 사유도 같은 행에 status로 남김). F027b부터 22노선
- **키**: `trip_key`
- **만드는 명령**: uv run --group model models/live_label.py
- **입력**: `live_raw_vm`, `prediction_m2`

| 열 | 뜻 |
|---|---|
| `route_id` | 경기도 routeId (F027b부터. 없는 옛 파일은 3103만) |
| `trip_key` | 3103은 YYYY-MM-DD:veh:trip_no (prediction_m2와 같은 편 키), 다른 노선은 YYYY-MM-DD:route:veh:trip_no |
| `status` | 정답 또는 제외 사유(목표 앞 관측 없음, 승차 정류장 미관측, 수집 공백 등) |
| `y` | status = 정답일 때만, seat_before ≤ 1 |
| `seat_before, before_station_seq` | 목표 첫 관측 전 순번이 가장 큰 관측의 빈자리와 그 stationSeq(silver 밖 지점 포함, 3103은 31~33) |
| `target_stop_id` | 노선 핵심 정류장(stop_map.json routes[r].key_stop) |
| `seat_target_first, n_target` | 목표 첫 관측 값과 관측 횟수(진단용, y에 안 씀) |
| `has_prediction` | prediction_m2에 같은 편의 status='예측' 행이 있음 |

### `eta_obs`

- **위치**: `data/lake/gold/live_label/service_date=*/eta_obs.parquet`
- **형식**: parquet
- **단위**: 노선·편·위치 응답 1행(목표를 처음 본 응답보다 이르고 목표 순번보다 앞선 관측). 관측과 목표 사이 수집 공백이 있으면 뺌
- **키**: `route_id`, `veh`, `trip_no`, `station_seq`, `tod_min`
- **만드는 명령**: uv run --group model models/live_label.py
- **입력**: `live_raw_vm`

| 열 | 뜻 |
|---|---|
| `route_id` | 경기도 routeId |
| `veh, trip_no` | 차량 vehId, live_label과 같은 편 번호 |
| `station_seq` | 관측 순번(stationSeq, silver 밖 지점 포함) |
| `tod_min` | 관측 시각 KST 분(0~1439) |
| `minutes` | 그 관측부터 목표를 처음 본 응답까지 분(폴링 1분 간격 해상도) |
- **주의**: 파일이 없다

### `quality`

- **위치**: `data/lake/gold/quality/service_date=*/metrics.parquet`
- **형식**: parquet
- **단위**: 날짜·노선·목표 정류장 1행 (경고 판정은 같은 폴더 summary.json의 checks)
- **키**: `service_date`, `route_id`, `target_stop_id`
- **만드는 명령**: uv run --group model models/quality_daily.py
- **입력**: `prediction_m2`, `live_label`

| 열 | 뜻 |
|---|---|
| `n, pos, exp_pos` | 정답 편 수, 만석 편 수, 예측 확률 합(기대 만석 수) |
| `brier_m2, brier_te_b1` | p_cal_rt와 조회표의 Brier |
| `ece10` | 10구간 보정 오차(기록용, 표본 적으면 흔들림) |
| `spiegel_z` | 그날 Spiegelhalter Z |

### `public_summary`

- **위치**: `gs://transportacle-public/{live,night}.json (배치 VM 사본 data/lake/gold/public/night.json)`
- **형식**: json
- **단위**: 파일 하나가 최신 상태 한 건(덮어씀)
- **키**: `generated_at`
- **만드는 명령**: models/serve_live.py(live), uv run --group model models/public_summary.py night --date D --upload
- **입력**: `prediction_m2`, `live_label`, `quality`

| 열 | 뜻 |
|---|---|
| `next` | 3103 화랑공원남편 다음 편 도착 예상 HH:MM·탈 확률(최대 5) |
| `routes` | 노선별 n·pos·brier_m2·brier_table(가장 이른 lead) |
| `history` | 최근 7일 전 노선 합계 |
- **주의**: 파일이 없다
