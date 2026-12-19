# CLAUDE.md

## 프로젝트
지금 기다리는 대중교통을 실제로 탈 수 있을지(정말 오는지, 탈 자리가 있는지)를 탈 확률로 알려 주는 프로젝트. 광역버스 3103(판교→안산)에서 시작해 경기도 광역버스 22노선을 수집한다. 데이터 엔지니어 포트폴리오이자 실사용 목적이다. 목표·구조·고정 제약은 `SPEC.md`, GCP 구성은 결정 0024.

## 개발 방식
- incremental-build 스킬로 진행한다. 기능 목록은 `feature_list.json`, 진행 기록은 `progress.md`. 하위 에이전트는 쓰지 않는다.
- 같은 방식으로 2번 실패하면 멈추고 원인과 대안을 보고한다. `SPEC.md`의 고정 제약만 한계로 본다.
- 설계 선택지는 결정 지점마다 장단점 표로 보이고 사용자가 고르게 한다. 권하는 기준은 같은 자료로 잰 정확도다. 기존 결정·산출물 불변·작업량은 정확도를 낮출 근거가 아니며, 남은 오차의 가장 큰 원인을 줄일 방향을 끝까지 찾는다. 인프라는 역할(수집·전달·보관·서빙·배치)별로 나눈다.
- 보관 문서: `docs/archive/TASKS.md`(12-13까지 계획·근거), `docs/archive/HANDOFF.md`(12-02 기획, 문제 요인·사례), `docs/archive/agent/`(걷어낸 에이전트 구조).

## 기록
빠짐없이, 짧게, 해당 턴 안에 남긴다. 기존 항목은 지우지 않고 상태·내용을 고친다. 인증키·개인정보는 적지 않는다. 근거(오류 원문, 수치, 시각, 커밋)를 함께 적고 모르면 "미확인".
- 문제와 해결(오류, 잘못된 가정, 데이터 이상, Claude 실수): `docs/troubleshooting.md` 표 맨 위 한 줄. 같은 문제는 기존 줄을 고친다.
- 사용자 지적: `docs/user-corrections.md` 맨 위 한 줄.
- 데이터 소스 확인: `docs/data-sources.md`(쓸모없어도 적는다. 새 데이터를 찾기 전에 먼저 본다).
- 분석 결론: `docs/findings.md`. 수 분 이상 걸린 계산: `docs/run-times.md`.
- 설계 결정: `docs/decisions/NNNN-제목.md`(배경, 결정, 이유, 버린 대안, 남은 위험). 바뀌면 옛 문서 상태만 "대체됨".
- 실행 로그(Git 제외): `logs/claude/`(도구), `logs/collect/`(수집기), `logs/runs/`(`pipeline/runlog.py`). `started` 뒤 `finished`·`interrupted`·`crashed`가 없으면 강제 종료.

## 작업 규칙
- 2023-12 이후 정보만 쓰고, 공식 정보와 실제 후기가 충돌하면 후기를 채택한다. 해결책은 기존 사례부터 찾는다.
- 데이터 분석은 결과를 해석한 뒤 다음 단계로 넘어간다.

## 명령
`uv`(Python 3.12). 수집기는 표준 라이브러리만 쓴다.
```powershell
powershell -ExecutionPolicy Bypass -File init.ps1          # 환경 준비·기본 시험
uv run python -m unittest discover -s tests                # 시험
uvx ruff check .                                           # 린트
python collector/collect.py --once --tag test --out <임시 폴더>   # API 1회 확인(실제 데이터와 분리)
uv run --group model models/predict_daily.py --date YYYY-MM-DD    # 예측 기록(gold/prediction_m2)
uv run --group model models/live_label.py --date YYYY-MM-DD       # 실시간 정답(gold/live_label)
uv run pipeline/curate.py stop_visit --month 202601        # silver 변환(월당 약 6분)
uv run tools/build_catalog.py                              # 데이터 카탈로그
uv run tools/run_times.py                                  # 실행 시간 표
uv run --group model models/serving_parity.py              # 학습·서빙 특징 일치(불일치면 exit 1)
# M2 재학습(약 2시간) → data/lake/gold/model/m2/
uv run models/features.py window full && uv run --group model models/lead_time.py lead full && uv run --group model models/train_final.py
docker compose up -d --build                               # 로컬 Kafka·Flink·PostgreSQL·Grafana(포트폴리오용)
```
키는 `.env`의 `DATA_GO_KR_KEY`(Decoding 키).

