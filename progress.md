# Progress

새 항목은 맨 위에 추가한다.

## 2026-12-19 18:40 — 프로젝트 소개 문구 교체(대중교통 탑승 예측)
- 사용자 "프로젝트 내에 있는것도 찾아서 다 바꿔" → 목록 "이대로 진행". `CLAUDE.md` 프로젝트 줄, `SPEC.md` 목표(범위 밖 "다른 노선 추가 수집(S-15)" 삭제, 이미 22노선), `pyproject.toml` 설명, `infra/grafana/dashboards/public.json` 제목·설명.
- Grafana: terraform 2개 변경(대시보드 객체·Cloud Run 리비전), /api/search 제목 "transportacle 운영·품질" 확인. 식별자 표·폰 화면·과거 기록은 그대로.

## 2026-12-19 18:20 — F039 공개 페이지 대문 교체
- 사용자: "3103 땜에 시작했지만 근본은 지금 목표한 대중교통을 탈 수 있을지 확인하는 프로젝트". `site/index.html` 첫 화면을 "지금 기다리는 그 차, 탈 수 있을까?"(실시간 대중교통 탑승 예측)로, 그림을 노선별 탈 확률이 뜨는 정류장 안내판으로 바꿈. 3103 출발 이야기는 "왜 만들었나"로 옮김. 제목 "대중교통 탈 확률 예보".
- 확인: 로컬 데스크톱·모바일(375px) 화면, terraform으로 공개 버킷 index.html 갱신, 아티팩트 갱신.

## 2026-12-19 17:40 — F039 공개 설명 페이지(실제 데이터 갱신)
- 사용자: 처음 보는 사람용 시각 자료 → "하루 동안 어디서" 확장 → 주기 갱신 B안 → 파일 목록 "이대로 진행". 결정 0037.
- 바꾼 것: `site/index.html`(작동 방식 12단계, 버스 따라가기, 밤 정리 사슬, 지금 이 순간), `models/public_summary.py`(live·night, 허용 키만), `models/serve_live.py`(2분마다 live.json, 별도 스레드·실패 무시), `orchestration/definitions.py`(public_summary 자산), `infra/public_site.tf`.
- 배포: terraform 5개 추가(버킷·allUsers 읽기·서빙/배치 쓰기·페이지). 서빙 VM(옛 파일 /srv/transportacle/backup_f039/old.tar, 복구 152.9초), 배치 VM(/srv/batch/backup_f039/old.tar, 데몬·웹서버 재시작). 12-18 public_summary만 실행 10초 성공.
- 확인: https://storage.googleapis.com/transportacle-public/index.html 200, live.json 17:31:48 생성(3편 추적, 확률 0편), night.json 12-18 21노선·7일. 시험 35 OK. ruff는 uv 캐시 잠금(os error 32)으로 못 돌림.
- 남은 것(F039 passes false): 수집 시간 중 live.json 갱신 주기, 22:30 정기 실행 뒤 night.json 날짜 확인.

