# 0007. 고정 M2 실시간 예측 기록(S-2): 버킷→PC 가져오기, 하루 처리 명령, 기록 형식
- 작업: TASKS S-2(묶음 0) / 상태: 승인(12-11, 사용자)
- 사용자 결정(12-11, orchestrator 전달): 개발과 예측 실행은 PC. 완전 자동화(스케줄러)는 아직 아님. 목표 "모델 1차 완성" = 고정 M2(`data/lake/gold/model/m2/`, 0013 이전, p_cal seed 재보정)가 실제 수집 원본으로 예측을 끝까지 낸다.

## 완료 기준 (TASKS에서 그대로)
- 편이 있는 수집 응답마다 예측 행이 1건 이상 기록되고(응답 수와 예측 기록 응답 수가 같음), 확률은 0~1, 편당 1행, 예외 로그 0건. 날씨 결측 행 수와 달력 제외 행 수를 날짜별로 기록한다. 확인 명령은 설계에서 정함.
- 범위 문구(TASKS S-2): 달력은 `holidays`를 `calendar_day`로 확장해 2027년을 포함한다. 확장 전에는 "달력 행 없음"으로 예측 0건이 되는 경우를 막아야 한다.

### 완료 기준 해석 (쟁점, 승인 필요)
- "편당 1행"은 **응답 1건 안에서 편당 1행**으로 읽는다. 기록은 매 응답마다 하므로 하루 전체로는 한 편이 여러 행을 가진다. 하루 편당 1행(첫 예측)은 기존 `serve()`(5-3a-3)의 정의이며 그대로 둔다.
- "예측 행"은 **기록 행(확률 또는 제외 사유)**으로 읽는다. 목표 정류장을 지난 편만 있는 응답, ETA 45분 초과 편만 있는 응답은 확률을 낼 수 없으므로 "확률 행 1건 이상"은 기준이 될 수 없다. 대신 **판정 보고에 "확률 행 있는 응답 수"를 반드시 날짜별로 적는다**(`summary.json` 필수 키).
- 위 두 해석은 사용자 승인(12-11).

