# 0009. ETA 칸 대체 조회 (S-2a)
- 작업: TASKS 묶음 0 S-2a / 상태: 초안
- 결정 문서: `docs/decisions/0018-eta-fallback-rule.md`(초안). 결정 0011은 바꾸지 않는다(0011은 ETA 조회 규칙을 정하지 않았고, 조회 규칙은 설계 0002 (5)·제외 사유 목록에 있다).

## 완료 기준 (TASKS에서 그대로)
1. 변경 전 12-10·12-11 `rows.parquet`의 SHA-256을 기록하고, 재실행 뒤 대체 표시가 없는 행의 확률 열 값이 전후 같다(수치 허용오차 1e-9, 5-3a-4와 같음). 행 키 집합도 같다.
2. 날짜별 요약에 대체 행 수와 대체 행 비율(대체 행 수 ÷ 확률 행 수)이 있다. 두 날짜 각각 값을 적는다.
3. 편 216001150:1·216001150:2·216001149:1·216001149:2의 "ETA 키 없음" 사유 행이 대체되거나, 남는 행은 사유 이름과 행 수로 적힌다. 학습 표에 행 자체가 없는 정류장(idx 0, 설계 0002에서 정상으로 기록)은 대체 불가로 남고 그 수를 적는다.
4. 두 날짜 전체의 "ETA 키 없음" 행 수를 변경 전후로 적는다.
5. 설계 문서에 학습 ETA 정의(목표 도착 편만, 10분 칸 KST, 분 중앙값, 표본 기준 없음)와 대체 규칙의 차이를 항목별로 적는다. 각 항목에 학습 값과 서빙 값이 모두 있다.
6. 최소 표본 기준 값과 근거가 설계 문서에 있고, 기준 미달로 대체된 칸 수를 적는다.
7. 예측 기록에서 대체 행만 따로 셀 수 있다. 대체 행 수 합이 날짜별 요약 값과 같다.
8. `data/lake/gold/model/m2/`와 `eta.parquet`의 SHA-256이 작업 전후 같다.
9. S-2 기준 유지: 확률 0~1, 편당 1행, 예외 로그 0건, 응답 수 = 기록 응답 수.
10. `live_label` 재실행 뒤 12-10·12-11 정답+예측 행 편 수를 `docs/findings.md`에 변경 전(4·4)과 함께 적는다.

