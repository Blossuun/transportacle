# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트

지도 앱 모방이 아니라 "몇 시쯤 탈 수 있고 확률이 얼마인지"를 예측해 기다릴지 다른 교통편을 탈지 판단하게 하는 프로젝트. 데이터 엔지니어 포트폴리오이자 실사용 목적이다. 첫 대상은 광역버스 3103번(판교→안산)이고, 이후 다른 광역버스와 지하철로 넓힌다.

데이터 소스는 경기도 버스 API(3103번은 경기도 노선), 국토부 혼잡도, 경기데이터드림 이력이다. 현재 지시는 이 파일과 `TASKS.md`가 기준이다. `HANDOFF.md`는 2026-12-02 기획 시점의 보관 문서로, 문제 원인과 요인 목록(파업·무정차·만석 통과 사례)을 참고할 때만 읽는다.

## 진행 방식

작업을 시작할 때 `TASKS.md`부터 본다. 단계별 작업, 완료 기준, 선행 작업, 쓸 스킬과 에이전트가 적혀 있다. 프로젝트 스킬은 `.claude/skills/`, 에이전트는 `.claude/agents/`에 있다.

메인 스레드는 `orchestrator`(`.claude/settings.json`의 `agent`)로 돌며 직접 고치지 않고 담당을 차례로 부른다: `planner`(TASKS.md) → `reviewer` → 사용자 승인 → `designer`(`docs/design/`) → `reviewer` → 사용자 승인 → `implementer` → `reviewer`(분석이면 `result-verifier`도). 반려는 단계당 2회까지, 경량 작업은 설계를 건너뛴다. 에이전트별 쓰기 경로는 `~/.claude/hooks/agent_rules.py`가 정하고 `guard_paths.py`(편집 전)와 `check_records.py`(담당 종료 시 범위 밖 변경·산출물·기록)가 강제한다. 훅은 일반판(`docs/decisions/0010`)이며, 프로젝트별 덮어쓰기는 `.claude/agent-structure.json`(없으면 기본값), 끄기는 그 파일의 `enabled: false` 또는 프로젝트 `agent` 키 제거다. 옛 훅은 `.claude/hooks-old/`에 있다. 중첩 호출은 끈다(`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`). 배경은 `docs/decisions/0009-agent-structure.md`.

이 구성은 고정이 아니다. 작업에 따라 스킬과 역할을 얼마든지 추가·수정·삭제할 수 있으며, 맞는 것이 없으면 기존 것에 억지로 맞추지 말고 새로 제안한다. 추가 기준은 `TASKS.md`의 "운영 방식"을 따른다. 단 `.claude/hooks/`, `.claude/agents/`, `.claude/settings*.json`, `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json`, `.claude/agent-structure.json`은 어느 에이전트도 고칠 수 없으므로 변경안을 제안하고 사용자가 적용한다.

## 기록

빠짐없이, 짧게 남긴다. 자세한 내용은 자동 로그에 맡기고 문서는 훑어보기 쉽게 유지한다. 사용자가 따로 요청하지 않아도 해당 턴 안에 적는다. 코드를 고치거나 도구 오류가 났는데 기록 문서를 고치지 않으면 Stop 훅(`~/.claude/hooks/check_records.py`)이 턴 종료를 한 번 막는다.