## 기존 사례·결정
| 문서·자료 | 내용 | 관계 |
|---|---|---|
| 설계 0002, 결정 0011 | 편 상태 = 하루 raw 재생, 재보정 = seed 21일, 날씨 = 수신 시각 직전 정시, 결측은 비 0·기온 NaN | 따른다. 재생·재보정·특징 코드를 그대로 쓴다 |
| 결정 0013 | 보류(12-08). 3-7로 되돌림 | 쓰지 않는다. `FIRST_STOP_IDS` 8개는 3-7 결정대로 유지 |
| 결정 0005 | bronze = 받은 그대로 + `data/lake/manifest.jsonl`에 해시·출처. gold는 모델링 때 정함 | 버킷 원본은 bronze로, 예측 기록은 gold로 둔다 |
| 결정 0008 | 원본은 Cloud Storage, 분석은 BigQuery | **충돌**: 이번에는 사용자 결정(PC 실행)대로 PC parquet에 둔다. BigQuery 적재는 범위 밖(S-5 뒤 검토). 0008의 "하루 단위 압축 업로드"는 실제 비압축 jsonl(5-4b 기록)이다 |
| TASKS 5-4b | 버킷 `gs://transportacle-raw-1/raw/YYYY-MM-DD.jsonl`, 22:15 KST 백업, "버킷→PC 가져오는 방법" 미확인 | 이 설계가 정한다 |
| troubleshooting #72 | VM 전용 계정 `collector-backup`은 버킷 객체 사용자 | PC는 이 계정을 쓰지 않는다(키 파일이 필요해짐) |
| troubleshooting #73 | 12-10 21:59대 원본 중복 약 41쌍(추정), 원본은 지우지 않음 | S-2는 중복을 제거하지 않는다(S-4a 범위). 중복 응답도 행이 생긴다 |
| troubleshooting #74 | 12-11 17:12~17:14 URLError 6건 | 실패 응답은 `responses()`가 "상태 200 아님"으로 센다 |
| `models/serve_predict.py` | `Replay.feed`는 편마다 **첫 예측 1회만** 만든다(192행 `if trip.pred is None`). `serve()`는 하루 편당 1행 | 매 응답 기록에는 새 함수가 필요(선택 2) |
| `models/feature_rules.py:11,79-82` | 날씨 파일이 `stn=119/2026.json` 하나로 고정 | 2027-01-01부터 날씨가 전부 결측이 된다(달력과 같은 문제) |
| `collector/fetch_history.py:105-130` | `weather`는 연도 파일의 `end`가 목표보다 이르면 **그 해 1월 1일부터 7개 지점 전부** 다시 받아 덮어쓴다. `--end` 기본값은 오늘. 122행: 빈 쪽이 오면 행이 `totalCount`보다 적어도 멈추고, 128행: `write_text`로 바로 덮어씀(비원자적). 2026.json(학습 원천) 백업 없음 | 하루 1회 약 9쪽×7지점 호출(추정). `--start`를 바꾸면 2026.json이 짧은 기간으로 덮어써지므로 쓰지 않는다. 덮어쓰기 보호는 선택 3(호출하는 쪽에서 사본·대조·복원) |
| `pipeline/trip_logic.py:34-107, 141-158` | S-4가 쓸 편 번호(`trip_start` 이벤트의 `veh_id`(문자열), `trip_no`). `observations()`는 상태 코드를 보지 않고 본문 파싱 실패 줄도 tick만 냄. 편 분할 규칙(`seq <= 직전 - 2`, 증가 시 갱신)은 `Replay.feed`와 같다 | `Replay`는 `responses()`가 상태 200 아님·본문 없음 줄을 버린 뒤 재생하므로 `trip_no`가 갈라질 수 있다(선택 9, 시험으로 확인) |
| `pipeline/calendar_day.py:25` | `END = date(2026, 12, 31)`. 공휴일은 `kasi/holidays/*.json`(2027.json 이미 있음, Glob 확인) | END만 2027-12-31로 바꾼다 |
| `data/lake/raw/web/university_calendar.jsonl` | 아주대 2027 항목은 2026-2 계절학기(2027-01-04~01-25) 1건뿐(Grep "2027" 1건) | 2027-03 이후 `univ_state`가 "방학"으로 채워진다(남은 위험) |
| 분야 점검표 | Brier·보정 표 평가, `compare.FOLD_SQL` | S-2는 평가하지 않는다. 기록만 만들고 Brier·보정 표·날짜 묶음(`compare.FOLD_SQL` 한 규칙)은 S-5에서 쓴다 |

## 대안 비교

### (1) 버킷 → PC 원본 가져오기
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. PC에 gcloud CLI 설치, 사용자 계정 `gcloud auth login`, `gcloud storage rsync`(선택)** | 공식 CLI 한 줄. 받은 파일은 다시 받지 않음(수정 시각 비교). 대상 쪽 삭제는 기본 꺼짐. VM 백업과 같은 도구. 키 파일 없음 | gcloud 설치(사용자 작업). 로그인 자격이 홈 폴더에 저장됨 | 선택 |
| B. 콘솔에서 수동 다운로드 | 설치 없음 | 날마다 클릭. 빠뜨림·이름 바뀜 위험. 명령 하나로 묶을 수 없음 | 수동 단계가 반복됨. 단 A가 막힐 때의 대체로 `--no-pull`을 둔다 |
| C. Python `google-cloud-storage` + ADC | 코드 안에서 처리 | 의존성 추가, ADC 로그인에 결국 gcloud 필요 | A보다 복잡하고 얻는 것 없음 |
| D. 서비스 계정 키 파일(json)로 A 또는 C | 비대화형 | 키가 만료되지 않고 유출 위험. 공식 문서도 워크스테이션에 권하지 않음 | 근거 표 참고 |
| E. VM에서 `gcloud compute scp`로 직접 | 버킷 불필요 | VM SSH 의존, 22:15 백업과 이중 경로 | 백업이 이미 있음 |
| F. rclone | 다중 클라우드 | 별도 도구·OAuth 설정 | 개발자 네이티브 표준은 gcloud |