## 기존 사례·결정
| 문서·코드 | 내용 | 관계 |
|---|---|---|
| `models/features.py:72-83` `build_eta` | 목표(stop_index 25) 도착 편만, idx < 25이고 목표 도착 전 방문만, 칸 = 도착 시각 KST 10분(`fr.slot_sql`), 값 = 분 중앙값, `n = count(*)`. 최소 표본 기준 없음 | 표는 그대로 쓴다(재생성 금지). 대체는 이 표에서만 파생 |
| `models/serve_predict.py:59-60` | `Bundle.eta = {(stop_index, slot): eta_min}`. n은 읽지 않음 | n도 읽도록 바꾼다 |
| `models/serve_predict.py:216-221` `_evaluate` | 키 = (현재 정류장 idx, 응답 시각 `slot_of(t)`). 없으면 "ETA 키 없음", 45 초과면 "ETA 45분 초과", 아니면 `lead = max(MIN_ETA=5, eta)`로 특징 | 조회만 바꾸고 45분 판정·5분 하한은 그대로 |
| `models/serve_predict.py:347-349` `RECORD_COLUMNS`, 352-418 `record()` | 기록 열 21개, 요약 키 | 열 3개·요약 키 추가 |
| `models/live_label.py:43-58` | `LabelReplay`가 `_evaluate`를 덮어써 2-튜플 `("정답 전용", None)`을 돌려줌. 번들은 정류장 매핑만(`_StopMapOnly`, ETA 없음) | `_evaluate`의 반환 형식(2-튜플)을 바꾸지 않는다. live_label은 코드 변경 없음 |
| `models/live_label.py:239-240` | `has_prediction` = 그날 rows의 `status='예측'` trip_key | 대체 행으로 예측된 편도 `has_prediction`이 된다. 비대체만 센 값은 조회로 따로 적는다 |
| `models/calibrate.py:35-40`, `lead_time.py:30` | 학습 `lead_min` = LEADS {5,10,15,20,30,45} 중 하나, 실제 도착까지 남은 분. 학습은 `eta.parquet`을 쓰지 않는다 | 서빙만 ETA 표로 lead_min을 추정한다. 대체는 특징 정의(도착까지 남은 분)를 바꾸지 않고 추정값의 출처만 늘린다 |
| `models/predict_daily.py:156-164, 172-189` | `--redo`면 summary를 지우고 rows·summary를 제자리에 덮어씀. 이전 결과 보존 없음. 날씨 갱신은 `--no-weather`가 없으면 외부 호출 | 재실행 전 사본을 만든다(아래 재실행 절차). `--no-pull --no-weather`로 외부 호출 0 |
| 설계 0002 (5)·제외 사유 목록, 결정 0011 | lead_min = 평소 ETA 중앙값, "ETA 키 없음"·"ETA 45분 초과"는 제외 사유 | **충돌**: 조회 규칙을 바꾼다. 결정 0018로 기록, 0011·0002는 그대로(상태 불변) |
| 설계 0007 기록 행 열 | `status = "예측"`이면 확률 4개가 있고 아니면 null | 유지. 새 열 3개 추가 |
| 결정 0006, `feature_rules.py:17,85-87` | te 조회표는 칸이 얇으면 상위 평균(g)으로 축소(SMOOTH=10). 이 저장소의 "칸이 얇으면 넓은 단위로 물러남" 사례 | 같은 방향(칸 → 인접 칸 → 정류장)을 쓰되, 값 혼합(축소) 대신 단계 대체를 고른다(아래 비교) |
| findings 12-12 추가 조사 1·2, troubleshooting #81 | 칸 1,249/2,525(49.5%). n 최소 1, 10% 2, 25% 9, 중앙값 53, n≤3 칸 209(16.7%). 16:30~17:19 idx 21~25 원천 결측(304일 중 249일 0). 저녁 19:00~20:50 칸별 정류장 8~11/25. idx 0 행 0 | 대체 범위·표본 기준의 근거 |
| TASKS S-2b, #81 결함 1 | 회차점 시작 편(12-10 216001150:1, 12-11 216001149:1)의 start_min이 틀림 | 범위 밖. 대체로 이 편들이 확률 행을 얻을 수 있다(남은 위험) |
| 분야 점검표 | `models/checks.py` 자동 검사, Brier·보정 표, `compare.FOLD_SQL` | 자동 검사는 시험에 넣는다. S-2a는 평가하지 않는다. Brier·보정 표와 날짜 묶음(`compare.FOLD_SQL` 한 규칙)은 S-5에서 대체 포함·제외 두 표본에 쓴다 |

## 대안 비교

