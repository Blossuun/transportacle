# 로그 이벤트 사전

로그 형식(결정 0026 보강 O1). 새 이벤트를 만들면 이 표에 먼저 적는다. 사람과 AI가 로그를 읽고 집계할 때 이 문서를 기준으로 한다.

## 공통 필드 (모든 줄)
| 필드 | 뜻 |
|---|---|
| `at` | 기록 시각(KST, 밀리초) |
| `level` | INFO·WARNING·ERROR. Cloud Logging `severity`로 옮겨진다 |
| `event` | 아래 이벤트 이름 |
| `service` | 로거 이름(수집기 `collect`, 배치는 `job`) |
| `version` | 수집기: 실행 중인 `collect.py`의 sha256 앞 12자. 배치: `commit` |
| `run_id` | 프로세스 하나의 실행 ID(`시작시각-pid`). 배치는 `logs/runs`의 `run_id` |
| `pid` | 프로세스 ID |

## 추적 키
- 요청 하나는 `(api, requested_at)`로 끝까지 따라간다: 수집기 `request` 로그 ↔ 원본 줄(`data/raw/날짜.jsonl`) ↔ Pub/Sub 메시지 속성 ↔ 보관 파일(`pubsub/bus-raw/`) ↔ 예측 행(`pred_at`).
- 원본은 요청 시각을 분 단위로 묶어 중복을 정리한다(`trip_logic.drop_duplicate_polls`, 키 `api`·`requested_at[:16]`).

## 수집기 (`logs/collect/날짜.jsonl`, Cloud Logging `log_id("collector_json")`)
| 이벤트 | 수준 | 언제 | 주요 필드 |
|---|---|---|---|
| `started` | INFO | 수집 창 시작 | start, end, interval, tag, out |
| `waiting` | INFO | 창 시작 전 10분마다(살아 있음 신호, P1 "로그 없음"의 근거) | |
| `request` | INFO/ERROR | 요청 한 건의 최종 결과 | api, requested_at, status, resultCode, kind(없음·retry·client·result_code), attempts, error, elapsed_ms, 실패면 body 앞 500자 |
| `retry` | WARNING | 재시도 직전 | api, requested_at(직전 시도), attempt, status, error |
| `gap` | WARNING | 예정 시각보다 한 주기 이상 늦게 수집 | expected, late_seconds |
| `finished` | INFO | 수집 창 끝 | collected, failed |
| `missed_window` | WARNING | `--daily` 없이 창이 지난 뒤 실행 | start, end |
| `once` | INFO | `--once` 실행 | tag, out |
| `interrupted` | WARNING | Ctrl+C | |
| `crashed` | ERROR | 처리 안 된 예외 | traceback |
| `pubsub_ready` | INFO | 발행기 준비(프로세스 시작마다) | topic |
| `pubsub_publish_failed` | ERROR | 발행 실패, 보류 파일에 추가 | api, requested_at, error, pending, oldest_requested_at |
| `pubsub_resent` | INFO | 보류분 재발행 완료, 보류 파일 삭제 | resent |
| `pubsub_resend_partial` | WARNING | 재발행 중 실패, 못 보낸 줄만 남김 | resent, pending, oldest_requested_at, error |
| `pubsub_pending` | WARNING | 창 끝에 보류분이 남음 | pending, oldest_requested_at |
| `pubsub_counts` | INFO | 창 끝 발행 집계 | published, failed, resent |
| `kafka_connected`·`kafka_delivery_failed` | INFO/ERROR | 로컬 Kafka(포트폴리오용) | |

## 배치 (`logs/runs/날짜.jsonl`, `pipeline/runlog.py`)
| 이벤트 | 언제 | 주요 필드 |
|---|---|---|
| `started` | 작업 시작 | job, run_id, params, argv, commit |
| `finished`·`interrupted`·`crashed` | 작업 끝 | seconds, peak_mb, 작업별 notes. `started` 뒤 셋 다 없으면 강제 종료 |

## 저널 (`log_id("journald")`)
systemd·커널 메시지. 알림에 쓰는 것: `collector.service` 종료·재시작, 커널 `Out of memory`. 수집기 진행 표시줄은 터미널에서만 찍는다(systemd에서는 `data/progress/collect.txt`만 갱신).