- 인증: **사용자 계정 로그인(키 파일 없음)을 권장한다.** 프로젝트 소유자는 균일 버킷 접근에서 편의 값으로 `legacyObjectOwner`를 받아 객체 읽기가 된다(근거 표). 소유자가 아니면 버킷에 '스토리지 객체 뷰어'를 사용자 계정에 부여한다(사용자 작업).
- 위치: **`data/lake/raw/live_vm/YYYY-MM-DD.jsonl`**(bronze). PC 로컬 수집 `data/raw/`(12-03·12-04만 있음, Glob 확인)와 섞지 않는다. 파일 이름은 버킷과 같게 둔다.
- 명령: `gcloud storage rsync gs://transportacle-raw-1/raw data/lake/raw/live_vm`. `--delete-unmatched-destination-objects`는 쓰지 않는다. 버킷의 `test/`는 원천 경로 밖이라 받지 않는다.

### (2) 매 응답 기록을 만드는 곳
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A. `Replay.feed`의 `if trip.pred is None`을 없앰 | 코드 최소 | `serve()`(5-3a-3 판정 정의, 편당 1행)가 바뀜 | 기존 판정 정의를 깸 |
| **B. `Replay`에 `every` 인자(기본 False)를 두고, 새 함수 `record()`가 every=True로 재생(선택)** | 기존 `serve()` 결과 그대로. 특징·재보정 코드 공유 | 함수 1개 추가 | 선택 |
| C. 별도 모듈에 재생 복제 | 독립 | 편 규칙이 두 벌(0005 원칙 위반) | 버림 |

### (3) 하루 처리 명령
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. 새 스크립트 `models/predict_daily.py`(가져오기→날씨→달력 확인→예측→기록)(선택)** | 명령 하나. `serve_predict.py`의 CLI(5-3a-3 기록에 쓰인 형태) 유지 | 파일 1개 추가 | 선택 |
| B. `serve_predict.py`에 하위 명령 | 파일 수 유지 | 위치 인자 `raw`와 하위 명령이 섞여 기존 명령이 바뀜. gcloud·날씨 호출이 예측 모듈에 들어감 | 책임 섞임 |
| C. PowerShell 스크립트 | Windows 친화 | 처리 여부 판정·기록이 Python과 이중 | 버림 |

### (4) 처리 여부 판정과 실행 시점
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. 그날 `summary.json`이 있으면 건너뜀, 대상은 기본 "어제까지의 미처리 날짜"(선택)** | 단순. 기상청 ASOS 시간자료가 전날(D-1)까지 제공된다는 명세(원문 확인)와 맞아 날씨가 채워진 뒤 처리 | 당일 결과는 다음 날 | 선택. `--date`로 당일 강제 가능, 다시 하려면 `--redo` |
| B. 행 수·해시로 판정 | 원본이 바뀌면 다시 함 | 복잡 | 원본은 22:15 1회 업로드라 불필요 |
| C. 날씨 결측 0이 될 때까지 매번 다시 | 날씨 최신 | 같은 날짜 결과가 실행마다 바뀜 | 기록 재현성 |

### (5) 날씨 2027 대응
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **A. `load_weather()`가 `stn=119/*.json`을 모두 읽음(선택)** | 연도 넘김 자동. 학습(`features.py:45`)도 같은 함수라 0005 유지 | 학습 쪽이 2023~2025 행도 읽음(조인 키가 시각이라 2026 학습 행 값은 같음, 시험으로 확인) | 선택 |
| B. 서빙만 연도별 파일 | 학습 무변경 | 학습·서빙 원천이 갈라짐 | 0005 위반 |
| C. 2027 전까지 미룸 | 변경 없음 | 1월 1일 조용히 전부 결측 | TASKS가 달력과 같은 문제를 막으라고 함 |