### (1) 대체 순서
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A. 대체 없음, "ETA 키 없음"을 예측 불가로 분리 | 코드 변경 최소, 학습 산출물과 완전 일치 | 16:30~17:19·저녁 편이 계속 예측 0. TASKS 목표(채우기)를 못 채움 | 목표 미달 |
| B. 인접 칸 ±10·±20·±30분만 | 시간대 특성 유지. 16:30~17:10 idx 21~24 20칸은 16:10(idx 21~24, n 76~102)·17:10(idx 21, n 53)·17:20(idx 21~24, n 79~191) 칸으로 모두 메워짐(16:20 칸은 idx 21·22에 없고 idx 23·24는 n=1이라 쓰이지 않음)(reviewer 실측) | 저녁 19:00~20:50 idx 1~24는 인접만으로 11칸이 남음(reviewer 실측) | 단독으로는 저녁 공백을 못 메움 |
| C. 정류장 전체 중앙값만 | 단순. idx 1~24 전부 채움 | 첨두·비첨두 차이를 버림. 칸 값이 있는 이웃이 있어도 쓰지 않음 | 시간대 정보 손실 |
| **D. B 다음 C(선택)** | 가까운 시간부터 쓰고, 없을 때만 정류장 값. 출처를 단계로 표시해 S-5에서 단계별로 뺄 수 있음 | 단계 3개. 정류장 값은 저녁 ETA와 다를 수 있음 | 선택 |
| E. 이웃 정류장 ETA + 정류장 간 소요로 추정 | 시간대·정류장 둘 다 반영 | 정류장 간 소요 표가 없음(새 산출물), 규칙 복잡 | 새 표 필요, 미래 대비 확장 |
| F. te처럼 칸 값과 정류장 값을 n으로 섞음(축소) | 표본 수에 비례해 연속적 | 표본 많은 칸의 값도 조금씩 바뀌어 비대체 행 확률이 바뀜(완료 기준 1 위반 위험) | 기준 1과 충돌 |

### (2) 최소 표본 기준(칸 n)
| 안 | 대체되는 칸 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|---|
| n ≥ 1(현행) | 0 | 기존 행 불변 | n=1 칸은 편 1개 값. 이상치 1편이 그대로 lead_min이 됨 | 얇은 칸 문제(findings) 미해결 |
| n ≥ 3 | n ≤ 2(10% 분위가 2이므로 10% 이상, 정확한 수 미확인) | 바뀌는 행 적음 | 중앙값이 이상치 1편까지만 견딤 | 아래 n≥5보다 약함 |
| **n ≥ 5(선택)** | n ≤ 4: 242/1,249칸(19.4%)(reviewer 실측, designer 재측정 못 함: 이 담당에 parquet 조회 도구 없음. 구현 때 시험 0으로 다시 셈) | 5개의 중앙값은 이상치 2편까지 견딤(중앙값 붕괴점: n개 중 ⌊(n−1)/2⌋). findings 제안값과 같음 | 기존 확률 행 일부가 대체로 바뀜(대체 표시로 분리) | 선택 |
| n ≥ 10 | 25% 이상(25% 분위 9) | 더 안정 | 기존 확률 행이 많이 바뀌고 저녁 칸 대부분이 대체로 넘어갈 수 있음 | 기존 행 변경이 큼 |

### (3) 대체 표시
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A. bool `eta_filled` 1열 | 단순 | 단계·표본 부족 여부를 구분 못 함. S-5에서 정류장 단계만 빼기 불가 | 정보 부족 |
| **B. `eta_source`(단계), `eta_cell_n`(원래 칸 n), `eta_min`(쓴 ETA, 하한 적용 전)(선택)** | 단계별 집계, 기준 미달 칸 수(완료 기준 6), 45분 판정 재확인 가능 | 열 3개 | 선택 |
| C. 별도 진단 파일 | 기록 형식 불변 | 대체 행을 rows만으로 못 셈(완료 기준 7) | 기준 7 |

### (4) 재실행과 이전 결과 보존
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. 사본을 `data/lake/work/s2a_before/`에 복사 후 `--redo`로 제자리 덮어쓰기(선택)** | 코드 변경 없음. live_label이 읽는 경로 그대로 | 사본이 work 폴더(임시)에 있음 → SHA-256을 findings에 적어 둔다 | 선택 |
| B. `predict_daily.py`에 `--out` 추가, 새 경로에 씀 | 원본 그대로 | live_label 입력 경로도 바꿔야 함. 코드 2개 변경 | 변경 파일 증가 |
| C. 그냥 덮어쓰기 | 단순 | 완료 기준 1(전후 비교) 불가 | 불가 |