## 2026-12-19 15:40 — #146 품질 지표 노선별, #145 날씨 실패에도 예측 계속, 12-17 재처리
- 사용자 "그동안 할 일" → 1·2번 "진행, 모든 수단을 동원".
- `models/quality_daily.py`: 노선·날짜로도 붙임, metrics 노선×정류장, 경고 전 노선(all)·3103(checks_3103) 따로. 12-18: 21노선 21행, 3103 최근 7일 27편 만석 0(보정 정상), 기준표 비교 보류(만석 1).
- `models/predict_daily.py`: 날씨 받기·대조 실패면 사본 복원 + WARNING + summary "날씨 갱신".실패, 예측 계속. 가짜 fetch로 확인.
- 배치 VM 배포(옛 파일 /srv/batch/backup_f146/old.tar, SHA 확인). 12-17 전체 재처리 694초 성공(eta_obs 생김, #147), 12-15·16·18 quality+gold_sync 다시(17~29초).
- 추가 수단 측정(시간 순서 검증): 최근 노선·정류장 만석률 0.0834 → 0.0819(노선 절편과 비슷), 시간대까지 나누면 0.0974로 나빠짐(표본 부족).
- F038 스팟 VM 1차 디스크 부족 실패(#148) → `train-f038-gap2`(200GB) 재실행 중.

## 2026-12-19 15:10 — F038 앞차 간격 특징 M3(진행 중, 스팟 VM 학습)
- 사용자: "모든 지표를 극단적으로 줄일 방법" → findings(앞차 간격) → "간격 특징 재학습" → 정의 A+B·파일 5개 승인 → F038 추가.
- 정의: 빈자리를 잡은 정류장(seat_lead 정류장)에서 같은 날·노선 앞차와의 통과 시각 차(분, 출발 없으면 도착 = 빈자리 known_at 기준), 앞차가 그 정류장을 떠날 때 빈자리(없으면 그 앞 마지막 값). 첫 차는 빈 값.
- 바꾼 것: `models/lead_time.py`(hw·pseat, `gap` 비교 명령), `models/calibrate.py`(GAP_COLS·assign_lead), `models/train_final.py`(`--gap` → gold/model/m3, M2 표 복사), `models/serve_predict.py`(Trip.at, gap_at, features_at others, TRANSPORTACLE_MODEL), `models/serving_parity.py`(같은 노선 모든 편 재생, hw·pseat 비교).
- 확인: 1월 silver로 lead 표 시험(2,100만 행, hw 있는 비율 79%, 중앙값 19.4분, 검사 통과, 4분 54초). M2 12-15 예측 변경 전과 모든 열 같음(102,677행, 3분 38초). serving_parity 전과 같음(16/16, seat_lead 8·rem_lead 9). 시험 35 OK. ruff는 uv 캐시 잠금(os error 32)으로 미실행.
- 실행 중: 스팟 VM `train-f038-gap`(n2-highmem-8, 최대 5시간, 05:55 UTC 시작): lead full → gap 비교 → train_final --gap. 결과 gs://transportacle-raw-1/train/f038-gap/(out/, lead_seats_full.parquet).
- 남은 것: 결과 받아 시험 창 비교·parity(hw 포함)·실시간 12-10~18 M3 재생 비교 → 판정.

## 2026-12-19 — 날씨 작업 5xx도 경고로(troubleshooting #142)
- 12-17 04:30 KST 오류 메일 = API허브 500 1건, 04:33 재시도로 자료 손실 없음. 사용자 "경고로 낮춰": weather-3 배포, ERROR 알림은 4xx·발행 실패만.


## 2026-12-19 01:00 — F037 화면 도착 시각 최근 실측(L)·확률 없는 편 표시, lead_min 실험(결정 0036)
- 사용자: 사용 평가 → 원인 분석 → "고쳐줘" → "모든 결정은 정확도 기준"(CLAUDE.md·메모리) → "사례·자원으로 찾아" → "확률 영향도 같이" → "진행해".
- 바꾼 것: `models/eta_recent.py`(새), `models/live_label.py`(eta_obs.parquet 추가, labels 값 전과 같음: 12-10 상태 열 자료형만 다름), `models/live_lookup.py`(arrive_at = L 우선, arrive_min·arrive_source), `models/serve_live.py`(eta_obs 14일·3103만 한 시간마다, 스냅숏 arrive), `models/serving_page.html`(확률 없는 편도 시각순·"확률 미산출"), `models/lead_source_exp.py`(실험), `infra/explore.tf`(BigQuery 외부 표 transportacle_explore.bus_raw, apply 2 추가), `catalog/datasets.yaml`(eta_obs).
- 정확도(3103 실시간, 과거 날짜만): 같은 행 1,778 T 6.94 → L 5.65분, 기점 대기 10.6 → 3.2분(다른 날 모두). lead_min 실험: 위험 칸 Brier oracle = T = 0.09673 → lead_min 유지.
- 배포: 배치 VM live_label·eta_recent(SHA 171daede·16cfb1d6, 옛 파일 /srv/batch/backup_f144/old.tar), 지난 날짜 eta_obs 12-10~16·18 만들어 버킷에(12-17 없음 #147). 서빙 VM 4개 파일(SHA e4aa3841·90a53b87·973e37ab·16cfb1d6, 옛 /srv/transportacle/backup_f144/old.tar) 재시작 00:32 KST, 복구 119초, NRestarts 0, /state eta_recent_days 8일, 메모리 사용 917MB.
- 시험 35 OK, ruff 새 지적 0(기존 지적은 그대로). 브라우저(375×812)로 확률 있는/없는 첫 편 두 경우 화면 확인(가짜 state).
- 남은 것(F037 passes=false): 12-19 운행 시간 /state·화면 확인, 22:30 배치가 eta_obs를 만드는지, 스냅숏 arrive로 하루 이상 MAE 대조.

## 2026-12-17 22:45 — 무인 5일 판정(예약 작업, 실제 실행 12-18 23:42)
- 판정: **미통과**. 12-17 일정 실행 실패(troubleshooting #145), 12-15 산출물은 수동 재실행본, 12-15부터 품질 지표가 노선별이 아님(#146). F010·F029 passes는 false 유지.
- Dagster 실행 기록(배치 VM, 12-13 13:00 UTC 뒤): 일정 실행 12-13 b2af68b9 SUCCESS 43초, 12-14 3316208a 556초, 12-15 b7da226f 576초, 12-16 13b41c5f 201초, 12-17 29af41a3 **FAILURE** 90초, 12-18 60b234de SUCCESS 706초. 수동 실행 1건: 12-16 11:15 UTC d7dad1c0(12-15 파티션, F027d 배포 확인용, 660초).
- 날짜별(KST 생성 시각은 버킷 객체 시각):

| 날짜 | prediction_m2 | live_label | quality | 원본=기록 응답 | 대조 검사 | 무인 |
|---|---|---|---|---|---|---|
| 12-13 | 22:30:43 | 22:30:45 | 22:30:47 (1행) | 360=360 | 통과 | O |
| 12-14 | 22:39:18 | 22:39:20 | 22:39:22 (1행) | 360=360 | 통과 | O |
| 12-15 | 12-16 20:25:50 | 20:25:56 | 20:25:58 (14행) | 360=360(일정·수동 둘 다) | 통과 | 일정 실행은 성공(22:39), 버킷본은 수동 재실행으로 덮임 |
| 12-16 | 22:33:18 | 22:33:21 | 22:33:24 (14행) | 360=360 | 통과 | O |
| 12-17 | 없음 | 없음 | 없음 | 미실행 | 미실행 | X(prediction_m2 실패) |

- 12-17 실패 원인: `중단: HTTPError 500 https://apis.data.go.kr/1360000/AsosHourlyInfoService/getWthrDataList`(13:31:35 UTC), predict_daily 종료 코드 1 → 하위 live_label·quality·gold_sync 미실행. 실패 로그는 Cloud Logging syslog에 13:31:35·13:31:36 도착, 알림 발송 여부는 미확인. 12-18은 정상.
- F029 1단계: 행은 12-13~16 날마다 추가, 12-17 없음. 12-15부터 22노선인데 metrics가 14행이고 route_id가 모두 216000107(`quality_daily.py` ROUTE_ID 고정, 핵심 정류장별 집계) → 날짜·노선별 아님.
- F010 steps 정리: 1 기록 있음(findings 12-13: batch.tf, 외부 IP 없음, 웹 127.0.0.1:3000·IAP 터널, 터널 접속 화면 기록은 미확인) / 2 일부(PC `dagster dev`에서 raw_day→prediction_m2→live_label만, VM 화면·대조 표시는 미확인) / 3 미충족(12-17) / 4 충족(12-13~16·18) / 5 일부(PC 재처리 결과 = CLI, 화면 backfill 미확인) / 6 미충족(검사는 원본=예측 응답 수뿐, 발행·보관·편 수·P2 알림 없음) / 7 일부(PC 실패 단계만 재실행 확인, VM 12-17 실패 원인은 로그에서 찾음, VM 재실행 미확인) / 8 충족(826 MiB → e2-medium, F027d cgroup 최대 2,263 MiB #143).
- F029 steps 정리: 1 미충족(위) / 2 기록 있음(12-13 "경고 시험 OK", 수치 미기재).
- 다음 할 일(사용자 승인 필요): 12-17 파티션 재실행, 날씨 갱신 실패 시 예측을 막지 않게(재시도 늘리기 또는 이전 날씨로 진행·기록), quality_daily 노선별 집계, F010 6단계 대조 확장·P2, 5일 무인 다시 세기.

## 2026-12-16 20:30 — F027d 배치 VM 배포(통과는 22:30 일정 실행 확인 뒤)
- 코드 수정 없음: 3103 대조 검사는 summary 최상위(3103)를 읽어 그대로 동작. PC Dagster 12-15 파티션(prediction_m2~gold_sync) 성공, 예측 22노선 102,677행·정답 22노선 885행·대조 통과.
- 배치 VM 배포(사용자 "진행"): 파이썬 10개·targets.json·eta.parquet·stop_map.json, SHA-256 PC와 같음, 옛 파일은 `/srv/batch/backup_f027d/old.tar`. F011(p_cal_live)도 이번에 배치 VM에 처음 반영.
- VM 12-15 실행: 665초, cgroup 최대 2,263 MiB(페이지 캐시 포함, troubleshooting #143), 대조 통과, 버킷 lake/gold에 3개 폴더. 버킷 결과 = PC 결과(정답·p_cal 같음, p_raw 계열 최대 1.1e-16).
- 서빙 VM 배포(사용자 "지금 배포", 20:29:48 KST 재시작): serve_live·serve_predict·trip_logic·eta.parquet·stop_map.json, SHA-256 PC와 같음, 옛 파일 `/srv/transportacle/backup_f027d/old.tar`. 복구 213.4초(스풀 10,390·보관 66줄), NRestarts 0, 첫 state lag_s 154.1 → 다음 36.7, 편 4.
- 남은 것: 12-16 22:30 일정 실행 뒤 버킷 노선별 결과 확인(2단계).

## 2026-12-16 — 날씨 수집 오류 메일 정리(사용자 "확인하고 고쳐")
- 원인: API허브 시간 초과가 몰려 세 번 재시도가 모두 실패한 실행 7/134 → 실행마다 ERROR 알림(troubleshooting #141). 시간 제한·재시도 간격 늘림, 일시 실패는 WARNING, 오류 알림은 stdout ERROR만. weather-2 배포, apply 2 변경, 1회 실행 200.

## 2026-12-16 — F027c 통과: 노선별 ETA·다노선 예측 기록(결정 0035)
- 사용자 선택: ETA는 eta.parquet에 route_id(A), 저장은 "한 파일, 노선 순 정렬·노선마다 row group"(C), 테이블 형식(D)은 나중 → F036 추가(사용자 승인).
- 바꾼 것: `models/features.py`(build_eta 노선별 핵심 정류장, `features.py eta` 명령), `models/serve_predict.py`(Target·route_targets, Bundle te·ETA 노선 키, Replay·features_at·record 노선 인자, route_id 열, record_routes), `models/predict_daily.py`(노선별 row group 쓰기, summary 노선별·실패 노선), `catalog/datasets.yaml`.
- 검증: ETA 54,478행·빈 칸 0%, 3103 1,249행 옛 표와 같음(`features.py eta` 1분). 12-14·15 Pub/Sub 원본(252MB 받음): 22노선 모두 성공, 행 100,392·102,677, 확률 12,814·12,929, 하루 약 20초, row group 22개 각 한 노선. 3103 행은 옛 코드와 모든 열 같음. serving_parity 이전과 같음(seat_lead 8·rem_lead 9, #49 유형). 시험 35 OK, ruff 기존 9건만.
- 배포 안 함: 서빙·배치 VM은 옛 코드·옛 eta. 새 eta를 옛 코드가 읽으면 3103 ETA가 섞이므로 코드·eta·stop_map을 함께 올려야 한다(F027d). 로컬 gold prediction_m2(12-10·11)는 다시 만들지 않았다. 다음: F027d.

## 2026-12-15 — F027b 통과: 다노선 정답(결정 0034)
- 사용자 선택: 앞 값 구간 "핵심 정류장 앞 3개", 출력 "한 파일 + route_id", 핵심 정류장은 targets.json key_stops → stop_map.json. 가상 지점은 처음 "실제 정류장만" → 편향 발견 → "다 테스트해서 보완" → V3(구간 하한은 실제 정류장 3개, 앞 값은 그 안 가장 늦은 관측).
- 바꾼 것: `collector/targets.json`(key_stops 22), `models/build_stop_map.py`(key_stop·key_index·key_seq·board_min_seq, 3103 25·34·31 검사), `models/serve_predict.py`(responses·Replay route 인자), `models/live_label.py`(노선별 판정, route_id, `--raw-dir`, 예측 기록 없으면 has_prediction=False), `models/serve_live.py`(기록 화면 3103만: 9100·3202도 화랑공원 목표).
- 검증: stop_map 기존 필드 전후 같음. 3103 12-10·11 labels 다시 만듦: status·y·seat_before 전후 같음, 제외 편 2개(목표 미도착)만 진단 열 before 순번 23→24(silver 밖 지점). 12-14·15 옛 코드 대비 3103 status·y·seat 같음. 시험 35 OK, ruff 기존 9건만.
- 12-14·15 정답(편/정답/양성, 12-14 · 12-15): 3003 38/28/4·40/27/4, 5100 54/41/19·55/42/21, 7790 23/19/0·24/18/3, 7800 68/54/19·73/55/22, 9100 22/15/4·21/16/4, 3330 66/49/9·65/47/11, 9007 35/21/1·35/22/4, G8110 43/33/3·43/32/4, 3102 23/17/3·23/16/5, 3103 10/7/0·10/7/0, M7731 53/40/2·53/39/0, M7412 32/22/3·32/23/2, 3202 11/8/0·11/8/1, 3000 33/23/5·32/23/3, 5005 42/28/6·45/30/6, 5600 42/27/9·43/28/5, 9241 17/14/1·17/13/2, 1650 62/37/13·62/38/11, 8106 54/36/12·55/36/16, M5107 74/49/5·73/50/5, M4108 36/25/5·35/26/3, M4130 38/27/5·38/28/10. 합 정답 620·624, 양성 128·142. 12-14·15 결과는 세션 임시 폴더에만 썼다(로컬 gold에는 12-10·11만 다시 씀).
- 배포 안 함: 배치 VM은 옛 live_label·옛 stop_map. 새 코드는 key_stop 있는 새 stop_map이 필요(F027a와 함께 올려야 함). serve_live 필터도 서빙 VM 미반영(배치 정답에 다른 노선이 들어가기 전에는 영향 없음). 다음: F027c.

## 2026-12-15 — F027 분할(사용자 승인), F027a 통과
- F027 → F027a(규칙·정류장표)·b(정답)·c(ETA·예측)·d(배치). 
- F027a: `models/build_stop_map.py`가 22노선 정류장 순번표·시작 정류장·front_max_seq를 stop_map.json routes에 씀(5.6초, 한 편 두 번 지나는 정류장은 dup_stops로 뺌: 200000108 1개). `trip_logic.is_front_start(first_seq, front_max_seq)`, `serve_predict.start_rule()`로 Replay가 노선별 규칙 사용(FIRST_STOP_IDS 상수 삭제). 3103 순번표 43개 전후 같음. 3103 전후: 12-10·11 각 1편(216001126:1, 16:00 전 출발) 시작 미확인으로 바뀜, 확률 행 −33·−27(findings). 시험 35 OK, ruff는 #123 재발(UV_CACHE_DIR 우회, 기존 B905 5건만).
- 배포 안 함: 서빙·배치 VM은 옛 코드·옛 stop_map 그대로. 새 코드는 새 stop_map(routes)이 있어야 하므로 함께 올려야 한다(사용자 확인 필요). 다음: F027b.

## 2026-12-15 — F027 1단계: 다노선 편 시작 기준(B안)
- 사용자: 탐색은 이번만 원본 로컬, 다음부터 BigQuery 외부 테이블. 편 시작은 "정확도 우선" → B(학습 시작 정류장 + 실시간 순번). 결과 findings "다노선 편 시작 기준". 노선별 front_max_seq 2~9, 시작 인정 83~100%(234001577 57%).
- 확인: 모델 산출물 te_*·cap·recalib_seed는 전 노선(403), eta.parquet은 3103만(route_id 없음) → 다노선 예측에 노선별 ETA 표 필요. 핵심 정류장은 silver에 있음.
- 다음: F027 분할안·바꿀 파일 목록 승인.

## 2026-12-15 — F011 2단계(서빙·배치 반영) 구현, 배포 전
- `feature_rules.parse_kma·live_weather·weather_as_of`(그 시각까지 받은 날씨, 정시 값이 아직 없으면 직전 정시), `serve_predict.record` p_raw_live·p_cal_live·wx_live_hour 열, `live_lookup` 확률을 p_cal_live로.
- 검증: 시험 35 OK. serving_parity exit 1(seat_lead 8·rem_lead 9행, 날씨 특징 일치, #49 유형). 12-11 원본+매시 20분 합성 날씨 줄: 확률 137행 모두 당일 날씨, 같은 시각 112행 p_cal_live = p_cal(차 0), 20분 전 25행은 직전 정시. 12-15 실제 원본은 날씨 줄(22:34~) 뒤 3103 예측 행이 없어 겹침 없음.
- 서빙 VM 배포(사용자 "배포", 23:12): 3개 파일 SHA-256 PC와 같음, NRestarts 0, 복구 225.8초(#140), /state에 p_cal_live·wx_live_hour 필드 확인(밤이라 확률 행 없음).
- 남은 것: 12-16 16:00 이후 실제 서빙 행·배치 예측 기록(prediction_m2 wx_live_hour)의 날씨 결측 0% 확인 → F011 통과. quality_daily는 아직 p_cal_rt를 평가한다.

## 2026-12-15 22:45 — 수집 뒤 점검(예약 작업, 12-14·12-15)
- F026 통과: 다노선 원본(수집기 VM `data/raw_multi`) 12-14·15 모두 12,960줄, 대상 36개(위치 21·도착 15) 각 360, 상태 200·resultCode 0. 3103 원본 720(위치·도착 각 360, 12-13과 같음). Pub/Sub 보관본(`gs://transportacle-raw-1/pubsub/bus-raw/날짜/`)도 대상 38개(3103 포함) 각 360분. 요청 수(`logs/collect*/날짜.jsonl` request·attempts): 위치 7,920·7,922(79.2%), 도착 5,760·5,761(57.6%) ≤ 80%. unittest 35개 OK. 1단계는 --once 발행 시험 대신 --daily(같은 collect_once 매 분)로 노선마다 로컬·Pub/Sub 확인.
- F034 미통과: serving_lag_s 12-14·15 16:01~22:00 KST 각 360점(평균 1.5·1.6초), batch_events RUN_SUCCESS·raw_vs_prediction passed가 12-14·15 22:39~22:40 KST 1건씩. 공개 대시보드(2일 창)에서 VM 메모리가 한 줄(범례 `{{metric.label.instance_name}}`)로 세 VM 구분 안 됨, 서빙 오류 패널 "No data"(오류 0건이라 시계열 없음) → 2단계 미충족(troubleshooting #140).
- F010·F029: 12-13·14·15 일정 실행(`dagster/schedule_name=daily_batch_schedule`, 수동 실행은 12-13 11:51 UTC 뒤 없음) SUCCESS, 버킷 lake/gold prediction_m2·live_label·quality 날짜마다 생김. 버스 응답 수 = 기록 응답 수 = 360(VM 3103 위치 360과 같음). quality 행 12-13~15 대시보드 표에 보임. 무인 3일 연속(5일 차 12-17). 실행 시간 43초 → 9분 16초·9분 36초(다노선 원본 12배).
- 운영: 세 VM 서비스 NRestarts 0(collector·collector-multi·serving·dagster-daemon·webserver·ops-agent), 12-14 이후 커널 OOM 0. 12-15 다노선 재시도 3건(18:58~18:59 URLError, 2차 성공), Pub/Sub 발행 실패 2건(20:02·20:10 TimeoutError, 즉시 재발행). 보관본 12-15 20:15~20:17 중복 38줄(하류 중복 제거로 예측 영향 없음). 알림 사건 목록은 콘솔 로그인 필요로 미확인, 정책 조건 기준 발화 근거 없음. 다노선 발행 실패는 알림 지표에 안 잡힘(#141).
- 다음: F034 대시보드 메모리 그룹 키·오류 0 표시 고치고 배포(사용자 승인), 다노선 지표 필터 보강(#141), 12-17 뒤 F010 3·4단계 판정. F027 착수 가능(다노선 원본 2일치 있음).

## 2026-12-15 — F011 당일 날씨 1단계(결정 0033, C안) 진행 중
- 사용자: 당일 날씨 받기 → 시스템 설계 비교 뒤 C(Scheduler + Cloud Run Job → bus-raw). `collector/weather_job.py`, `infra/weather_job.tf`, runbook "P2 날씨 수집". 기반 apply 8개, 이미지 collector:weather-1 빌드 성공(#138).
- 사용자 키 버전 1 → apply 5 추가(#139 해결). 22:34 1회 실행 성공, 보관 버킷에 kma_asos 줄 확인. 10분 일정 정상(22:40·22:50·23:01 published). 공개 지연: 23:01 호출에 23:00 관측 없음, 22:34엔 22:00 있음 → 1~34분 사이(사용자 "측정 그만"으로 중단). 이후 PC 대기 없이 Cloud Logging `weather_done.rows` 기록을 나중에 한 번 조회해 잰다(사용자 "5분 이상 기다리는 작업 만들지 마"). 첫 연결 시간 초과(11초)가 잦음(4번 중 3번), 재시도로 성공. 다음: 2단계(서빙·배치 반영).

## 2026-12-15 — 결정 0032 스팟 VM 학습 경로, F011 날씨 효과 실험 VM 실행
- 사용자 "A+B 함께": `models/wx_effect.py`(prep 캐시/run), `infra/train.tf`(SA train-job, train/ 접두·train- VM만) apply 3 추가, `infra/jobs/run_spot.ps1`·`startup_train.sh`. 연기 시험 smoke1 실패(libgomp1, troubleshooting #135) → smoke2 exit 0, 44초, 출력 업로드·VM 자동 삭제 확인. tar 경로 문제 #134.
- 실험: n2-highmem-8은 메모리 부족(#136) → n2-highmem-16 f011-wx2 exit 0, 명령 673초, VM 자동 삭제 확인. 결과(findings): 현재 서빙(결측 규칙) Brier +0.00072, 날씨 없이 학습 +0.00011(관측 날씨 기준). 다음: F011 방향(당일 날씨 받기 / 날씨 없이 재학습) 사용자 선택.

## 2026-12-14 — F011 날씨 효과 측정 중단(사용자 PC 종료)
- 서빙 날씨 원천 선택 전에 효과부터 재기로 함(사용자). 1~8월 학습·9~10월 평가로 관측 날씨/결측 규칙/날씨 없이 학습 Brier 비교 스크립트 `data/lake/work/f011/wx_effect.py`(Git 제외). 실행 중 중단, 결과 없음. 다음: `uv run --group model python data/lake/work/f011/wx_effect.py <저장소> data/lake/work/f011/wx_effect.json` 재실행(자료 적재만 1,417초, 학습 2번 미측정). 눈은 평가 구간(9~10월)에 없어 따로 못 잰다.

## 2026-12-13 23:45 — F025 통과, F011 2단계, F034 Ops Agent
- F025: 도착 API 오늘 1,100건 모두 정상 → 계획 호출 수가 10,000의 80% 이하(위치 79%, 도착 58%). passes true.
- F011 2단계: API허브 시간자료 = 학습 ASOS(960시간 같음). 다음: 서빙에 당일 날씨 붙이기.
- F034: 서빙·배치 VM Ops Agent(journald) 설치, 메모리 +125MiB/+112MiB, 로그 유입 확인. 서빙 지연은 12-14 16:00, 배치 줄은 12-14 22:30 뒤 확인.

## 2026-12-13 23:15 — F034 서빙·배치 지표 준비(Ops Agent 설치 전)
- 로그 지표 serving_lag_s(새 3103 위치 줄로 재계산할 때만 lag_s), serving_errors, batch_events(RUN_SUCCESS·RUN_FAILURE·대조 passed/failed) apply(3 추가). 대시보드 "서빙·배치" 줄, VM 메모리 세 VM. 서빙 배포(NRestarts 0, 복원 31.7초).
- 서빙·배치 VM Ops Agent 설치(journald만, infra/vm/ops-agent-journald.yaml)는 권한 확인 대기.
- F011: API허브 단건(kma_sfctm2) 정상, 기간(kma_sfctm3)은 403 "활용신청이 필요한 API" → 사용자 신청 중.

## 2026-12-13 23:15 — F034 Grafana 배포(통과는 서빙·배치 지표 뒤)
- 결정 0031. `infra/grafana.tf`, `infra/grafana/`(데이터 출처·대시보드 Git), 수집 요청·응답 시간 로그 지표 2개. 공개 200·편집 403·재배포 복원 확인. Cloud Monitoring PromQL 플러그인 오류 → timeSeriesList.

## 2026-12-13 22:50 — F032 이메일만(사용자 "폰 푸시 말고 그냥 지금처럼 메일로"), 수신 시험
- 기능 목록 F032 설명·1·2단계를 이메일만으로 고침(사용자 승인). 22:50:29 수집기 로그에 시험 줄(test=true, kind=client) → Cloud Logging 22:50:30 → "P1 API 4xx·결과 코드 오류" 사건 OPEN 22:51:32(약 63초). 메일 도착 시각은 사용자 확인 대기, 해결(자동 종료 30분)은 약 23:21.

## 2026-12-13 밤 — F032 VM 꺼짐 알림, 로그 버킷 오탐 정리, F011 1단계
- `vm_down`(P1, uptime 지표 5분 없음, collector·serving·batch, 인스턴스별) plan 1 추가 → apply. 필터를 metric.labels.instance_name으로 고쳐 다시 apply(세 VM 지표 일치 확인). runbook "P1 VM 꺼짐".
- 기존 채널: 이메일 1개, 정책 11개 + vm_down, 예산 알림 있음. 남은 것: 모바일 앱 채널(사용자가 Google Cloud 앱 로그인 필요), 일부러 일으킨 알림 수신 시험.
- 로그 보관 버킷 0개는 VM 권한으로 잘못 센 오탐(troubleshooting #132), 실제 24개.
- F011: 당일 날씨 후보 표(data-sources). 다음 단계는 사용자 신청 필요.

## 2026-12-13 22:32 — 다노선 수집기 배포(사용자 승인)
- collector-multi active, Ops Agent 설정, Terraform 다노선 지표·알림·싱크 적용, 로그 검색 확인. 12-14 16:00 수집 시작 → 하루 뒤 F026 판정, 이어서 F027·F028.

## 2026-12-13 22:30 — 첫 자동 배치 성공(구독 입력)
- Dagster 일정이 12-13 파티션을 돌려 22:31 버킷에 예측(버스 응답 360, 877행, 편 7 = F022 대조값)·정답·품질 올라감. 품질: 보정 정상(Z 0.22, 누적 16편), 기준표·평소 비교 보류. F010·F029 무인 5일 중 1일째.

## 2026-12-13 밤 — F013 통과, 다노선 1회 시험 36건 정상
- 위치 누적 1,080건 정상(운영 한도 적용). 도착 1,000 초과는 미확인. 다노선 수집기 배포는 사용자 승인 대기.

## 2026-12-13 밤 — F008·F020·F021·F022·F030·F031 통과
- 사용자 "오늘 밤 일정 간격 더 빠르게": 22:00:30 확인 → 수집기 배포 → F013, F022는 22:05:30으로 당김. F022는 22:15 백업 타이머 의존을 놓쳐 실패(troubleshooting #131) → 조건 대기로 22:15:33 재실행 성공.
- F013 첫 시도는 수집기 폴더 권한으로 시작 못 함 → sudo bash로 22:05 재시작.
- 배치 입력 pubsub, collector-backup.timer 끔. 로그 보관 버킷 객체 0은 미확인.

## 2026-12-13 — F035 통과, F029 구현(통과는 5일 확인 뒤)
- F035: 버킷 12-11·12 채운 뒤 VM history 19편이 정답 파일과 같음 → 통과.
- F029: 현업 방식 조사 → 결정 0030(Spiegelhalter 7일, ΔBrier 부트스트랩 28일, 기준 14일 ±3σ). `models/quality_daily.py`, Dagster `quality` 단계, 카탈로그 gold/quality. 경고 시험 OK, 배치 VM 배포·12-10~12 실행.

## 2026-12-13 — F035 추가·구현(사용자 A안 "최근 며칠간 어땠는지")
- 기능 목록에 F035 추가(사용자 요청). `serve_live.load_history`·화면 "최근 7일 같은 시간대". 시험 9개(serve_live) OK, 로컬 대조 14편 같음, VM 배포.

## 2026-12-13 — F034 공개 범위 변경(사용자 승인)
- 사용자 "누구나 확인 가능하면 좋겠어 … 그렇게 해": IAP 대신 Grafana 공개 대시보드 한 장만 로그인 없이 공개, 나머지는 관리자 로그인. 4단계를 그에 맞게 고침. 공개 화면은 미리 집계한 작은 표만 읽는다(조회 비용).

## 2026-12-13 — F016 폰 화면·Tailscale(통과는 실제 폰 확인 뒤)
- 결정 0029(사용자 "B Tailscale"). `serving_page.html`, `/` 경로. 로컬 375×812 확인: 한 화면·API 값 같음·오류 문구.
- 서빙 VM Tailscale 설치, 사용자 로그인 대기 → 뒤에 `tailscale serve`로 tailnet 안에만 공개.
- 사용자 로그인·Serve 켬 → tailnet 안에만 HTTPS 공개(Funnel 꺼짐, 밖에서 접속 실패 확인), 아이폰에서 열림 → F016 통과.

## 2026-12-13 — F015 통과: 서빙 조회 API
- `/state`·`/health`(127.0.0.1:8080), 새 위치 줄 즉시 재계산. PC lookup과 3건 같음, 지연 중앙값 0.73초·최대 2.23초, 외부 접근 없음. 시험 27 OK.
- 사용자 질문 "putty는 왜켜진거야?": IAP 포트 전달 터널(-N)이 PuTTY 창으로 뜸 → 확인 뒤 그 프로세스만 종료.

## 2026-12-13 — F010 배치 VM 배포(통과는 5일 무인 뒤)
- 저장 A안(사용자 "A VM 디스크+버킷 동기화"): `infra/batch.tf`, `gold_sync` 자산, Dagster 데몬·웹 서버 단위, 일정 22:30 오늘 파티션(end_offset=1).
- VM 12-10 실행 결과 PC와 같음, 메모리 최대 826 MiB → e2-medium 유지. 첫 자동 실행: 오늘 22:30(12-13).

## 2026-12-13 — F010 Dagster 자산(PC 확인, 통과는 VM 배포·5일 무인 뒤)
- `orchestration/definitions.py`, `pyproject.toml` 의존 그룹 orchestration(dagster, dagster-webserver). DAGSTER_HOME은 `data/dagster`(Git 제외).
- 12-10 Dagster 결과가 CLI와 완전히 같음, 검사 통과, 실패 단계만 재실행 확인. 12-11 예측 차이는 날씨 채움 때문(findings).
- 막힘: 배치 VM에서 산출물(gold)과 입력(m2·silver 약 3GB)을 어디에 둘지 결정 필요.

## 2026-12-13 — F023 통과: 서빙 VM 구독 소비·재시작 복구
- 구독 `bus-raw-serving`+구독 권한(Terraform `-target` 적용), `models/serve_live.py`(스풀 → 버킷 보관 → 구독 10분 seek, (api, 대상, 분) 중복 제거, 매 분 lookup), `infra/vm/serving.service`, 시험 `tests/test_serve_live.py`(전체 25 OK).
- 검증: 스냅샷 8개 편 번호 불일치 0·확률 차 0, 재시작 복구 약 34초, 30분 되감기 중복 주입에도 편 수 같음. 수치는 findings.
- 사용자 지적: 확인 대기를 몇 분씩 잡지 말 것 → 조건 충족 즉시 끝나는 대기로(메모리 short-waits).

## 2026-12-13 — F008 서빙 VM 측정(통과는 22:00 뒤 360줄 확인)
- `infra/serving.tf`: 서빙 VM e2-small·서비스 계정(버킷 읽기·로그·지표)·Cloud NAT·IAP SSH 방화벽·IAP API, `-target`으로 9개만 적용(다노선 알림은 보류).
- 새 사본 26개 OK·exit 0, M 596.0 MiB, O 444.1, M+O 1,040.1 ≤ 1,774.0 → e2-small 유지. F008 2단계 문구를 새 사본 기준으로 수정(사용자 승인).
- 옛 사본(`~/serve`, `tmp/s3a1`) 삭제. 남은 것: 22:00 뒤 그날 위치 360줄 확인.

## 2026-12-13 — 결정 0028 배치 오케스트레이션 Dagster
- 사용자 "이런 구조면 오케스트레이션 툴 필요한거 아냐?" → 비교(A Scheduler+Job, B Workflows, C Dagster, D Airflow) → "C Dagster".
- 수집기는 systemd 유지. 배치는 배치 VM의 Dagster 날짜 파티션 자산. 결정 0024 결정 5 대체(0024 상태 "일부 대체됨").
- F010 설명·단계 수정(자산 그래프, 재처리, 실패 단계만 재실행, 메모리로 VM 크기), F033 첫·셋째 단계를 Dagster 자산으로 수정.

## 2026-12-13 — F026 수집기 분리(결정 0027 B안)
- `collect.py`에 `--targets`·`--service` 추가. 인자 없으면 3103 2건만(targets.json 자동 읽기 제거), 대상 파일에서는 3103 대상을 빼 36건(위치 21·도착 15).
- `infra/vm/collector-multi.service`(새), Ops Agent `collector_multi_json` 수신기, sink 필터, P2 알림 2개(다노선 로그 없음·재시작), 런북 "P2 다노선 수집기".
- 시험 21개 OK, terraform plan 3 추가·1 변경(아직 적용 안 함: 서비스 띄울 때 같이, F013 결과 뒤).

## 2026-12-13 — F026 다노선 수집 코드(통과는 VM 배포·하루 수집 뒤)
- 수집기: 대상 목록을 `collector/targets.json`에서 읽음(없으면 기존 2건 그대로), 동시 8건 호출, 재시도는 회차마다 한꺼번에, Pub/Sub 속성·Kafka 키에 대상 ID.
- 하류: `trip_logic.is_route_location`·`target_of` 추가, 중복 제거 키 (api, 대상, 분). 예측·정답·개발용 조회가 3103 위치 줄만 씀.
- 검증: 시험 21개 OK. 12-10·12-11 원본에 다노선 응답 36건을 매 분 섞은 합성 원본(802→15,238줄, 720→13,680줄)에서 3103 예측 행·정답·조회 결과가 원본과 완전히 같음.
- targets.json: 위치 22(3103 포함)·도착 16, 하루 13,680건. VM 배포는 F013 한도 결과(22:40) 뒤.
- 22:30 예약 배포에 이 수집기 코드가 함께 나감(설정 파일 없이, 수집 동작은 같음).

## 2026-12-13 — F025 2차 선정 확정·3단계 호출(통과는 F013·회차점 뒤)
- 근거를 모두 합친 21노선 확정(결정 0027 표 교체): 3103 정류장·판교권 8, 기록된 불편 4, 서울 회차 직후 승차 5, 경기 중간 정류장 4. 위치 7,920/일, 도착 16정류장 5,760/일.
- 3단계 호출 37건(사용자 승인): 모두 200·0, 위치 형식 3103과 같음, 서울 정류장도 도착 정보 옴, WAIT 실제 관측(예측 있는 것·없는 것).
- 남은 것: 회차점 위치(F027), 4단계 한도 비율(F013 결과 뒤).

## 2026-12-13 — 결정 0027 다노선 B안(불편 근거 + 핵심 정류장 도착 API), F025·F026 수정
- 사용자 "실제로 사라져서 불편이 있던 노선들이야?" → 0025 결정 1 후보는 만석률 기준이라 아님. B안 승인: 저녁 만석 통과 근거로 21노선(판교권·3103 정류장 공유 9, 기록된 사례 4, 저녁 통과 상위 8), 노선별 핵심 정류장 도착 API. 0025 상태 "일부 대체됨". F025·F026 설명·단계 수정.
- 위치 7,920/일, 도착 5,760/일. 남은 것: F025 3단계 호출(사용자 승인), 서울 정류장 도착 응답 확인, F013 결과 뒤 4단계.

## 2026-12-13 — F013 분석·한도 시험 예약, F025 후보 21노선(1·2단계)
- F013: 정답·예측은 위치 API만 씀. 12-10·12-11 정답 7·7편이 도착 제외에도 같고, 위치 2분 간격이면 6·6편. 한도 10,000이면 추가 21노선. PC·VM 키가 다름(해시 비교, 포털 확인 필요). 실호출 한도 시험은 사용자 승인으로 22:40 VM에서(최대 720건).
- F025: silver 평일 저녁으로 비슷한 노선 15(성남권 경유 ≥ 90%·성남권 만석률 2~25%·편 ≤ 25/일, 3103 거리순) + 위험 노선 6(위험 칸 ≥ 25·만석률 ≥ 25%). 하루 위치 7,920건(79%), 저녁 만석 편 약 97/일. findings "F025 다노선 후보".
- 남은 것: F025 3단계(노선마다 위치 API 1회, 21건, 사용자 승인 필요), 4단계(F013 결과 뒤).

## 2026-12-13 — F034 Grafana 전 구간 대시보드 추가(사용자 승인)
- Grafana·Cloud Monitoring 대시보드·Looker Studio·Datadog·Prometheus·Metabase 비교 뒤 Grafana(Cloud Run 직접 운영) 선택. 이유: 운영 지표와 BigQuery 품질 수치를 한 화면에 모을 수 있는 유일한 후보. 알림은 Cloud Monitoring 유지. 순서는 F029 뒤(서빙·배치·품질 수치가 먼저 있어야 함).

## 2026-12-13 — F032 알림(이메일)·예산, 결정 0026 보강 O1·O2(F032 통과는 앱 채널 뒤)
- F032: `infra/alerting.tf` 로그 기반 지표 3, 정책 8(P1 4: 로그 20분 없음·재시도 뒤 실패 5분 5건·4xx·결과 코드·OOM / P2 4: 재시작·발행 실패·보관 지연·실패 메시지), 이메일 채널, 월 예산 140,000원(크레딧 제외, 50·90·100%·예측 100%). 주소·결제 계정은 Git 제외 `terraform.tfvars`. 대응 절차 `docs/runbook.md`. 시험: 09:28:45 UTC 시험 로그 → 09:29 메일 도착(사용자 확인). 첫 시험은 정책 생성 89초 뒤라 미도착(#128). 남은 것: 모바일 앱 채널(사용자 앱 로그인 뒤), 해결 알림 확인.
- O1: 수집기 로그에 service·version(collect.py 해시)·run_id, request·retry에 requested_at. 진행 표시줄은 터미널에서만. 이벤트 사전 `docs/log-events.md`. 시험 17 OK. VM 배포는 F031과 함께 22:30.
- O2: `_Default` 로그 버킷 Log Analytics, 연결 데이터셋 `transportacle_logs`. BigQuery REST로 `_AllLogs`의 collector_json 집계 조회 동작(업그레이드 이후 줄만 보이는 것으로 보임, 미확인).
- O3: F010 단계에 매일 자동 대조 추가. 결정 0026에 보강 절과 Grafana 전 구간 감시 방향 기록.

## 2026-12-13 — F031 실패 처리 규칙(VM 배포는 22:00 뒤, 통과는 배포 확인 뒤)
- 한 일: `collector/collect.py` — 실패 분류 `classify`(retry 시간 초과·연결·5xx / client 4xx / result_code), 두 API 첫 요청 뒤 남은 시간(50초 예산) 안에서만 재시도 최대 2회(백오프 2·4초, 재시도 제한 8초), 최종 응답만 requested_at 순 기록(재시도 시 `attempts`), 요청 로그에 kind·attempts. Pub/Sub 발행 실패는 `data/pubsub_pending.jsonl`에 보류, 다음 성공 때 100건씩 재발행. `infra/storage_archive.tf` — 실패 메시지 전용 토픽 `bus-raw-dead`(5회), 보관 구독 `bus-raw-dead-hold`.
- 근거: 12-11 17:12~17:14 시간 초과 6건(각 약 20초, 연속 3분).
- 검증: `tests/test_collect.py` 가짜 서버 5개 시험(5xx·시간 초과 2회 재시도 뒤 공백, 재시도 복구, 4xx·결과 코드 재시도 없음, 예산 소진 시 재시도 없음, 발행 보류 4건 → 재발행 후 보류 파일 삭제) 포함 17 OK. 실제 API --once 키 목록 변경 없음. Terraform 4 추가 1 수정(보관 구독 제자리), plan No changes, 구독 ACTIVE.
- 남은 것: 22:00 뒤 VM 배포·재시작, 다음 수집일 그날 360줄·재시작 0 → passes.

## 2026-12-13 — F022 구독 파일 입력(통과는 22:22 대조 뒤)
- 한 일: `predict_daily.py --source pubsub`(보관 구독 파일 rsync → `raw/pubsub_bus_raw` → requested_at 날짜별 모음 `raw/live_pubsub`, 재전달로 글자까지 같은 줄은 하나), `live_label.py --source pubsub`. 기본값은 rsync 유지(F021 통과·rsync 타이머 끄기 때 pubsub로 바꿈).
- 중간 대조(17:33): 12-13 16:00~17:25 구독 모음 172줄 = VM 원본 172줄, 순서까지 같음. 구독 입력으로 예측·정답 끝까지 실행됨. unittest 12 OK.
- 남은 것: 22:22 rsync·구독 두 입력으로 12-13 prediction_m2·live_label 같음 확인(`data/lake/work/f022`) → passes.

## 2026-12-13 — F030 Ops Agent 로그 수집(통과는 22:00 뒤)
- 한 일: `infra/logging.tf`(수집기 SA logWriter·metricWriter, 보관 버킷 `transportacle-logs`, 싱크 `vm-logs-to-gcs`) apply. VM에 Ops Agent 2.74.0 설치, 설정 `infra/vm/ops-agent-config.yaml`(수집기 JSON 파일 + journald).
- 검증: 메모리 판정선 안(사용 536.5/868.1 MiB, Agent 약 210 MiB, findings). Cloud Logging `collector_json`에 시험 줄 45초 안 검색, 심각도 파싱됨. plan No changes.
- 남은 것: 22:05 대조에서 그날 위치 360줄·수집기 재시작 0·OOM 0·GCS 보관 파일 생성 확인 → passes.

## 2026-12-13 — 결정 0026 로그·실패 처리·알림, F030~F033 추가(사용자 승인 L1+N1)
- 운영 점검: GCP 알림 정책·채널 0, VM 로그 Cloud Logging 미수집, 수집기 재시도 없음·결과 코드 오류 미감지·발행 실패 시 버림. 12-11 원본 200 아님 6건을 아무도 몰랐다.
- 추가: F030 Ops Agent 로그 수집·GCS 보관, F031 실패 처리 규칙, F032 알림(모바일 앱 푸시+이메일)·예산, F033 일일 AI 요약. 순서: F022 → F030 → F031 → F032 → F013 … F010 → F033.

## 2026-12-13 — 결정 0025, 기능 목록 다노선 확장 반영(사용자 승인)
- F025 노선 고르기, F026 다노선 수집, F027 다노선 정답·예측, F028 공통+3103 축소 보정, F029 정확도 모니터링 추가. F014를 다노선·0025 판정 표 기준으로 수정. 순서: F020·F021·F022 → F013 → F025 → F026 → F008 → F023 → F027 → F010 → F028 → F014 → F029 → F011 …

## 2026-12-13 — F021 구독 생성(대조 대기), F009 서빙 입력 경량화
- F021: `infra/storage_archive.tf`(Pub/Sub 서비스 에이전트 objectCreator·legacyBucketReader, 구독 `bus-raw-archive` → `gs://transportacle-raw-1/pubsub/bus-raw/YYYY-MM-DD/`(UTC), 300초·10MB 단위) apply "3 added", 상태 ACTIVE. 오늘 16:00 수집분이 병행 첫날. 22:00 뒤 줄 수 대조 전엔 passes false. rsync 타이머는 그대로.
- F009: `models/build_stop_map.py`로 `gold/serving/stop_map.json` 생성, `Bundle`은 그것과 te 목표 정류장 행만 읽음. 적재 최대 3,100→약 490 MB, 25→0.8초. 12-10·12-11 prediction_m2 전후 최대 차 0.0, m2·silver 해시 21개 같음, unittest 12 OK. findings 12-13 절.
- 다음: 22:00 뒤 F020·F021 대조. 그 뒤 F022.

## 2026-12-13 — 프로젝트 정리 (사용자 승인 A1·A2·B)
- 삭제(Git 밖): `data/lake/work/features.duckdb.tmp` 80G(12-07 중단된 DuckDB 임시), `features.duckdb`+`.wal` 24G, `baseline.duckdb` 14G, 빈 폴더 2개, `.tmp/`, `catboost_info/`. data 147G → 30G. 두 DuckDB는 `features.py`·`baseline.py`가 `CREATE OR REPLACE`로 다시 만든다.
- 이동: `TASKS.md`·`HANDOFF.md` → `docs/archive/`. 에이전트 구조 결정 7개(0009·0010·0012·0014·0015·0016·0019)·설계 7개(0001·0003~0006·0010·0013-agent)·`claude-code-ops.md`·`skill-candidates.md`·`dist/claude-general` → `docs/archive/agent/`. 지난 기록(troubleshooting·findings·progress·옛 설계) 안의 옛 경로는 고치지 않았다.
- 수정: `CLAUDE.md` 12.4KB → 6.1KB(에이전트 경위·TASKS 안내 제거, GCP·VM 접속 추가). `SPEC.md` TASKS 경로, 스킬 3개(analyze-step·check-collection·run-experiment)의 TASKS·result-verifier 줄.
- 검증: unittest 12 OK. 다음 기능은 F020 대조(12-13 22:00 뒤) 그다음 F021.

## 2026-12-13 — F020 Pub/Sub 발행 (진행 중, 당일 대조 대기)
- 한 일: `infra/pubsub.tf`(API 사용, 토픽 `bus-raw` 보존 7일, 수집기 SA 발행 권한) apply "3 added". `collector/collect.py`에 `make_pubsub_publisher`(REST, 토큰은 GOOGLE_OAUTH_ACCESS_TOKEN 또는 메타데이터 서버, 실패해도 예외 없이 로그 `pubsub_publish_failed`, 창 끝에 `pubsub_counts`). VM 배포 14:05:40 KST: collect.py 교체(이전본 `collect.py.bak-20261213`), `/etc/systemd/system/collector.service.d/pubsub.conf`(저장소 `infra/vm/collector-pubsub.conf`), 재시작 active.
- 검증: PC `--once` → 임시 구독에서 location·arrival 2건 받음, published 2. 엔드포인트 127.0.0.1:9로 막고 `--once` → 로컬 2줄, failed 2, exit 0. VM `--once`(메타데이터 토큰) published 2, 구독에서 2건 받음. unittest 12 OK. plan No changes. 린트는 ruff 설치 실패(#123).
- 남은 것: 단계 4 — 12-13 22:00 뒤 VM 로그 `pubsub_counts`의 published 합 = `data/raw/2026-12-13.jsonl` 줄 수, failed 0 확인. 그 전엔 passes false.

## 2026-12-13 — F019 Terraform으로 기존 자원 관리
- 한 일: Terraform 1.x 설치(winget). 상태 버킷 `gs://transportacle-tfstate`(us-central1, 버전 관리, 공개 차단)를 gcloud로 만들고 `infra/`(versions·variables·main·imports.tf)에서 GCS 백엔드로 씀. VM `collector`와 버킷 `transportacle-raw-1`을 import 블록으로 가져옴. 인증은 `GOOGLE_OAUTH_ACCESS_TOKEN=$(gcloud auth print-access-token)`(ADC 없음).
- 검증: `terraform init` GCS 백엔드 성공. import 적용 "2 imported, 0 added, 0 changed, 0 destroyed", 뒤 `plan -detailed-exitcode` "No changes" exit 0. VM RUNNING·e2-micro 그대로. 커밋 파일에 ssh 키·이메일·상태 파일 없음(grep 0건, .gitignore에 tfstate·tfvars·.terraform).
- 다음 세션이 알아야 할 것: terraform.exe는 PATH 갱신 전이라 `$LOCALAPPDATA/Microsoft/WinGet/Packages/Hashicorp.Terraform_*/terraform.exe`로 부른다(새 셸에선 `terraform`). VM metadata(ssh-keys)와 부트 이미지는 ignore_changes. 다음 기능은 F020.

## 2026-12-13 — 구조 변경: 역할별 분리(결정 0024), F008 측정 1~5
- 한 일: 사용자 승인으로 F008 절차 1~5를 `gcloud compute ssh`로 실행(e2-micro는 상한 435 MiB에서 exit 137, 판정선 초과). 사용자 지적("역할별로 분리해")으로 6단계(수집기 사양 상향)를 멈추고 결정 0024(수집 e2-micro·Pub/Sub 전달·GCS 구독 보관·서빙 VM→Cloud Run·Cloud Run Job 배치·Terraform)를 승인받아 작성. 0021은 결정 1~3만 대체.
- 기능 목록(사용자 승인): F019 Terraform, F020 Pub/Sub 발행, F021 GCS 구독 보관, F022 구독 파일 읽기, F023 서빙 구독 소비·복구, F024 Cloud Run 이전 추가. F008(서빙 VM 측정), F010(Cloud Run Job), F013(운영 한도), F015(서빙 VM API), F017(역할별 비용) 수정. 순서: F019→F020→F021→F022→F008→F023→F009→…
- 다음 세션이 알아야 할 것: 다음 기능은 F019. 수집기 VM에 측정용 `~/serve`(3.0G)와 버킷 `tmp/s3a1`이 남아 있다(F008 뒤 정리). `CLAUDE.md` 한도 문구는 고쳤으나 다른 세션 미커밋 변경과 섞여 커밋하지 않았다.

## 2026-12-13 — F007 원본 중복·간격 이상 검출
- 한 일: `trip_logic.drop_duplicate_polls(lines)`: 같은 api·같은 요청 분의 두 번째 이후 줄을 빼고, 연속 요청 간격 30초 미만·120초 초과를 간격 이상으로 센다. `predict_daily.process`와 `live_label.process`가 읽은 줄에 적용하고 summary.json에 "원본 품질"로 남긴다. 원본 파일은 그대로.
- 검증: 12-10 원본 802줄, 검출 위치 41·도착 41, 남김 720 = 802 − 82. 21:59 남은 줄 위치·도착 각 1. 16:00~21:58 간격 이상 0. 12-11 검출 0. 원본 SHA-256 전후 같음(`sha256sum -c`). prediction_m2 12-10 행 1701→1537(확률 행 168 그대로), live_label 상태별 편 수 전후 같음. unittest 12 OK.
- 다음 세션이 알아야 할 것: live_label 정답 붙은 편은 12-10·12-11 각 5(F006으로 회차점 시작 편이 예측을 잃어 6→5). 다음 기능은 F008(VM 측정, 사용자 실행 필요).

## 2026-12-13 — F006 회차점 편 시작 제외
- 한 일: `trip_logic.FRONT_MAX_SEQ = 9`, `is_front_start(first_seq)` 추가. `serve_predict.Trip.first_seq`를 두고 처음 관측 순번이 9 이하일 때만 편 시작을 잡는다. 근거는 `docs/findings.md` 12-13 절.
- 검증: 12-10·12-11 회차점 시작 편 2→0(216001150:1, 216001149:1 = #81 사례). 그 밖의 편 시작 16편 시각 전후 동일, 편 키 불일치 0. prediction_m2 확률 행 175→168, 150→137. unittest 12 OK.
- 다음 세션이 알아야 할 것: 다음 기능은 F007. gold/prediction_m2 12-10·12-11은 이 규칙으로 다시 만들었다(`--no-weather`, 12-11 날씨 결측은 전과 같음).

## 2026-12-13 — F005 편 분할 규칙 한 곳으로
- 한 일: `pipeline/trip_logic.py`에 `is_new_trip(prev_seq, seq)`를 두고 `step`과 `models/serve_predict.py`의 `Replay.feed`가 이것을 쓴다. serve_predict는 `NEW_TRIP_DROP`을 더 가져오지 않는다.
- 검증: `NEW_TRIP_DROP` 정의는 trip_logic 13행 한 곳. 12-10·12-11 원본 관측별 편 번호 serve 대 trip_logic 1,701·1,548건 불일치 0(편 10·11). `predict_daily.py --no-pull --no-weather --redo`로 다시 만든 prediction_m2 편 키 21개 전후 불일치 0, 행 수·p_cal 합도 같음. unittest 12 OK.
- 다음 세션이 알아야 할 것: 다음 기능은 F006. 린트는 uvx ruff 설치 실패(os error 32)로 여전히 못 돌림.

## 2026-12-13 — incremental-build 도입
- 한 일: 기존 프로젝트에 도입. `SPEC.md`(목표·고정 제약은 개인정보·약관 데이터 비공개 하나), `feature_list.json` 18개(통과 4, 깨짐 3, 남음 11), `init.ps1`, `CLAUDE.md` 개발 방식 절. `TASKS.md`는 보관 문서로 표시.
- 도입 시점 현황:
  - 동작: 편 판단 시험 12개 OK. gold/prediction_m2 12-10 1,701행·12-11 1,548행, gold/live_label 정답 편 7·7. `live_lookup.py` 12-11 18:30 실행 종료 코드 0, 편 5·확률 편 1, `--json` counts.trips 5 일치.
  - 깨짐: 편 분할 규칙 두 벌(F005), 회차점 편 시작(F006), 원본 중복이 파생 표에 섞임(F007). 서빙 날씨 항상 결측(F011).
  - 진행 중: F008 VM 측정은 사용자 실행 대기(절차 설계 0012). F009 설계 0012 승인.
  - 수동: 예측·정답은 PC에서 사람이 실행(12-10·12-11만 처리).
- 검증: `powershell -ExecutionPolicy Bypass -File init.ps1` → 시험 12 OK, exit 0. 린트는 uvx ruff 설치 실패(os error 32, troubleshooting #123)로 경고만.
- 다음 세션이 알아야 할 것: 다음 기능은 F005. `CLAUDE.md`·`TASKS.md`·`docs/troubleshooting.md`에는 이 도입 전부터 다른 세션의 미커밋 변경(에이전트 구조 철거 등)이 섞여 있다.