## 선택
1. **가져오기**: 1-A. 사용자가 PC에 gcloud CLI 설치 → `gcloud auth login`(사용자 계정) → 명령 안에서 `gcloud storage rsync gs://transportacle-raw-1/raw data/lake/raw/live_vm`. gcloud가 없거나 실패하면 종료 코드 1로 멈춘다. `--no-pull`이면 이 단계를 건너뛴다(콘솔 수동 다운로드 대체).
2. **매니페스트**: 받은 파일마다 `(경로, sha256)` 짝이 `data/lake/manifest.jsonl`에 없으면 한 줄 추가(`path`, `bytes`, `sha256`, `source: gs://transportacle-raw-1/raw/<이름>`, `fetched_at`). 형식은 `fetch_history.record`와 같은 키.
3. **날씨와 학습 원천 보호**: `fetch_history.py weather --end <어제>`를 하위 프로세스로 부른다. `--start`는 주지 않는다(기본 2023-12-01, 위 기존 사례 참조). `fetch_history.py`는 바꾸지 않고 `predict_daily.py`가 감싼다:
   - 호출 전: `data/lake/raw/kma/asos_hourly/stn=119/*.json`을 `data/lake/work/weather_backup/<run_id>/`로 복사(결정 0005 bronze 원칙: 받은 원본을 잃지 않음).
   - 호출 뒤: 사본의 각 연도 파일을 새 파일과 대조. 새 파일이 JSON으로 읽히고, 사본에 있던 `tm`이 모두 있고(행 수 줄지 않음), 그 `tm`의 `rn`·`ta`·`dsnw` 원문 값이 같아야 통과.
   - 실패(호출 오류 포함): 사본으로 복원하고 다른 행·값 수를 출력한 뒤 종료 코드 1. 예측은 하지 않는다.
   - 대조 대상은 모델이 쓰는 수원(119)만. 다른 6개 지점은 모델이 쓰지 않으므로 보호하지 않는다(남은 위험).
   - `--no-weather`면 이 단계를 건너뛴다(결측은 기록에 남음).
4. **달력**: 한 번만 `pipeline/calendar_day.py`의 `END`를 2027-12-31로 바꾸고 다시 만든다(일일 명령에 넣지 않음). 일일 명령은 대상 날짜가 `calendar_day`에 없으면 **예측 전에** 종료 코드 1로 멈추고 "calendar_day END 확장 필요"를 출력한다. 조용히 0건이 되는 경우를 막는다.
5. **날씨 연도**: 5-A. `feature_rules.WEATHER`를 폴더(`stn=119`)로 바꾸고 `load_weather()`가 `*.json`의 `rows`를 모두 읽는다. 변환식은 그대로.
6. **기록 함수**: 2-B. `Replay(bundle, every=False)`. every=True면 `feed`가 닿은 편마다 `(trip, idx, 사유, 특징)`을 매 응답 돌려주고 `trip.pred`를 채우지 않는다. `record(lines, bundle)`는 하루 전체를 재생하고 확률 행만 모아 한 번에 `model.predict`·`recal`한다. `serve()`는 바꾸지 않는다.
7. **기록 형식·위치**(gold): `data/lake/gold/prediction_m2/service_date=YYYY-MM-DD/rows.parquet`, 같은 폴더 `summary.json`. 쓰기는 임시 이름 → 이름 바꾸기(중간 실패 시 미처리로 남음). `summary.json`이 마지막에 써지고, 처리 여부 판정은 이것만 본다.
8. **하루 처리 명령**: `uv run --group model models/predict_daily.py [--date YYYY-MM-DD ...] [--no-pull] [--no-weather] [--redo]`. 순서: 가져오기 → 매니페스트 → 날씨 → 대상 날짜 결정(인자 없으면 `live_vm`에 파일이 있고 summary가 없는 어제 이하 날짜) → 날짜마다 달력 확인 → `record()` → 저장 → 날짜별 요약 출력. `runlog.run("predict_daily")`로 감싼다. 실행 주기: 사용자가 수동으로 하루 1회, D+1 이후.
9. **편 키(S-4가 쓸 키)**: `trip_key = "YYYY-MM-DD:veh:trip_no"`이고, `veh`·`trip_no`는 `pipeline/trip_logic.replay()`의 `trip_start` 이벤트 `(veh_id, trip_no)`와 같아야 한다. S-4는 `(service_date, veh, trip_no)`(= `trip_key`)와 `target_stop_id`로 짝짓는다. `trip_start`(편 첫 정류장 관측 시각)는 키에 쓰지 않는다. null이어도 `trip_key`는 항상 있으므로 대체 키가 필요 없다. `trip_start`는 진단 열로만 둔다.
   - 입력 거르기 차이(`responses()`는 상태 200 아님·본문 없음 줄을 버리고, `observations()`는 상태를 보지 않음) 때문에 번호가 갈라지면 시험(아래 "편 키 대응")에서 잡는다. 불일치가 1건이라도 있으면 구현을 멈추고 보고한다(`trip_logic` 수정은 범위 밖).
