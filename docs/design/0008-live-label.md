# 0008. 실시간 정답 기록(S-4): 화랑공원 도착 전 마지막 승차 정류장 빈자리로 편별 정답
- 작업: TASKS S-4(묶음 0) / 상태: 초안
- 사용자 결정(12-11, orchestrator 전달): 실행은 PC, 스케줄러 없음. 외부 API·`.env`를 쓰지 않는다(원본은 `predict_daily.py`가 이미 받은 `data/lake/raw/live_vm/`만 읽음).
- 결정 문서: `docs/decisions/0017-live-label-definition.md`(정답 정의, 되돌리기 어려움: S-5 판정의 기준).

## 완료 기준 (TASKS에서 그대로)
- 정답이 붙은 편 수를 날짜별로 적는다. 판정 가능 기준은 편 수 ≥ 10(5-3a-3 기존 기준). 탑승 기록 10회 이상(1-6b).

### 완료 기준 해석 (쟁점, 승인 필요)
- "정답이 붙은 편" = 그날 `status = '정답'`인 편 가운데 S-2 기록(`prediction_m2`)에 `status = '예측'` 행이 1건 이상 있는 편(`trip_key` 기준 서로 다른 수). 정답만 있고 예측이 없는 편은 S-5에 쓸 수 없으므로 세지 않는다(따로 `정답 편 수`로 적음).
- "편 수 ≥ 10"은 **누적**(처리한 모든 날짜 합)으로 본다. 이 수를 채우는 일은 S-1 완료 기준("S-4 정답 편 수가 10 이상이 될 때까지 수집")이다. S-4 구현의 완료는 명령이 12-10·12-11에서 날짜별 수를 내고 아래 시험을 통과하는 것으로 하고, 누적 10 도달 여부는 매 실행 출력과 `summary.json`의 `판정 가능`으로 보인다.
- "탑승 기록 10회 이상(1-6b)"은 사용자가 쌓는 것이다. S-4 구현은 건드리지 않고 시험 방법에 세는 명령만 둔다. 현재 `data/personal/boarding_log.csv` 2줄(Grep 줄 수, 머리줄 포함 추정) → 미충족.