- **문제와 해결**: 오류, 차단, 잘못된 가정, 데이터 이상, 놓친 수집, 되돌린 결정이 생기면 `docs/troubleshooting.md`의 맞는 표 맨 위에 **한 줄**을 추가한다. 칸마다 한두 문장을 넘기지 않는다. 같은 문제가 이어지면 새 줄 대신 기존 줄을 고친다. 해결하지 못한 것과 Claude의 실수도 적는다.
- **사용자 지적**: 사용자가 직접 지적해 판단이나 작업 방식을 고치면 `docs/user-corrections.md` 맨 위에 한 줄(지적, 잘못한 것, 고친 것)을 추가한다.
- **데이터 소스**: 포털과 데이터를 확인하면 쓸모가 없어도 `docs/data-sources.md`의 맞는 표에 주소, 내용, 상태를 한 줄로 적는다. 새 데이터를 찾기 전에 이 문서부터 본다.
- **분석 결론**: `docs/findings.md`에 적는다.
- **실행 시간**: 변환·특징·학습처럼 수 분 이상 걸린 계산은 `docs/run-times.md`에 명령, 규모, 시간을 한 줄로 적는다.
- **설계 결정**: 되돌리기 어렵거나 대안을 비교해 고른 결정은 `docs/decisions/NNNN-제목.md`에 배경, 결정, 이유, 버린 대안, 남은 위험으로 적는다. 결정이 바뀌면 옛 문서의 상태만 "대체됨"으로 바꾸고 새 문서를 만든다.
- **실행 로그**: 자동으로 쌓이며 Git에서 제외된다. `logs/claude/`는 Claude 도구 실행(`.claude/hooks/log_tool_use.py`), `logs/collect/`와 `logs/backfill_congestion/`은 수집기 로그, `logs/runs/`는 변환·특징·학습 스크립트 로그(`pipeline/runlog.py`, 걸린 초·최대 메모리·커밋)다. `started` 뒤에 `finished`, `interrupted`, `crashed`가 없으면 강제 종료된 것이고 마지막 줄이 마지막으로 살아 있던 시각이다.
- **근거**: 오류 메시지 원문, 수치, 시각, 커밋 해시를 함께 적는다. 기억으로 채우지 않고 모르면 "미확인"으로 적는다.
- 기존 항목은 지우지 않는다. 상황이 바뀌면 그 항목의 상태와 내용을 고친다.
- 인증키와 개인정보는 적지 않는다.

## 작업 규칙

- 2023-12 이후 정보만 사용하고, 공식 정보와 실제 후기가 충돌하면 후기를 채택한다.
- 해결책을 고민할 때 기존 사례부터 찾는다.
- 데이터 분석은 결과를 해석한 뒤 다음 단계로 넘어간다.
- 확인하지 못한 내용은 "미확인"으로 적는다.

## 명령

의존성은 `uv`(`pyproject.toml`, `uv.lock`)로 관리하고 Python은 3.12로 고정한다(`.python-version`). 수집기는 표준 라이브러리만으로도 돌고, Kafka·PostgreSQL 연결과 lake 변환·카탈로그(DuckDB, PyArrow, PyYAML)에 패키지가 필요하다. 린트는 ruff(`pyproject.toml`의 `[tool.ruff]`, `uvx ruff check .`)다. 특징 표를 만들면 `models/checks.py`가 자동 검사하고(값이 하나뿐인 열, 뒤 정류장 값 사용, 학습·평가 AUC 차), `pipeline/curate.py check`는 silver 품질을 검사한다.

```powershell
# 파이프라인 전체 (Kafka, PostgreSQL, Grafana, 수집기, 적재기). Grafana는 http://localhost:3000
docker compose up -d --build
docker compose logs -f collector loader

# Flink 잡 제출(JobManager 재시작 후에도 필요). 웹 UI는 http://localhost:8081
docker compose up flink-submit

# 판단 규칙 시험 (data/raw가 있으면 실제 기록으로도 시험)
python -m unittest tests.test_trip_logic

# 로컬 가상환경
uv sync

# 실시간 수집: 당일 16:00~22:00, 60초 간격. 시작 전이면 기다리고 종료 시각이 지났으면 바로 끝난다
python collector/collect.py --tag 준법투쟁

# 3103번 안내표(docs/3103-guide.md) 다시 만들기
python analysis/bus_guide.py

# API 1회 호출로 동작 확인 (--out으로 실제 데이터와 분리)
python collector/collect.py --once --tag test --out <임시 폴더>

# 과거 혼잡도: 최근 날짜부터 수집, 받은 날짜는 건너뜀, 기본 800건에서 멈춤
python collector/backfill_congestion.py --start 2026-10-28 --end 2026-11-01 --limit 10

# 과거 자료 받기 (data/lake/raw/, 받은 파일은 건너뜀): holidays | weather | seoul <OA-ID>
uv run collector/fetch_history.py seoul OA-12914

# silver stop_visit 만들기 (월당 약 6분) / 데이터 카탈로그 다시 만들기
uv run pipeline/curate.py stop_visit --month 202601
uv run tools/build_catalog.py

# 모델 비교·보정 실험(절차는 .claude/skills/run-experiment) / 실행 시간 표 다시 만들기(logs/runs → docs/run-times.md)
uv run --group model models/compare.py val m1
uv run tools/run_times.py
# 학습·서빙 특징 일치 비교(5-3a-4, 불일치가 있으면 종료 코드 1)
uv run --group model models/serving_parity.py

# 최종 실시간 모델(M2) 재학습·저장 → data/lake/gold/model/m2/ (약 2시간)
uv run models/features.py window full && uv run --group model models/lead_time.py lead full && uv run --group model models/train_final.py
```