10. **실시간 조건 확률(결정)**: ASOS는 D-1까지만 제공되므로(원문 확인) 실제 실시간 서빙에서는 날씨가 항상 결측(비 0·적설 0·기온 NaN, 결정 0011의 결측 규칙)이다. 그래서 확률 행마다 같은 특징에서 `rain_mm=0`, `snow_cm=0`, `temp_c=NaN`으로 바꾼 행으로 `model.predict`를 한 번 더 불러 `p_raw_rt`를 내고, 같은 `cond`의 재보정으로 `p_cal_rt`를 낸다. **S-5 판정은 `p_cal_rt`(·`p_raw_rt`)로 한다.** 관측 날씨로 낸 `p_raw`·`p_cal`은 참고 열이다. `cond`가 날씨와 무관한지는 구현 때 `recalibrate.condition`으로 확인한다.

### 기록 행 열(`rows.parquet`, 응답 × 닿은 편당 1행)
| 열 | 형 | 뜻 | 쓰는 곳 |
|---|---|---|---|
| `service_date` | date | 원본 파일 날짜(KST) | S-4·S-5 |
| `pred_at` | timestamptz | 응답 `requested_at`(KST 의미, parquet에는 UTC 저장) | S-3 표시, S-4 짝 |
| `veh` | int64 | `vehId` | S-4 짝 |
| `trip_no` | int32 | 그날 차량별 편 번호. `trip_logic.replay()`의 `trip_no`와 같아야 함(선택 9) | S-4 짝 |
| `trip_key` | string | `YYYY-MM-DD:veh:trip_no` | S-4 짝 키(편) |
| `trip_start` | timestamptz, null 가능 | 편 첫 정류장 첫 관측. 키 아님 | 진단 |
| `target_stop_id`, `target_stop_index` | int64, int32 | 206000544, 25 | S-4 짝 키(정류장) |
| `cur_stop_index`, `station_seq` | int32 null 가능, int32 | 응답 속 현재 위치 | 진단 |
| `status` | string | "예측" 또는 제외 사유(설계 0002 목록) | 달력 제외 집계 |
| `lead_min`, `seat_lead`, `rem_lead` | float64 null 가능 | 특징 | S-5 시점별 |
| `p_raw_rt`, `p_cal_rt` | float64 null 가능 | 날씨를 결측 규칙으로 채운 실시간 조건 확률(선택 10) | **S-5 판정** |
| `p_raw`, `p_cal` | float64 null 가능 | 관측 날씨(다음 날 받은 값)로 낸 확률 | 참고 |
| `te_b1` | float64 null 가능 | 기준선 | S-5 판정 |
| `cond` | string null 가능 | 재보정 조건 키 | S-5 |
| `wx_missing` | bool | 수신 시각 직전 정시 날씨 키가 없음 | 결측 집계 |

- `status = "예측"`이면 `p_raw`·`p_cal`·`p_raw_rt`·`p_cal_rt`·`te_b1`이 있고, 아니면 모두 null.
- 정답(`y`)은 넣지 않는다. 정답 정의는 S-4가 정한다(정의 이중화 방지).

### `summary.json`(날짜별, `runlog.save_result` 형식: run id·커밋·입력 지문 포함)
- `raw_file`, `raw_sha256`, `model_sha256`(m2/model.txt)
- `입력 줄 제외`(`responses()` 통계), `버스 응답 수`(노선 버스 1대 이상), `기록 응답 수`(rows의 서로 다른 `pred_at`), `확률 행 있는 응답 수`(필수, 판정 보고에 적음)
- `날씨 갱신`: 대조 결과(사본 경로, 연도별 기존 `tm` 행 수 전·후, 값 다른 행 수)
- `행 수`, `확률 행 수`, `편 수`(서로 다른 `trip_key`), `제외 사유별 행 수`
- `날씨 결측 행 수`(확률 행 중 `wx_missing`), `날씨 결측 행 수(전체)`, `달력 제외 행 수`(`status = "달력 행 없음"`)
- 날짜 전체 보기: DuckDB `read_json('data/lake/gold/prediction_m2/*/summary.json')`.