## 선택
1. **대체 순서(결정 0018)**: 키 = (현재 정류장 idx, `slot_of(t)`), 기존과 같음. 아래 순서로 처음 값이 나오는 단계를 쓴다.
   1. `칸`: 그 칸이 있고 n ≥ 5 → 그 칸 `eta_min`.
   2. `인접10` → `인접20` → `인접30`: 같은 정류장의 칸 `slot ± d`(d = 10, 20, 30분) 중 n ≥ 5인 칸. 한쪽만 있으면 그 값, 양쪽 모두 있으면 두 `eta_min`의 산술 평균. 칸 계산은 분(0~1439) 단위, 하루 범위 밖 칸은 없음으로 본다.
   3. `정류장`: 같은 정류장에서 n ≥ 5인 칸들의 `eta_min` 중앙값(가중 없음). `Bundle` 생성 때 한 번 계산.
   4. 위 모두 없음 → `eta_source = "없음"`, status "ETA 키 없음"(기존 사유 이름 유지). idx 0(표에 행 0)은 여기로 간다. 표본 부족 칸이 있어도 그 값으로 되돌아가지 않는다(정류장 단계가 없는 정류장은 idx 0 외에 없을 것으로 봄, 구현 측정).
2. **최소 표본**: 상수 `MIN_ETA_N = 5`(`serve_predict.py`). 근거는 대안 (2).
3. **45분 판정·하한**: 고른 ETA에 기존 규칙을 그대로 쓴다. `eta > 45` → "ETA 45분 초과", 아니면 `lead_min = max(5, eta)`. 대체 ETA로 판정이 바뀌어도(예: 키 없음 → 45분 초과, 표본 부족 칸의 예측 → 45분 초과) 그 결과를 status로 쓰고 `eta_source`를 함께 남긴다. 따로 예외를 두지 않는다. 바뀐 행의 status 전후 표(전 status × 후 status, 대체 행만)를 findings에 적는다.
4. **적용 범위**: `_evaluate` 한 곳에서 바꾸므로 `record()`(S-2)와 `serve()`(5-3a-3 옛 판정) 모두 같은 규칙을 쓴다(학습·서빙 규칙 한 벌, 0005 원칙). `serve()` 결과가 바뀌는 것은 의도된 변화이며 12-04 요약 전후를 참고로 기록한다(시험 표).
5. **기록 열(`RECORD_COLUMNS` 끝에 추가)**:
   | 열 | 형 | 뜻 |
   |---|---|---|
   | `eta_source` | string, null 가능 | `칸`·`인접10`·`인접20`·`인접30`·`정류장`·`없음`. ETA 조회 전에 제외된 행(편 첫 정류장 미관측, 현재 정류장 미매핑, 목표 정류장 통과)은 null |
   | `eta_cell_n` | int32, null 가능 | 원래 칸 (idx, slot)의 n. 칸이 없으면 0. 조회 전 제외 행은 null |
   | `eta_min` | float64, null 가능 | 고른 ETA(5분 하한 적용 전). `없음`·조회 전 제외 행은 null |
   - **대체 행** = `eta_source`가 null·`칸`·`없음`이 아닌 행(상태 무관). **대체 확률 행** = 대체 행 중 `status = '예측'`. 완료 기준 2·7의 "대체 행 수·비율"은 대체 확률 행 수와 그 비율(분모가 확률 행 수)로 읽는다.
   - **대체 표시가 없는 행**(완료 기준 1) = `eta_source`가 null·`칸`·`없음`인 행.
   - S-5 "대체 행 제외" 표본 = `status='예측' AND eta_source='칸'`.