키는 `.env`에서 읽는다(`.env.example` 참고). 현재 수집기는 `DATA_GO_KR_KEY`(Decoding 키)만 사용한다.

## 구조

- `collector/collect.py`: 경기도 버스위치(노선 전체)와 버스도착(제2테크노밸리 정류장) API의 원본 응답을 해석하지 않고 `data/raw/날짜.jsonl`에 쌓는다. 요청·수신 시각과 `tag`(특이일 표시)를 함께 저장한다.
- `collector/backfill_congestion.py`: 국토부 노선별 혼잡도를 `data/congestion/41007164/YYYYMMDD.json`에 하루 1개씩 저장한다. `collect.py`의 `load_key`, `ROOT`, `KST`를 가져다 쓴다. 60일이 지난 빈 날짜는 빈 파일로 저장해 다시 묻지 않고, 최근 빈 날짜는 다음 실행 때 다시 조회한다.
- `data/`는 Git에서 제외된다. `data/past_arrival/3103/`은 경기버스정보에서 받은 기록으로, 약관상 상업적 이용과 무단 배포가 금지되므로 공개하지 않는다.

- `data/gg_seat_history/`: 경기데이터드림 2026년 1~10월 원본 zip과 3103번 추출본. `3103.csv`는 카드태그 시각과 잔여좌석, `operation_3103/`은 편별 정류장 도착·출발 시각(CP949). 운행사원ID와 차량번호가 있으므로 공개하거나 분석에 쓰지 않는다.
- `data/calendar/holidays.json`, `data/weather/asos_119_2026.json`: 공휴일과 수원 시간별 날씨(초기 분석용. 이후 자료는 `data/lake/`).
- `data/lake/`: Medallion 구조(`docs/decisions/0005-data-model.md`). `raw/`는 받은 그대로(bronze), `silver/stop_visit/service_month=YYYYMM/`은 과거·실시간 공통 표준 표, `manifest.jsonl`은 받은 파일의 출처와 해시, `work/`는 변환용 임시 파일. 데이터 목록과 수치는 `docs/data-catalog.md`(`catalog/datasets.yaml`에서 생성). 새 데이터를 받으면 `catalog/datasets.yaml`에 추가하고 카탈로그를 다시 만든다.
- DuckDB는 세션 시간대가 PC 설정을 따른다. 시각 변환 전에 `SET TimeZone = 'UTC'`를 한다.