## 근거
| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| `gcloud storage rsync`: 대상 쪽 삭제는 `--delete-unmatched-destination-objects`일 때만, 기본은 수정 시각 비교, `--dry-run` 있음 | 2026-12-08(페이지 표기) | https://docs.cloud.google.com/sdk/gcloud/reference/storage/rsync | 예 |
| 로컬 개발에는 `gcloud auth login`(사용자 계정). 서비스 계정 키는 격리된 외부 환경에서만, 키는 수동 폐기 전 만료되지 않음 | 날짜 미확인 | https://docs.cloud.google.com/sdk/docs/authorizing | 예(날짜 표기 없음) |
| 균일 버킷 접근에서 `roles/owner` 주체는 `legacyBucketOwner`·`legacyObjectOwner`(객체 get 포함)를 받음 | 날짜 미확인 | https://docs.cloud.google.com/storage/docs/access-control/iam-roles | 예(날짜 표기 없음) |
| ASOS 시간자료 `endDt`는 전일(D-1)까지 제공 | 수정일 2025-09-17 | https://www.data.go.kr/data/15057210/openapi.do | 예(12-11 열람, 수정일 2025-09-17) |
| 편 분할·`observations()` 입력 거르기, `replay()` | 12-11 읽음 | `pipeline/trip_logic.py` 34~158행 | 예 |
| 재생·특징·재보정 코드, 제외 사유, 달력 제외 230행 | 12-11 읽음 | `models/serve_predict.py` 42~327행 | 예 |
| 날씨 연도 재다운로드 규칙 | 12-11 읽음 | `collector/fetch_history.py` 105~130행 | 예 |
| 달력 END, 공휴일 glob | 12-11 읽음 | `pipeline/calendar_day.py` 25, 54~61행 | 예 |

## 바꿀 파일 (이 목록 밖은 구현하지 않는다. 코드 4개 포함 7개이므로 CLAUDE.md 규칙에 따라 목록 승인 후 구현)
- `models/serve_predict.py`: `Replay`에 `every` 인자(기본 False, 기존 동작 그대로), 함수 `record(lines, bundle)` 추가(위 열 형식의 DataFrame과 요약 dict 반환, `p_*_rt` 두 번째 예측 포함, 확률 0~1·응답 안 편당 1행 assert). `serve()`·`main()`은 바꾸지 않는다.
- `models/predict_daily.py`(새 파일): 선택 1~4·7~10의 하루 처리 명령(날씨 사본·대조·복원 포함).
- `collector/fetch_history.py`: 바꾸지 않는다(보호는 호출 쪽에서 함).
- `models/feature_rules.py`: `WEATHER`를 `stn=119` 폴더로, `load_weather()`가 그 안 `*.json`을 모두 읽음. 변환식 그대로.
- `pipeline/calendar_day.py`: `END = date(2027, 12, 31)`.
- `catalog/datasets.yaml`: `live_raw_vm`(bronze, `data/lake/raw/live_vm/*.jsonl`, 출처 gs 버킷, 갱신 `predict_daily.py`)와 `prediction_m2`(gold) 두 항목 추가.
- `docs/data-catalog.md`: `uv run tools/build_catalog.py`로 다시 만듦.
- `docs/findings.md`: 12-10·12-11 시험 결과(날짜별 응답 수·행 수·편 수·확률 행 수·날씨 결측·달력 제외) 한 줄.
- 조건부: `docs/run-times.md`(한 날짜 처리가 수 분 이상이면 한 줄), `docs/troubleshooting.md`(오류가 나면).
- 사용자 작업(파일 아님): gcloud CLI 설치, `gcloud auth login`, 필요 시 버킷 IAM.

## 시험 방법
DuckDB 조회 전 `SET TimeZone = 'UTC'`. 경로 `P = data/lake/gold/prediction_m2`.