## 기존 사례·결정
| 문서·자료 | 내용 | 관계 |
|---|---|---|
| 결정 0006:15 | 못 탈 확률 = "정류장에 왔을 때 빈자리(직전까지의 마지막 카드 태그 값)가 1석 이하" | 정답 정의의 원본. 따른다 |
| `models/features.py:51,65,68` | `seat_before = last_value(remain_seat_after IGNORE NULLS) OVER (trip ORDER BY stop_index ROWS ... 1 PRECEDING)`, `y = seat_before <= 1`, 목표 정류장 행(도착 시각)이 있는 편만 | 학습 라벨. **목표 정류장 자신의 값은 쓰지 않는다**(탄 뒤 값이므로) |
| 설계 0002 "라벨 규칙", `serve_predict.label_of`(274~281행) | 실시간: 목표 정류장(206000544)을 관측한 편만, 목표 앞 stop_index 중 마지막 정류장의 "머문 동안 마지막 `remainSeatCnt`" ≤ 1 | 이미 승인된 실시간 라벨. 이 설계가 그대로 쓰고 공백·승차 정류장 조건만 더한다 |
| findings 3-3(173~180행) | 실시간 빈자리는 승차 구간 31~34에서 줄기만 함, 정류장에 머무는 동안에도 바뀜(77회), 정류장 순번에서 머문 동안 마지막 값 = 과거 `remain_seat_after`와 맞춤 | 34에 있을 때 값은 34 승차가 이미 반영된 값일 수 있다는 근거 |
| TASKS S-4 목표 | "해당 버스가 화랑공원(staOrder 34)에 있을 때의 `remainSeatCnt`를 정답으로" | **충돌**: 학습 라벨(34 앞 값)과 다르다. 아래 선택 1, 쟁점 1 |
| TASKS S-4 범위 | 실시간 기록을 `stop_visit`(`live_poll`) 표준 행으로 바꿔 예측과 맞춘다(1-8a) | **범위 축소 제안**(쟁점 2). 대안 (2) 참조 |
| 결정 0005 | silver `stop_visit`은 과거·실시간 같은 열, 실시간은 `stop_passed`로 만든다 | 이번에는 silver 실시간 행을 만들지 않는다(1-8 "진행" 그대로). 0005와 어긋나지 않음(아직 안 한 것) |
| 설계 0007 선택 9, S-2 결과 | 짝 키 `trip_key = YYYY-MM-DD:veh:trip_no` + `target_stop_id`. `trip_no`는 `responses()` → `Replay` 순서이며 `trip_logic.replay()`와 12-10·12-11 불일치 0 | 같은 `responses()`·`Replay`를 쓰면 번호가 구조적으로 같다 |
| `pipeline/trip_logic.py:10-11,118-138` | `LOST_AFTER_MS` 5분, `MAX_POLL_GAP_MS` 2분, `mark_collector_gaps(events, poll_ms)` | 공백 판정은 이 함수와 상수를 그대로 쓴다(TASKS "로컬은 mark_collector_gaps") |
| `db/002_trip_event.sql:21-35` | 뷰는 `raw_response`의 모든 위치 요청 시각을 폴링으로 본다 | 차이: 이 설계는 **상태 200·본문 있음** 위치 줄만 폴링으로 본다(실패 응답은 관측이 아니다. #74 3분 URLError가 공백으로 잡히게). 남은 위험에 적음 |
| troubleshooting #52 | silver에 stationSeq 15, 18~22, 24, 25, 35, 36, 38~41 없음 | 31~34는 매핑됨. 35·36은 미매핑이라 "34 뒤 관측"은 stop_index가 아니라 `stationSeq`로 판정 |
| troubleshooting #73 | 12-10 21:59:01~22:00 위치·도착 약 41쌍 반복 호출(실제 API 응답) | 편당 1행 정답은 반복 응답이 있어도 행이 늘지 않는다. 예측 행 중복 제거는 S-4a(선택 6) |
| troubleshooting #74 | 12-11 17:12:40~17:14:40 실패 6건 | 그 구간에 걸친 편은 "수집 공백"으로 빠져야 한다(시험) |
| findings 165행 | 마지막 승차 정류장을 지난 뒤의 예측은 정답이 이미 정해진 경우 | S-4는 `before_at`을 남겨 S-5가 걸러낼 수 있게 한다. 거르는 판단은 S-5 |
| `models/predict_daily.py` `live_dates`·`pending`·`sha256` | 대상 날짜·건너뛰기 규칙 | import해서 같은 규칙으로 쓴다(그 파일은 바꾸지 않음) |
| 분야 점검표 | Brier·보정 표, `compare.FOLD_SQL`, `models/checks.py` | S-4는 평가하지 않는다. Brier·보정 표·날짜 묶음(`compare.FOLD_SQL` 한 규칙)은 S-5. `checks.py`(특징 표 검사)는 편 단위 정답 표에 맞지 않아 쓰지 않고, "뒤 정류장 값 미사용"만 같은 뜻의 시험으로 둔다 |

## 정답 규칙 (선택 1의 상세)
편 = 그날 `serve_predict.responses()` → `Replay`(설계 0002 입력 처리 규정 1~7)로 나뉜 편 하나. 편마다 관측 목록 `(t, stop_index 또는 None, stationSeq, remainSeatCnt)`을 시간순으로 남긴다.

- `target_first_at` = 목표 정류장(stationId 206000544, stop_index 25)을 처음 관측한 응답 시각.
- **앞 값**: `target_first_at`보다 이른 관측 가운데 stop_index < 25인 것에서, 가장 큰 stop_index의 마지막 관측. `seat_before` = 그 `remainSeatCnt`, `before_at` = 그 시각, `before_station_seq` = 그 `stationSeq`. (목표 미관측이면 편 전체 관측에서 같은 규칙)
- `remainSeatCnt`가 빈 관측은 건너뛴다(`label_of`·`features.py`의 `IGNORE NULLS`와 같음).
- `y = int(seat_before <= 1)`, `status = '정답'`일 때만.
- 34 자신의 값(`seat_target_first`, `seat_target_last`, `n_target`)은 **진단 열로만** 남기고 `y`에 쓰지 않는다. 35 이후 값은 쓰지 않는다(34 승차 뒤 값이고 35·36은 미매핑 #52). 33의 값은 앞 값 자체다(별도 보완 없음).

상태 판정(위에서부터 먼저 맞는 것):

| 순서 | 조건 | `status` | 경우 |
|---|---|---|---|
| 1 | 앞 값 없음 | `목표 앞 관측 없음` | 16:00 첫 응답 때 이미 34 뒤, 매핑 정류장 관측 0 |
| 2 | 목표 미관측, 편 최대 `stationSeq` > 34 | `목표 미관측(뒤 정류장 관측)` | 두 응답 사이에 34를 지남(60초 안 통과) 또는 무정차 통과. **만석 통과일 수 있음**(남은 위험) |
| 3 | 목표 미관측, 최대 `stationSeq` ≤ 34, 마지막 관측 ~ +5분에 수집 공백 | `목표 미도착(수집 공백·종료)` | 22:00 수집 종료, 수집 중단. `mark_collector_gaps`의 `lost` 판정 |
| 4 | 목표 미관측, 그 밖 | `목표 미도착(사라짐)` | 34 전에 운행 끝·차량 미보고 |
| 5 | `before_station_seq` < 31 | `승차 정류장 미관측` | 31~33 승차를 하나도 못 봄. 앞 값이 승차 전 값이라 정답이 될 수 없음 |
| 6 | `[before_at, target_first_at]`에 수집 공백(폴링 간격 > 2분) | `수집 공백` | `mark_collector_gaps`의 `reappeared` 판정(가상 이벤트 `event_ms = target_first_at`, `gap_ms = target_first_at − before_at`) |
| 7 | `target_first_at − before_at` ≥ 5분(`LOST_AFTER_MS`) | `사라짐(5분 이상 미관측)` | 수집은 됐는데 버스가 보고되지 않음 |
| 8 | 그 밖 | `정답` | |

- 예외(순서 6·7): 31~33에서 관측한 `seat_before`가 ≤ 1이면 공백·미관측이 있어도 `status='정답'`, `y=1`. 31~34 구간 빈자리는 줄기만 하므로(findings 176행) 34 도착 때도 ≤ 1로 확정된다.
- 34에서의 관측이 여러 번: 첫 관측만 기준 시각으로 쓰고 값은 쓰지 않는다. 34 관측 뒤 `stationSeq`가 1 줄어 33으로 다시 보고되는 경우(`Replay`는 위치 오차로 보고 같은 편 유지)도 `target_first_at` 이후 관측이라 앞 값에 들어가지 않는다. 이 점이 `label_of`(편 전체에서 마지막 값)와 다른 유일한 경우이므로 시험에서 차이 건수를 센다.
- 폴링 목록: 그날 원본의 `api = location`, `status = 200`, 본문 있는 줄의 `requested_at`(버스 0대 응답 포함). `mark_collector_gaps`와 상수는 그대로 쓴다.

### 도착 시점 빈자리를 60초 폴링으로 근사하는 방식
- 학습의 `seat_before`는 33(카드 태그가 없으면 더 앞) 승차가 끝난 뒤의 측정값이다. 실시간 앞 값은 "34 첫 관측 직전 응답에서 31~33에 있던 버스의 현재 빈자리"다.
- 오차 방향: 마지막 앞 응답 뒤 34 도착 전까지의 33 승차(최대 약 60초분)를 놓친다 → 실시간 `seat_before`가 참값 이상(낙관 쪽, y가 0으로 치우침). 34 첫 관측 값은 반대로 34 승차 일부가 섞여 비관 쪽이다. 두 값의 차(`seat_before − seat_target_first`)가 두 오차의 합의 상한이다.
- 보완하지 않는 이유: 34 첫 관측 값을 쓰면 예측 대상인 34 승차가 정답에 섞인다(정의 위반). 둘의 평균·보간은 근거 없는 상수다. 대신 12-10·12-11에서 차이 분포와 "두 값으로 y가 갈리는 편 수"를 재서 findings에 적고, 커지면 S-5에서 민감도(34 첫 값 기준 y)를 참고로 본다.
- `stationSeq`가 "정차 중 정류장"인지 "마지막으로 지난 정류장"인지는 미확인이다. 어느 쪽이든 34 첫 관측 전 마지막 응답이 34 도착에 가장 가까운 앞 값이라는 점은 같다.

## 대안 비교

### (1) 정답 값
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. 34 첫 관측 전 마지막 앞 값(31~33) ≤ 1 (설계 0002 라벨 + 공백·승차 정류장 조건)(선택)** | 학습 `seat_before`(결정 0006)와 같은 뜻. 이미 승인된 `label_of`와 같은 값 | 33 늦은 승차를 놓침(낙관 쪽) | 선택 |
| B. 34에 있을 때 값(첫 관측) ≤ 1 (TASKS 문구 그대로) | 관측이 직접적 | 34 승차가 섞인 "탄 뒤 값"이라 학습 정의와 다르고 비관 쪽. 34 무정차 편은 값 없음 | 정의 불일치. 진단 열로만 남김 |
| C. 34에 있을 때 마지막 값 | | 34 승차가 모두 반영된 값. 예측 대상 사건이 정답에 들어감 | 정의 위반 |
| D. 33 마지막 값과 34 첫 값의 보간 | 오차 상쇄 기대 | 근거 없는 가중치 | 버림 |

### (2) 정답을 만드는 단위와 위치
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. gold 편 단위 표 `live_label`(편당 1행)(선택)** | 완료 기준(편 수)에 바로 맞음. 예측 행과 `trip_key` 조인 한 번. 반복 응답(#73)에 행이 늘지 않음 | silver 실시간 행(1-8a)은 남음 | 선택 |
| B. silver `stop_visit` `live_poll` 행(편×정류장) 생성 뒤 학습과 같은 SQL로 라벨 | 학습 SQL을 그대로 씀. 결정 0005·1-8 완료 | `trip_key` 형식(0005 `route:date:veh:편`)이 S-2와 다름, 미매핑 정류장(#52), 도착·출발 보간 규칙을 새로 정해야 함. 같은 분할에 넣으면 특징 재계산 때 학습에 섞임(S-4 "학습 데이터 편입" 금지) | 완료 기준에 필요 없는 작업이 큼. 1-8a로 남김(쟁점 2) |
| C. S-2 `rows.parquet`에 `y` 열 추가 | 파일 하나 | 설계 0007이 정의 이중화를 막으려 `y`를 넣지 않기로 함. 12-11 등 이미 만든 기록을 다시 써야 하고 날씨 갱신으로 `p_raw`가 바뀜(#78) | 기존 결정과 충돌 |

### (3) 실행 방식
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. 별도 명령 `models/live_label.py`(선택)** | S-2 코드·산출물 그대로. 모델 적재 없음(몇 초 예상). 정답만 다시 만들기(`--redo`) 가능 | 사용자가 명령 2개 실행 | 선택 |
| B. `predict_daily.py` 끝에 붙임 | 명령 1개 | 이미 처리된 12-10·12-11은 summary가 있어 건너뛰므로 결국 별도 경로 필요. 승인된 S-2 코드 변경 | 버림. 필요하면 S-3 이후 한 줄 호출로 묶는다(이번 범위 밖) |
| C. `serve_predict.py`에 함수 추가 | 라벨 코드와 같은 파일 | 승인·검증된 예측 모듈 변경 | 버림. 새 파일에서 `Replay`를 상속해 쓴다 |

### (4) 공백 판정
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. `trip_logic.mark_collector_gaps`에 가상 `reappeared`·`lost` 이벤트를 넣어 판정(선택)** | TASKS가 지정한 함수·상수 그대로. DB 뷰와 같은 구간 규칙 | 가상 이벤트라는 우회 사용 | 선택 |
| B. 새 함수로 간격 직접 계산 | 읽기 쉬움 | 같은 규칙 두 벌 | 버림 |
| C. `trip_logic.replay()` 이벤트(`lost` + collector_gap)로 편 판정 | 기존 이벤트 그대로 | `lost`는 5분 이상 사라짐만 잡고, 33~34 사이 2~5분 수집 공백은 못 잡음 | 조건 부족 |

## 선택
1. 정답 = 위 "정답 규칙"(대안 (1)-A). 결정 0017.
2. 새 파일 `models/live_label.py`:
   - `LabelReplay(serve_predict.Replay)`: `_evaluate`를 `("정답 전용", None)`으로 바꿔 모델·ETA 없이 돌고, `feed`가 부모 처리 뒤 버스마다 해당 편에 관측 `(t, idx, stationSeq, remainSeatCnt)`을 덧붙인다. 번들 자리에는 `stop_map`만 있는 객체(`fr.stop_index_of`로 만든 3103 대응, `Bundle`과 같은 식)를 넘긴다. `serve_predict.py`는 바꾸지 않는다.
   - `label_day(lines, service_date) -> (DataFrame, dict)`: `responses()` → `LabelReplay` → 끝난 편 + 진행 중 편 전부 → 정답 규칙 → 편당 1행.
   - 공백: `trip_logic.mark_collector_gaps`(가상 이벤트), 상수 `LOST_AFTER_MS`, `MAX_POLL_GAP_MS` import.
   - 날짜: `predict_daily.live_dates()`로 `live_vm` 파일 목록, 대상은 `prediction_m2/service_date=D/summary.json`이 있고 `live_label/service_date=D/summary.json`이 없는 날짜(`--date`로 지정, `--redo`로 다시). 예측 기록이 없는 날짜는 "예측 기록 없음, 건너뜀"을 출력하고 넘어간다. 네트워크 호출 없음.
   - 쓰기: 임시 이름 → 이름 바꾸기, `summary.json`을 마지막에. `runlog.run("live_label")`로 감싸고 `runlog.save_result` 형식으로 요약.
   - 끝에 누적 표 출력: 날짜별 `정답 붙은 편 수`와 합계, `판정 가능(≥10)` 또는 `미달(n/10)`.
3. 출력(gold): `data/lake/gold/live_label/service_date=YYYY-MM-DD/labels.parquet`, `summary.json`.
4. S-5 조인(참고, S-5가 정함): `prediction_m2 rows (status='예측') JOIN live_label labels (status='정답') USING (trip_key, target_stop_id)`. 반복 응답 행 제거(S-4a)와 "정해진 뒤 예측"(`pred_at ≥ before_at`) 처리는 S-5·S-4a 몫.
5. 실행 순서(사용자 수동, 하루 1회): `uv run --group model models/predict_daily.py` → `uv run --group model models/live_label.py`.
6. S-4a와 범위 나누기: S-4는 원본·예측 행을 지우거나 고치지 않는다. 정답은 편당 1행이라 반복 응답이 행 수를 바꾸지 않고, 반복 응답도 실제 API 응답이므로 관측으로 그대로 쓴다. 반복 응답 검출·간격 이상 규칙·예측 행 제거는 S-4a. TASKS의 "S-4a는 S-4 짝짓기 전에 끝낸다"는 **S-5 조인(예측 행을 세는 곳) 전**으로 읽는다(쟁점 3). S-4의 편 수는 `trip_key` 서로 다른 수라 S-4a 결과에 영향받지 않음을 시험 "반복 응답 영향"으로 확인한다.

### `labels.parquet` 열 (편당 1행)
| 열 | 형 | 뜻 |
|---|---|---|
| `service_date` | date | 원본 파일 날짜(KST) |
| `veh`, `trip_no`, `trip_key` | int64, int32, string | S-2와 같은 편 키 `YYYY-MM-DD:veh:trip_no` |
| `target_stop_id`, `target_stop_index` | int64, int32 | 206000544, 25 |
| `status` | string | `정답` 또는 위 표의 제외 사유 |
| `y` | int8 null | `status='정답'`일 때만 `seat_before ≤ 1` |
| `seat_before`, `before_stop_index`, `before_station_seq` | int null | 앞 값과 그 위치(제외된 편도 있으면 채움, S-5 민감도용) |
| `before_at`, `target_first_at`, `target_last_at` | timestamptz null(UTC 저장) | 시각 |
| `gap_sec` | float64 null | `target_first_at − before_at` |
| `n_target`, `seat_target_first`, `seat_target_last` | int null | 34 관측 횟수와 값(진단, `y`에 안 씀) |
| `max_station_seq` | int32 | 편 최대 `stationSeq` |
| `has_prediction` | bool | S-2 기록에 같은 `trip_key`의 `status='예측'` 행이 있음 |

### `summary.json` (날짜별)
`raw_file`, `raw_sha256`, `prediction_summary`(경로), `폴링 수`, `수집 공백 구간`(시작·끝 목록), `편 수`, `상태별 편 수`, `정답 편 수`, `정답 붙은 편 수`(= `status='정답' AND has_prediction`), `y=1 편 수`, `제외 상태별 seat_before ≤ 1 편 수`(특히 `목표 미관측(뒤 정류장 관측)`: 만석 통과 편향 지표), `label_of 차이 편 수`, `예측 편 중 정답 없는 편 수`, `판정 가능`(누적 기준, 실행 시점).

## 근거
| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| 정답 정의 "직전까지의 마지막 카드 태그 값 ≤ 1" | 2026-12-05 | `docs/decisions/0006-baseline-evaluation.md` 15행 | 예(12-11 읽음) |
| 학습 `seat_before`·`y`·목표 행 조건 | 12-11 읽음 | `models/features.py` 49~68행 | 예 |
| 실시간 라벨 `label_of`, `Replay` 관측·편 분할 | 12-11 읽음 | `models/serve_predict.py` 101~222, 274~281행 | 예 |
| 공백 판정 함수·상수 | 12-11 읽음 | `pipeline/trip_logic.py` 10~11, 118~138행 | 예 |
| DB 뷰 공백 규칙(모든 위치 요청) | 12-11 읽음 | `db/002_trip_event.sql` 21~35행 | 예 |
| 실시간 빈자리 의미(승차 구간 감소, 머무는 동안 변함) | 2026-12-05 | `docs/findings.md` 173~180행 | 예 |
| 12-10 S-2 요약(버스 응답 401, 편 10, 확률 행 128) | 2026-12-11 | `data/lake/gold/prediction_m2/service_date=2026-12-10/summary.json` | 예 |
| 웹 자료 | - | 사용하지 않음(내부 정의 문제) | - |

## 바꿀 파일 (이 목록 밖은 구현하지 않는다. 5개이므로 CLAUDE.md 규칙에 따라 목록 승인 후 구현)
- `models/live_label.py`(새 파일): 선택 2의 `LabelReplay`, `label_day`, 하루 처리 명령(`--date`, `--redo`), 누적 출력.
- `catalog/datasets.yaml`: `live_label`(gold, `data/lake/gold/live_label/service_date=*/labels.parquet`, 키 `trip_key`, 입력 `live_raw_vm`·`prediction_m2`, 생성 `uv run --group model models/live_label.py`) 항목 추가.
- `docs/data-catalog.md`: `uv run tools/build_catalog.py`로 다시 만듦.
- `docs/findings.md`: 12-10·12-11 결과 한 절(날짜별 상태별 편 수, 정답 편 수, 정답 붙은 편 수, 누적, `gap_sec` 중앙값·최댓값, `before_station_seq` 분포, `seat_before − seat_target_first` 분포와 y 갈림 편 수, `label_of` 차이 수, 제외 상태별 `seat_before ≤ 1` 편 수).
- `TASKS.md`는 implementer가 고치지 않는다(상태 갱신은 planner·orchestrator).
- 조건부: `docs/troubleshooting.md`(오류·불일치가 나면 한 줄).
- 바꾸지 않음(명시): `models/serve_predict.py`, `models/predict_daily.py`, `pipeline/trip_logic.py`, `data/raw/`·`data/lake/raw/live_vm/`, `prediction_m2/` 산출물.

## 시험 방법
DuckDB 조회 전 `SET TimeZone = 'UTC'`. `L = data/lake/gold/live_label`, `P = data/lake/gold/prediction_m2`.

| 완료 기준·항목 | 확인 방법 |
|---|---|
| 실행 | `uv run --group model models/live_label.py --date 2026-12-10 --date 2026-12-11` → 종료 코드 0, `logs/runs/`의 `live_label`이 `finished`. 실행 시간·최대 메모리 기록(미확인(구현 측정)). 네트워크 호출 없음(코드에 `gcloud`·`urllib`·`fetch_history` 호출 없음을 Grep으로 확인) |
| 날짜별 정답 붙은 편 수(완료 기준 1) | 두 날짜 `summary.json`의 `정답 붙은 편 수`가 SQL `SELECT count(DISTINCT l.trip_key) FROM L/service_date=D/labels.parquet l WHERE l.status='정답' AND l.trip_key IN (SELECT trip_key FROM P/service_date=D/rows.parquet WHERE status='예측')`와 같다. 값을 `docs/findings.md`에 날짜별로 적는다(값 미확인(구현 측정)) |
| 판정 가능 기준(완료 기준 2) | 명령 끝 누적 표의 합계와 `판정 가능` 표시가 두 날짜 합과 맞음. 10 미만이면 "미달(n/10)" — S-1 계속 |
| 탑승 기록(완료 기준 3, 사용자) | `(Get-Content data/personal/boarding_log.csv).Count - 1` ≥ 10. 현재 미충족(2줄) |
| 편당 1행·편 대응 | `SELECT trip_key, count(*) c FROM labels GROUP BY 1 HAVING c>1` = 0행. `P`의 서로 다른 `trip_key`가 모두 labels에 있음(누락 0). `trip_logic.replay()` 대응은 S-2 결과(12-10·12-11 편 키 불일치 0, TASKS S-2 상태)를 인용하고 다시 하지 않는다(같은 `responses()`·`Replay` 경로) |
| 상태·y 일관성 | `status='정답'` ⇔ `y IS NOT NULL`. 정답 행 모두 `y = (seat_before<=1)::INT`, `before_station_seq BETWEEN 31 AND 33`, `before_at < target_first_at`, `gap_sec < 300 또는 seat_before ≤ 1`. 위반 0 |
| 뒤 정류장 값 미사용(`checks.py`의 `rem_t*` 검사와 같은 뜻) | 정답 행 `before_stop_index < 25` 전부. `seat_before`가 `target_first_at` 이후 관측에서 온 행 0(아래 원본 대조로 확인) |
| 원본 대조(독립 확인) | 정답 편마다 DuckDB로 원본을 직접 읽어(`read_json('data/lake/raw/live_vm/D.jsonl')`, `body`를 JSON으로 풀어 `busLocationList` unnest, `vehId` = veh, `requested_at`이 `before_at − 3분 ~ target_first_at + 1분`) `(requested_at, stationSeq, stationId, remainSeatCnt)`를 출력하고, 34 첫 관측 직전 31~33 마지막 줄의 `remainSeatCnt` = `seat_before`인지 편마다 표시. 불일치 0 |
| `label_of`와 같음 | 같은 `LabelReplay` 편에 `serve_predict.label_of(trip)`을 불러 정답 행의 `y`와 비교. 차이 편 수를 summary·findings에 적고, 차이는 "34 뒤 33 재보고"로만 설명돼야 함 |
| 34 다수·미관측·사라짐 | 상태별 편 수 표(두 날짜). `목표 미관측(뒤 정류장 관측)` 편은 `max_station_seq`와 원본 대조로 1건 이상 확인(있으면). `n_target` 분포 |
| 수집 공백 | (실제) 12-11 17:11:40~17:15:40 KST(#74)에 `[before_at, target_first_at]`이 걸친 편은 모두 `수집 공백`(seat_before ≤ 1이면 `정답` y=1). 해당 편이 없으면 0건이라고 적는다. (재현) `python -c`로 12-10 원본 줄에서 seat_before > 1인 정답 편 1개의 `before_at` 다음 3분 위치 줄을 뺀 목록을 `label_day`에 넣으면 그 편이 `수집 공백`이 되고 다른 편 상태는 같음 |
| 수집 종료 | 21:55 이후 34 전에 있던 편은 `목표 미도착(수집 공백·종료)`. 원본 마지막 위치 응답 시각과 함께 적는다 |
| 반복 응답 영향(S-4a 경계) | 12-10 원본에서 21:59:02~22:00:59 위치 줄을 뺀 목록으로 `label_day`를 다시 돌려 `정답 붙은 편 수`·상태별 수 비교. 차이 편이 있으면 그 편의 시각이 그 구간인지 적는다 |
| 근사 오차 측정 | 정답 편의 `seat_before − seat_target_first` 분포(최소·중앙·최대), `y`와 `(seat_target_first<=1)`이 다른 편 수, `gap_sec` 중앙값·최댓값, `before_station_seq`별 편 수 → findings |
| 건너뛰기 | `--date` 없이 다시 실행 → 두 날짜 "건너뜀", `labels.parquet`·`summary.json` SHA-256 전후 같음(미확인(구현 측정), `Get-FileHash`) |
| S-2 산출물 불변 | 실행 전후 `P/service_date=2026-12-1{0,1}/rows.parquet` SHA-256 같음(미확인(구현 측정)) |
| 린트·기존 시험 | `uvx ruff check models/live_label.py` 0건. `python -m unittest tests.test_trip_logic` 마지막 줄 `OK` |

## 남은 위험·미확인
- **만석 통과 편이 정답에서 빠질 수 있다**: 34를 서지 않고 지나간 편(TASKS 기획의 "만석 통과")은 34가 관측되지 않으면 `목표 미관측(뒤 정류장 관측)`으로 빠진다. 이런 편은 y=1일 가능성이 높아 정답 표본이 y=0 쪽으로 치우칠 수 있다. 학습 쪽도 목표 정류장 행이 있어야 라벨이 생기는데, 무정차 편에 운행기록 34 행이 있는지는 미확인. 이 상태 편의 `seat_before`는 남기므로 S-5가 민감도로 볼 수 있다. 상태별 수를 매일 적어 크기를 본다.
- **33 늦은 승차 누락(낙관 쪽 오차)**: 크기 미확인. 시험의 근사 오차 측정으로 처음 값을 낸다.
- **`stationSeq`의 뜻(정차 중인지, 지난 정류장인지)** 미확인.
- **폴링 목록 정의 차이**: DB 뷰(`trip_event_checked`)는 실패 응답도 폴링으로 센다. 이 설계는 상태 200 응답만 센다. 서버 경로로 옮기면 뷰를 맞춰야 한다(이번 범위 밖).
- **표본 수**: 12-10 S-2 편 수 10(확률 행 128). 12-04 비율(10편 중 정답 1편)이면 정답 붙은 편 10에 수십 일이 걸릴 수 있다(미확인, 12-10·12-11 결과로 처음 잰다).
- **silver 실시간 행(1-8a) 미구현**: 결정 0005의 실시간 `stop_visit`은 계속 남는다(1-8 "진행").
- **"정해진 뒤 예측"**: `pred_at ≥ before_at` 예측 행은 정답을 이미 아는 상태라 S-5에서 빼야 할 수 있다(findings 165행). S-4는 `before_at`만 남긴다.
- **`trip_no` 안정성**: S-2와 같은 코드 경로라 구조적으로 같지만 `trip_logic.replay()` 대응은 S-2의 12-10·12-11 결과만 근거다.
- **`Replay` 상속 의존**: `serve_predict.Replay.feed`의 내부(번들의 `stop_map`만 씀, `every=False`일 때 `_evaluate` 호출)에 기대어 있다. `serve_predict.py`가 바뀌면 이 시험을 다시 돌린다.

## 쟁점 (사용자 승인 필요)
1. **정답 값**: TASKS 문구 "34에 있을 때의 `remainSeatCnt`" 대신 학습 정의(결정 0006, 34 도착 전 마지막 값)를 쓴다. 34 값은 진단 열로만 남긴다.
2. **범위 축소**: TASKS 범위의 "`stop_visit`(`live_poll`) 표준 행 변환(1-8a)"은 이번에 하지 않고 gold 편 단위 표로 대신한다. 1-8은 "진행" 그대로.
3. **S-4a 순서**: "S-4 짝짓기 전에 끝낸다"를 "S-5 조인 전"으로 읽어 S-4 구현을 S-4a와 병행한다.
4. **추가 제외 조건**: `승차 정류장 미관측`(앞 값이 30 이하), 33~34 사이 수집 공백, 5분 이상 미관측(뒤 두 조건은 `seat_before ≤ 1`이면 예외로 정답). 설계 0002 라벨 규칙에 없던 조건이다.
5. **완료 기준 해석**: "정답 붙은 편" = 정답 + 예측 행 있는 편, 누적 10은 S-1 조건, 탑승 기록은 사용자 몫.