GCP(`infra/` Terraform, 상태 `gs://transportacle-tfstate`): `cd infra; $env:GOOGLE_OAUTH_ACCESS_TOKEN = gcloud auth print-access-token; terraform plan`. VM 접속은 `gcloud compute ssh collector --zone us-central1-a`. 수집기는 사용자 `VM_USER`의 `~/transportacle`에서 systemd `collector`(`--daily`)로 돌고, 원본은 `data/raw/날짜.jsonl`, Pub/Sub 토픽 `bus-raw`로도 발행한다.

## 데이터
- `data/`는 Git 제외. `data/lake/`는 Medallion(결정 0005): `raw/` 받은 그대로, `silver/stop_visit/` 공통 표, `gold/` 모델·예측·정답, `work/` 임시. 목록은 `docs/data-catalog.md`(`catalog/datasets.yaml`에서 생성, 새 데이터는 여기 추가).
- 공개 금지: `data/past_arrival/`(경기버스정보 약관), `data/gg_seat_history/`의 운행사원ID·차량번호(분석에도 쓰지 않음).
- DuckDB는 세션 시간대가 PC 설정을 따른다. 시각 변환 전에 `SET TimeZone = 'UTC'`.
- 편 판단 규칙(분할·시작·중복 제거)은 `pipeline/trip_logic.py` 한 곳. 사라짐 분석은 수집 공백(`mark_collector_gaps`)을 뺀다.

## 3103번 식별자
| 항목 | 값 |
|---|---|
| 경기도 API `routeId` | `216000107` |
| 국토부 혼잡도 `rte_id` | `41007164` (`sttn_seq`는 0부터, `staOrder`보다 1 작다) |
| 회차점 | `staOrder` 30, 국가기록원성남분원.코이카 `204000199` |
| 안산 방향 승차 정류장 | 31 제2테크노밸리 `204000060`, 32 삼평교 `206000542`, 33 금토천교 `206000543`, 34 화랑공원남편 `206000544` |

## API 주의점
- 경기도 API는 버스가 1대면 `busLocationList`가 객체다. `routeName`은 숫자로 올 수 있다.
- 도착 API `flag`가 `PASS`여도 도착 예측이 빈 값일 수 있다. `WAIT`은 회차지대기. 예측이 있을 때도 빈 값일 때도 있다(12-13 가천대). 서울 정류장도 경기 노선 도착을 준다.
- `queryTime`은 PC 시각과 다르고 API마다 차이가 다르다(약 8초, 43초).
- 혼잡도 API `numOfRows` 1,000은 되고 10,000은 `INVALID_PARAMETER`. 자료 없으면 `NO_DATA_FOUND`. `cgst` 단위·`opr_trntm` 의미 미확인.
- 일일 한도: 경기도 버스위치·도착은 운영계정 기능별 10,000건(12-13 승인, 실호출 위치 1,080·도착 1,100건 모두 정상 확인, F013). 국토부 혼잡도 1,000건, 기상청 ASOS·특일 10,000건.
- `m.gbis.go.kr` 내부 주소는 공식 API가 아니다. 사용자 확인 없이 호출하지 않는다.
- 경기데이터드림(`data.gg.go.kr`, `openapi.gg.go.kr`)은 curl 접속을 차단했다. 우회하지 않는다.