| 완료 기준 | 확인 방법 |
|---|---|
| 0. 준비 | `gcloud storage rsync --dry-run gs://transportacle-raw-1/raw data/lake/raw/live_vm`로 받을 목록 확인 후 실제 실행. `2026-12-10.jsonl`·`2026-12-11.jsonl`의 크기가 버킷 표기(11.7MB, 10.4MB)와 맞는지 `gcloud storage ls -l`로 대조 |
| 달력 확장 | 실행 전 `data.parquet`을 임시 폴더에 복사 → `uv run pipeline/calendar_day.py`. 행 수 = 1,492(2023-12-01~2027-12-31), `max(date)` = 2027-12-31. 2026-12-31 이하 행은 복사본과 `EXCEPT ALL` 양방향 0행. 0이 아니면 다른 열·날짜를 보고하고 멈춤(사건 입력 파일 변경 가능성) |
| 날씨 연도 | 변경 전후 `load_weather()`에서 `tm`이 2026인 행 목록이 같음(날씨 갱신 전에 비교). 갱신 후 2026.json `end` = 실행일 전날, 최종 `tm` 확인 |
| 날씨 갱신 보호 | (정상) 날씨 갱신 뒤 `summary.json`의 `날씨 갱신`에서 연도별 기존 `tm` 행 수 전 ≤ 후, 값 다른 행 0, 사본이 `data/lake/work/weather_backup/<run_id>/`에 있음. (실패 재현) 임시 폴더에서 사본 대조 함수에 행 1개를 지운 2026.json을 넣으면 실패 판정 → 복원 뒤 원본과 SHA-256 같음, 종료 코드 1, 예측 파일 없음 |
| 달력 없는 날짜 차단 | `uv run --group model models/predict_daily.py --date 2028-01-03 --no-pull --no-weather` → 종료 코드 1, 메시지에 calendar_day, `P/service_date=2028-01-03/` 없음 |
| 응답마다 기록 | `predict_daily.py --date 2026-12-10 --date 2026-12-11`(12-12 이후 실행). 날짜별 `summary.json`의 `버스 응답 수` = `기록 응답 수`. 독립 확인: `serve_predict.responses()`로 원본에서 노선 버스(정수 `vehId`·`stationSeq`) 1대 이상인 응답 수를 다시 세어 같은지 |
| 확률 0~1 | `SELECT count(*) FROM rows WHERE status='예측' AND (p_raw, p_cal, p_raw_rt, p_cal_rt 중 하나라도 NULL이거나 0~1 밖)` = 0, `status<>'예측' AND (p_cal IS NOT NULL OR p_cal_rt IS NOT NULL)` = 0 |
| 실시간 조건 확률 | `wx_missing = true`인 확률 행에서 `p_raw = p_raw_rt` 전부 성립(결측 규칙이 같으므로). 날짜별 `확률 행 있는 응답 수`가 `summary.json`에 있음 |
| 편 키 대응 | 12-10·12-11 원본을 `trip_logic.replay()`로 재생해 `trip_start` 이벤트의 `(veh_id, trip_no)` 집합을 만든다. rows의 서로 다른 `(str(veh), trip_no)`가 모두 그 집합에 있고, 각 행의 `pred_at`이 같은 `(veh_id, trip_no)`의 `trip_start` 시각 이상·다음 `trip_start` 시각 미만인지 확인. 불일치 0. 날짜별 rows 편 수, replay 편 수, 불일치 수를 적는다 |
| 응답 안 편당 1행 | `SELECT pred_at, trip_key, count(*) c FROM rows GROUP BY ALL HAVING c > 1` = 0행 |
| 예외 로그 0 | 종료 코드 0, `logs/runs/`의 `predict_daily` 실행이 `finished`(crashed·interrupted 없음) |
| 날씨·달력 결측 날짜별 | 두 날짜 `summary.json`에 `날씨 결측 행 수`, `달력 제외 행 수` 키가 있고 rows 집계(`count(*) FILTER (WHERE wx_missing AND status='예측')`, `FILTER (WHERE status='달력 행 없음')`)와 같음. 12-10·12-11 달력 제외 = 0 기대 |
| 자동 검사(`models/checks.py`) | `uv run --group model python -c "import sys; sys.path.insert(0,'models'); import checks; print(checks.constant('<rows.parquet>', ['p_raw','p_cal','p_raw_rt','p_cal_rt','seat_lead','rem_lead','lead_min']))"` → 빈 목록. `min(rem_lead)` ≥ 0(뒤 정류장 값 사용 없음, `rem_t*` 검사와 같은 뜻) |
| 기존 판정 불변 | 바꾸기 전후 `uv run models/serve_predict.py data/raw/2026-12-04.jsonl --from 2026-12-04T17:00 --to 2026-12-04T21:59:59`의 summary가 같음(날씨 파일 갱신 전에 실행하거나, 갱신 뒤면 차이를 날씨 열로 설명) |
| 건너뛰기 | 같은 명령을 `--date` 없이 다시 실행 → 두 날짜 "건너뜀" 출력, `rows.parquet`·`summary.json` SHA-256 전후 같음(미확인(구현 측정), PowerShell `Get-FileHash`) |
| 린트·기존 시험 | `uvx ruff check models/predict_daily.py models/serve_predict.py models/feature_rules.py pipeline/calendar_day.py` 새 오류 0(HEAD의 기존 B905 등 제외). `python -m unittest tests.test_trip_logic` 마지막 줄 `OK` |