- `compose.yaml`: Kafka(KRaft 단일 노드), PostgreSQL, Grafana, 수집기, 적재기. 포트는 `127.0.0.1`에만 연다. 컨테이너 안에서 Kafka 주소는 `kafka:19092`, PC에서는 `localhost:9092`.
- 수집기는 `KAFKA_BOOTSTRAP`이 있으면 원본을 `bus.raw.location`, `bus.raw.arrival` 토픽에도 보낸다. `--daily`는 종료하지 않고 매일 같은 시간대를 수집한다. 키는 환경 변수 `DATA_GO_KR_KEY`가 우선이다.
- `pipeline/load_postgres.py`: Kafka를 읽어 `db/init.sql`의 `raw_response`, `bus_location`, `bus_arrival`에 적재한다. 같은 메시지를 다시 읽어도 결과가 같다.
- `flink/jobs/trip_events.py`: `bus.raw.location`을 읽어 차량별 편 시작·정류장 통과·사라짐·재등장 이벤트를 `bus.trip.events`로 낸다. 판단 규칙은 Flink에 의존하지 않는 `pipeline/trip_logic.py`에 있고, `trip_logic.replay()`로 같은 결과를 오프라인에서 낼 수 있다. 결과는 적재기가 `trip_event` 테이블(`db/002_trip_event.sql`)에 넣는다.
- 사라짐 이벤트에는 수집기가 멈춘 구간도 섞인다. 분석은 뷰 `trip_event_checked`의 `collector_gap = false`만 쓴다(오프라인은 `trip_logic.mark_collector_gaps`). 기존 DB에는 `docker compose exec postgres psql -U transportacle -d transportacle -f /docker-entrypoint-initdb.d/02-trip_event.sql`로 뷰를 만든다.
- 구성과 버전을 고른 이유는 `docs/decisions/0002`~`0004`. 조회 API는 아직 없다.

## 3103번 식별자

| 항목 | 값 |
|---|---|
| 경기도 API `routeId` | `216000107` |
| 국토부 혼잡도 `rte_id` | `41007164` (국토부 버스노선 API에서 `rte_no` 3103으로 확인) |
| 회차점 | `staOrder` 30, 국가기록원성남분원.코이카 `204000199` |
| 안산 방향 승차 정류장 | 31 제2테크노밸리 `204000060`, 32 삼평교 `206000542`, 33 금토천교 `206000543`, 34 화랑공원남편 `206000544` |

혼잡도 API의 `sttn_seq`는 0부터 시작해 `staOrder`보다 1 작다.

## API 주의점

- 경기도 API는 버스가 1대면 `busLocationList`가 배열이 아니라 객체다. `routeName`은 숫자로 올 수도 있다.
- 도착 API의 `flag`가 `PASS`여도 도착 예측이 빈 값일 수 있다. `WAIT`(회차지대기)의 실제 동작은 미확인이다.
- 응답의 `queryTime`은 PC 시각과 다르고 API마다 차이도 다르다(관측값 약 8초, 43초).
- 혼잡도 API는 `numOfRows` 1,000은 되고 10,000은 `INVALID_PARAMETER`다. 자료가 없으면 `NO_DATA_FOUND`를 반환한다. `cgst`의 단위와 `opr_trntm`의 정확한 의미는 미확인이다.
- 일일 호출 한도(포털 표기, 개발계정): 경기도 버스위치·도착과 국토부 혼잡도 1,000건, 기상청 ASOS와 특일 정보 10,000건.
- `m.gbis.go.kr`의 내부 주소는 공식 API가 아니며, 추가 호출이 권한 검사에서 거부된 적이 있다. 사용자 확인 없이 호출하지 않는다.
- 경기데이터드림(`data.gg.go.kr`, `openapi.gg.go.kr`)은 curl 접속을 보안 정책으로 차단했다. 우회하지 않는다.

## 개발 방식
- 이 프로젝트는 incremental-build 스킬로 진행한다. 개발 요청을 받으면 그 스킬을 따른다
- 한 세션에 기능 하나. 기능 목록은 feature_list.json, 진행 기록은 progress.md. 목표·제약은 SPEC.md
- `TASKS.md`는 2026-12-13까지의 계획·근거 보관 문서다. 남은 작업의 기준은 feature_list.json이다
- 하위 에이전트는 쓰지 않는다
- 같은 방식으로 2번 실패하면 멈추고 원인 분석과 대안을 보고한다
- SPEC.md의 고정 제약만 한계로 본다

## 검증 명령
- 환경 준비·기본 시험: `powershell -ExecutionPolicy Bypass -File init.ps1`
- 시험: `uv run python -m unittest discover -s tests`
- 린트: `uvx ruff check .`