6. **요약 키(`record()` 요약에 추가)**: `ETA 최소 표본`(5), `대체 확률 행 수`, `대체 확률 행 비율`(대체 확률 행 수 ÷ 확률 행 수, 확률 행 0이면 null), `대체 행 수(전체 상태)`, `ETA 출처별 행 수`(전체 상태, null 제외), `ETA 출처별 확률 행 수`, `표본 부족 칸 수(이날 조회)`(이날 조회한 서로 다른 (idx, slot) 중 1 ≤ 칸 n < 5).
7. **구현 제약**: `_evaluate`의 반환 형식(2-튜플)은 유지한다(`live_label.LabelReplay`가 덮어씀). ETA 조회 결과는 `_evaluate`가 Replay 속성(예: 마지막 조회 결과)에 남기고 every=True의 `feed`가 행에 붙인다. 이 속성은 `_evaluate` 호출마다 맨 처음 null(조회 전 제외)로 초기화한다(앞 편의 값이 조회 전 제외 행에 붙지 않게). 구체 방식은 구현 재량. `Bundle.eta`는 (eta_min, n)을 담고, 정류장 중앙값 dict를 추가한다.
8. **재실행 절차**(외부 호출 0):
   1. 작업 전 SHA-256: `data/lake/gold/model/m2/*`(eta.parquet 포함), 12-10·12-11 `prediction_m2`·`live_label`의 rows/labels.parquet·summary.json. findings에 적는다.
   2. 사본: `data/lake/gold/prediction_m2/service_date=2026-12-1{0,1}/` → `data/lake/work/s2a_before/prediction_m2/…`, `data/lake/gold/live_label/service_date=2026-12-1{0,1}/` → `data/lake/work/s2a_before/live_label/…`. 사본 SHA-256이 원본과 같은지 확인.
   3. 12-04 옛 판정 기준값: 변경 전 `uv run --group model models/serve_predict.py data/raw/2026-12-04.jsonl --from 2026-12-04T17:00 --to 2026-12-04T21:59:59` 출력 요약을 저장(사본 폴더에).
   4. 코드 변경 후 `uv run --group model models/predict_daily.py --date 2026-12-10 --date 2026-12-11 --no-pull --no-weather --redo`.
   5. `uv run --group model models/live_label.py --date 2026-12-10 --date 2026-12-11 --redo`.
   6. 작업 후 SHA-256(1과 같은 대상).
   - 날씨: 재실행 시점의 날씨 파일이 S-2 당시와 다를 수 있다(12-11은 당시 전부 결측, troubleshooting #78). `p_raw_rt`·`p_cal_rt`는 날씨를 쓰지 않으므로 영향이 없고, `p_raw`·`p_cal`은 `wx_missing`이 전후 같은 행만 비교한다(시험 표).

### 학습 ETA 정의 대 서빙 대체 규칙 (완료 기준 5)
| 항목 | 학습(`build_eta`, `eta.parquet`) | 서빙(이 설계) |
|---|---|---|
| 표를 쓰는 곳 | 학습 특징에 쓰지 않음. 학습 `lead_min`은 LEADS {5,10,15,20,30,45} 중 실제 남은 분(`calibrate.assign_lead`) | `lead_min = max(5, ETA)`의 ETA, "ETA 45분 초과" 판정 |
| 대상 편 | 목표(stop_index 25)에 도착한 편만 | 같은 표에서만 파생(새 편 추가 없음) |
| 정류장 | idx 1~24(idx 0은 행 0), idx < 25, 목표 도착 전 방문 | 같은 idx. idx 0은 `없음` |
| 칸 | 정류장 도착 시각의 KST 10분 칸 | 응답 수신 시각의 KST 10분 칸(현행과 같음). 대체 시 같은 정류장 ±10·20·30분 칸 |
| 값 | 칸 안 편별 분의 중앙값 | `칸`: 그 값. `인접d`: 한쪽 칸 값 또는 양쪽 칸 값의 평균. `정류장`: n≥5 칸 값들의 중앙값 |
| 표본 기준 | 없음(n ≥ 1) | n ≥ 5. 미달 칸은 대체 대상 |
| 결측 처리 | 칸 없음 = 행 없음 | 단계 대체, 끝까지 없으면 "ETA 키 없음" |
| 범위 | 값 제한 없음 | 45 초과 제외, 5 미만은 5(현행과 같음) |
| 표시 | 없음 | `eta_source`, `eta_cell_n`, `eta_min` |
| 학습 분포와의 관계 | `lead_min` 6값, 5~45 | 대체 후에도 5~45 안(하한·45 제외 그대로)이라 학습 범위 밖 값은 생기지 않는다. 6값 사이 연속값인 점은 현행과 같다 |
| 값의 오차(대체 단계별) | 칸 값이 기준(오차 정의 없음) | leave-one-out(16~22시 n≥5 칸 하나를 빼고 규칙으로 추정해 그 칸 값과 비교): 인접10 MAE 4.3분(321칸, p90 11.0), 인접20 9.2분(15칸, p90 17.1), 인접30 3.9분(20칸, p90 15.0), 정류장 7.3~7.5분(358칸, reviewer 두 차례 측정·p90 분위수 방식 차이 있음, 시험 0에서 재측정, p90 14.0)(reviewer 실측, designer 재측정 못 함). 학습 LEADS 간격이 5~15분이라 대체 ETA는 LEADS 한 단계만큼 어긋날 수 있다. 칸 중앙값끼리의 오차이며 개별 편의 실제 도착 오차가 아니다 |

## 근거
| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| `build_eta` 정의 | 12-12 읽음 | `models/features.py` 72~83행 | 예 |
| 조회·45분 판정·하한, 기록 열·요약 | 12-12 읽음 | `models/serve_predict.py` 38, 59~60, 208~222, 347~418행 | 예 |
| 학습 lead_min = LEADS 값 | 12-12 읽음 | `models/calibrate.py` 35~43행, `models/lead_time.py` 30행 | 예 |
| `--redo` 덮어쓰기, 날씨 단계 | 12-12 읽음 | `models/predict_daily.py` 156~228행 | 예 |
| live_label의 `_evaluate` 덮어쓰기·`has_prediction` | 12-12 읽음 | `models/live_label.py` 43~70, 236~255행 | 예 |
| n 분포, 칸 채움 49.5%, 원천 결측 | 2026-12-12 | `docs/findings.md` 465~497행 | 예 |
| 상위 수준으로 물러나는 기존 사례(te 축소) | 결정 0006 | `models/feature_rules.py` 17, 85~87행 | 예 |
| 외부 사례(시간대 조회표 결측 보간) | - | - | 쓰지 않음(원문 안 열었음). 중앙값 붕괴점 ⌊(n−1)/2⌋은 통계 정의로 적음 |

## 바꿀 파일 (이 목록 밖은 구현하지 않는다. 코드 1개 포함 4개)
- `models/serve_predict.py`: `MIN_ETA_N = 5`, `ETA_NEIGHBOR = (10, 20, 30)` 상수, `Bundle`의 eta에 n·정류장 중앙값 추가, 대체 조회 함수, `_evaluate`가 대체 조회 사용(반환 형식 유지), `RECORD_COLUMNS`에 `eta_source`·`eta_cell_n`·`eta_min` 추가, `record()` 열·요약 키 추가(선택 5·6).
- `catalog/datasets.yaml`: `prediction_m2` columns에 세 열 설명 추가.
- `docs/data-catalog.md`: `uv run tools/build_catalog.py`로 다시 만듦.
- `docs/findings.md`: 작업 전후 SHA-256, 날짜별 대체 행 수·비율, ETA 키 없음 전후, 4편 사유별 행 수, idx 0 남은 행 수, 표본 부족 칸 수, status 전후 표, 12-04 serve 요약 전후, live_label 정답+예측 편 수(전 4·4, 후, 비대체만 센 값).
- 조건부: `docs/troubleshooting.md`(오류가 나면).
- 바꾸지 않음: `models/predict_daily.py`, `models/live_label.py`, `models/features.py`, `data/lake/gold/model/m2/*`, 결정 0011, 설계 0002·0007.

## 시험 방법
DuckDB 조회 전 `SET TimeZone = 'UTC'`. `B = data/lake/work/s2a_before/prediction_m2`, `P = data/lake/gold/prediction_m2`, 날짜 D ∈ {2026-12-10, 2026-12-11}. 해시는 미확인(구현 측정), PowerShell `Get-FileHash -Algorithm SHA256`.

| 완료 기준 | 확인 방법 |
|---|---|
| 0. 표 측정(기준 6 근거) | `SELECT count(*) FILTER (WHERE n < 5), count(*) FROM 'data/lake/gold/model/m2/eta.parquet'` → 242·1,249 기대(reviewer 실측). 같은 조회로 아래 "남은 위험"의 단계별 칸 수(16:30~17:10 idx 21~24, 19:00~20:50 idx 1~24)와 leave-one-out MAE를 다시 재서 findings에 적는다. n≥5 칸이 하나도 없는 정류장 목록(`GROUP BY stop_index HAVING max(n) < 5`, 그리고 idx 0~24 중 표에 없는 정류장) → idx 0만 기대. 다르면 보고 |
| 1. 비대체 행 불변 | 사본 B와 P를 `(pred_at, trip_key)`로 FULL JOIN. ① 한쪽에만 있는 키 0, 행 수 같음. ② P에서 `eta_source IS NULL OR eta_source IN ('칸','없음')`인 행: status 같음, `p_raw_rt`·`p_cal_rt`·`lead_min`·`seat_lead`·`rem_lead`·`te_b1` 차 ≤ 1e-9이고 null 위치 같음 → 위반 0. ③ 같은 행 중 `wx_missing` 전후 같은 행만 `p_raw`·`p_cal` 차 ≤ 1e-9 → 위반 0. `wx_missing`이 바뀐 행 수는 따로 적는다. ④ 사본 SHA-256 = 작업 전 원본 SHA-256 |
| 2. 요약 값 | 두 날짜 `summary.json`에 `대체 확률 행 수`, `대체 확률 행 비율`이 있고, 비율 = 대체 확률 행 수 ÷ `확률 행 수` |
| 3. 4편 | P에서 `trip_key IN ('2026-12-10:216001150:1','2026-12-10:216001150:2','2026-12-11:216001149:1','2026-12-11:216001149:2')`를 B와 짝지어, 전에 "ETA 키 없음"이던 행의 후 `status`·`eta_source`별 행 수. 후에도 "ETA 키 없음"인 행은 `cur_stop_index`별 수(idx 0이면 대체 불가로 적음) |
| 4. ETA 키 없음 전후 | B·P 각각 `count(*) FILTER (WHERE status='ETA 키 없음')` 날짜별·합계. 후의 그 행은 모두 `eta_source='없음'` |
| 5. 정의 차이 | 이 문서 "학습 ETA 정의 대 서빙 대체 규칙" 표(각 행에 학습·서빙 값) |
| 6. 표본 기준 | 기준 값 5와 근거는 대안 (2). 0번의 표 전체 미달 칸 수와 날짜별 `표본 부족 칸 수(이날 조회)`를 findings에 적는다. 독립 확인: P에서 `1 <= eta_cell_n < 5`인 행의 서로 다른 (cur_stop_index, KST 10분 칸(pred_at)) 수 = 요약 값 |
| 7. 대체 행 셈 | `count(*) FILTER (WHERE status='예측' AND eta_source NOT IN ('칸','없음'))` = 요약 `대체 확률 행 수`, `count(*) FILTER (WHERE eta_source NOT IN ('칸','없음'))` = `대체 행 수(전체 상태)`, 출처별 합 = `ETA 출처별 확률 행 수` 합 |
| 8. 학습 산출물 불변 | 작업 전후 `data/lake/gold/model/m2/*` 모든 파일 SHA-256 같음 |
| 9. S-2 기준 | 설계 0007 시험 표의 "응답마다 기록"(버스 응답 수 = 기록 응답 수), "확률 0~1", "응답 안 편당 1행", "예외 로그 0"(종료 코드 0, `logs/runs/` predict_daily `finished`) 그대로 |
| 10. live_label | live_label 재실행 뒤 두 날짜 `summary.json`의 `정답 붙은 편 수`(전 4·4). 추가로 비대체만: labels의 `status='정답'` 편 중 P에 `status='예측' AND eta_source='칸'` 행이 있는 편 수 |
| 대체 판정 일관 | P에서 `eta_source NOT IN ('없음')`이고 `eta_min > 45`인 행은 모두 `status='ETA 45분 초과'`, `status='예측'`인 행은 `lead_min = greatest(5, eta_min)`(1e-9) |
| status 전후 표 | B·P 짝에서 P의 대체 행만 (전 status, 후 status, eta_source)별 행 수 → findings |
| 옛 판정 변화(참고) | 선택 8-3의 12-04 `serve_predict.py` 요약 전후를 비교해 `예측 편 수(편당 1행)`·Brier 세 값 차이를 findings에 적는다(합격 기준 아님) |
| 자동 검사(`models/checks.py`) | `uv run --group model python -c "import sys; sys.path.insert(0,'models'); import checks; print(checks.constant('<P/service_date=D/rows.parquet>', ['p_raw','p_cal','p_raw_rt','p_cal_rt','seat_lead','rem_lead','lead_min','eta_min']))"` → 빈 목록. `min(rem_lead)` ≥ 0 |
| 린트·기존 시험 | `uvx ruff check models/serve_predict.py` 새 오류 0(HEAD 기존 오류 제외). `python -m unittest tests.test_trip_logic` 마지막 줄 `OK` |

## 남은 위험·미확인
- **대체 ETA의 오차**: 칸 중앙값 기준 leave-one-out MAE 3.9~9.2분, p90 11.0~17.1분(차이 표). 학습 LEADS 간격(5~15분)과 비슷하거나 커서 대체 행의 `lead_min`이 LEADS 한 단계 어긋날 수 있다. 개별 편의 실제 도착 오차는 이보다 클 수 있고 미확인. 대체가 예측을 낫게 하는지는 S-5 전에는 모른다. S-5는 대체 포함·제외 두 표본을 따로 보고, 필요하면 `정류장` 단계만 뺀 표본도 본다.
- **공백을 메우는 단계(reviewer 실측, designer 재측정 못 함: parquet 조회 도구 없음)**: 16:30~17:10 idx 21~24 20칸 → 칸 1, 인접10 4, 인접20 8, 인접30 7, 없음 0. 메우는 칸은 16:10(idx 21~24, n 76~102), 17:10(idx 21, n 53), 17:20(idx 21~24, n 79~191). 19:00~20:50 idx 1~24 → 칸 89, 인접10 82, 인접20 58, 인접30 48, 정류장 11, 없음 0. 정류장 11칸 중 9칸(idx 1~11)은 73~101분이라 "ETA 45분 초과"로 빠진다. 구현 때 시험 0으로 다시 잰다.
- **S-2b 결함 편에 확률이 생김**: 회차점 시작 편(12-10 216001150:1, 12-11 216001149:1)은 start_min·칸이 틀린 채로 대체 ETA로 확률 행을 얻을 수 있다. S-5는 이 편 수를 따로 적는다(TASKS S-5 선행 문구).
- **기존 확률 행 변경**: n < 5 칸으로 예측하던 행은 대체 행이 되어 확률이 바뀌거나 "ETA 45분 초과"로 빠질 수 있다. 수는 미확인(구현 측정, status 전후 표).
- **live_label `has_prediction`**: 대체 행만 있는 편도 참이 된다. S-5는 rows의 `eta_source`로 다시 거른다(live_label 코드는 바꾸지 않음).
- **사본 위치**: `data/lake/work/`는 변환용 임시 폴더라 지워질 수 있다. SHA-256을 findings에 남겨 둔다.
- **날씨 파일 차이**: 재실행 시 `p_raw`·`p_cal`은 날씨 파일 변화로 달라질 수 있다. 판정 열(`*_rt`)은 영향 없음.
- **요일별 차이·원천 공백 원인**: 미확인(TASKS 범위 밖).
- 원천 공백이 실제 시간표 변화라면 이웃 칸 값이 2026-12 운행과 맞지 않을 수 있다(미확인).