## 남은 위험·미확인
- **실시간 조건과 학습 조건의 날씨 차**: 학습은 관측 날씨를 썼고 실시간은 항상 결측이다(선택 10에서 `*_rt`로 판정하기로 함). 결측 날씨 입력에서 모델 성능이 얼마나 떨어지는지는 S-5에서 `p_cal`과 `p_cal_rt`를 비교해 참고로 본다.
- **날씨 갱신이 학습 원천 파일을 덮어쓴다.** `2026.json`을 1월 1일부터 다시 받는다. 기상청 보정으로 과거 값이 바뀌면 대조가 실패해 복원·종료된다. 그때는 사용자가 판단한다(미확인: 보정 빈도). 하루 호출 수는 약 63건(999행/쪽, 7지점, 추정)으로 한도 10,000 안. 수원 외 6개 지점 파일은 보호하지 않는다.
- **일부만 받은 날 재수신 안 됨**: `fetch_history.py:112`의 건너뛰기는 파일의 `end`(요청한 end)로 판정한다. 기상청이 그날 일부 시각만 주면 `end`는 요청값으로 저장돼 다음 실행에서 다시 받지 않는다. 그 시각은 `wx_missing`으로만 드러난다(수정은 범위 밖).
- **결정 0008**: BigQuery를 쓰지 않는 상태가 S-5 뒤에도 이어지면 0008 상태를 "대체됨"으로 바꾸고 새 결정을 쓴다.
- **2027-03 이후 학사 상태**: 아주대 2027 학사일정이 없어 `univ_state`가 "방학"으로 채워진다. 2027-1학기 개강(3월 초 예상) 전에 `university_calendar.jsonl` 추가 필요(source-researcher 몫).
- **2027 사건 열**: 미래 파업 등은 `event_calendar.jsonl`에 없으면 False.
- **중복 응답**: 12-10 21:59대 중복 응답도 행이 생긴다. 제거는 S-4a·S-4에서 한다.
- **편 키 안정성**: `trip_no`는 하루 파일을 처음부터 재생한 순서다. `trip_logic`과의 대응은 12-10·12-11에서만 시험한다. 다른 날 입력 거르기 차이(상태 200 아님 응답에 버스 목록이 있는 경우 등)로 갈라질 수 있다(미확인).
- **하루 행 수·실행 시간**: 미측정(편/일 미확인). 5-3a-3 기록 기준 Bundle 적재 포함 약 30초·3GB로 추정.
- **비용**: us-west1 → PC 송신 하루 약 11MB. 무료 범위 안으로 보이나 미확인(이번에 원문 안 봄).
- **Windows에서 gcloud 호출**: `gcloud`는 `.cmd`라 `shutil.which("gcloud")` 경로로 실행해야 한다(구현 확인).
- **버킷 원본 수정 시각**: rsync가 수정 시각으로 비교하므로 VM이 같은 날 파일을 다시 올리면 다시 받는다. 22:15 1회 업로드라 문제 없을 것으로 봄(미확인).
- 결정 문서는 쓰지 않았다(되돌리기 쉬움: 경로·스크립트). 0008의 BigQuery 계획과 다른 점은 위 기존 사례 표에 적음.
