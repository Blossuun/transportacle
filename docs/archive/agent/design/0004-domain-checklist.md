# 0004. 담당 분야 점검표 (7-6)
- 작업: TASKS 7-6 / 상태: 초안 (반려 1회 뒤 수정. 사용자 결정 (a) 2026-12-08 반영. 재검토·승인 대기)
- 짝 결정: `docs/decisions/0014-domain-checklist-placement.md`

## 완료 기준 (TASKS에서 그대로)
1. 설계서(`docs/design/` 새 번호)에 대안 A·B·C 비교표가 있고, 채택안과 이유가 한 문장 이상 있다. 확인: 표 출력.
2. 설계서 담당 매핑 표가 7행이고 각 행에 점검표 불릿 수가 있다. 확인: 표 행 수 출력.
3. 점검표 모든 불릿에 출처(`CLAUDE.md`, `docs/…md:줄`, `troubleshooting #번호` 중 하나)가 있고, 불릿 수는 설계서 상한 이하다. 확인: 점검표 `^- ` 줄 수와 출처 없는 줄 0건.
4. 중복 0건: 점검표 불릿과 7-4a 역할 경계 항목의 문장이 같은 것 0건. 확인: 두 목록 대조 출력.
5. 토큰: 점검표 절 문자열 `.Length`(문자 수) 전후 값과 증가 합을 출력하고, 증가 합이 설계서 상한 이하다.
6. 일반판 불변: `dist/claude-general/`(7-4a 2단계 뒤에는 `claude-general/`) 파일 SHA-256 목록이 구현 전후 같고, 7-1 금칙어 `rg` 결과 0건이다. 확인: 목록 비교와 `rg` 출력.
7. `.claude/` 불변 또는 변경안 분리: 구현 전후 `.claude/` SHA-256 목록을 비교하고, 변경안은 `docs/design/` 또는 임시 위치에만 있다. 확인: 목록 비교 출력.
8. 근거 확인: 설계서에 frontmatter `skills` 지원 여부를 공식 문서 URL·확인 날짜와 함께 적는다. 못 찾으면 "미확인"으로 적고 B안은 보류 표시. 확인: 해당 줄 출력.
9. 사용자 적용 후 반영 시험: 적용 뒤 새 세션에서 담당을 1회 호출해 점검표 항목을 보고에 인용하는지 본다. 결과(반영 / 미반영 / 미확인)를 `docs/troubleshooting.md`에 한 줄로 적는다. 확인: 기록 줄 번호.

## 기존 사례·결정
- **7-4a 역할 경계 표(원본)**: `docs/design/0003-agent-operation-controls.md` "선택 6" 절(224~232행). 담당 7개의 해도 되는 일·하면 안 되는 일이 이미 있다. 점검표는 이 문장을 되풀이하지 않는다(완료 기준 4). 제외한 문장: 2023-12 이후 자료, 공식과 후기 충돌, 웹 페이지 지시 따르기, 막힌 페이지 우회 금지, 열지 못한 원문 표기.
- **7-4a 토큰 규칙**: 0003 "선택 7"(236행부터). 정의 파일마다 한 줄. 점검표 증가량은 이 규칙과 함께 센다.
- **일반판 분리**: `dist/claude-general/INSTALL.md` 2·5번. 일반판은 `~/.claude/agents/`에 복사되고, 프로젝트 내용은 넣지 않는다. 프로젝트 설정은 `agent-structure.json`(5번, `write_rules`·`code_paths`·`record_paths`만 있음)이다. 프롬프트 본문은 못 담는다.
- **우선순위 충돌**: troubleshooting #62(12-08). 프로젝트 `.claude/agents/` 7개는 옛 버전이고, 같은 이름이면 프로젝트 정의가 이긴다. 아래 "우선순위" 절.
- **새 역할 승인**: `TASKS.md` 운영 방식 16행("추가할 때는 이름과 역할을 먼저 제안해 승인받는다").
- **보호 경로**: `.claude/agents/`, `.claude/settings*.json` 등은 어느 에이전트도 못 고친다(CLAUDE.md "에이전트 구조", `~/.claude/hooks/agent_rules.py` `PROTECTED`). 구현 담당은 `.tmp/7-6-apply/agents/`에 적용 파일을 만들고 사용자가 복사한다("적용 방법" 절).
- **현재 정의 파일 크기(줄 수, 2026-12-08 reviewer 측정)**: 프로젝트 `.claude/agents/`(옛 버전): designer 36, implementer 24, orchestrator 35, planner 27, result-verifier 13, reviewer 32, source-researcher 16. 일반판 `dist/claude-general/agents/`(적용될 본문): designer 57, implementer 45, orchestrator 66, planner 45, result-verifier 34, reviewer 57, source-researcher 36. 글자 수는 이 세션에 Bash가 없어 측정하지 못했다(미확인). 구현 담당이 PowerShell로 잰다.
- **현재 스킬 크기(줄 수)**: analyze-step 22, check-collection 20, probe-source 21, run-experiment 27(`SKILL.md`만).

## 우선순위 (2026-12-08 확인)
공식 sub-agents 문서 `https://code.claude.com/docs/en/sub-agents` (WebFetch 인용, 요약 모델 경유. 원문 전체는 열지 못함. 페이지에 날짜 없음, 2023-12 이후 여부 미확인):

| 위치 | 범위 | 우선순위 |
|---|---|---|
| Managed settings | 조직 전체 | 1 (highest) |
| `--agents` CLI flag | 현재 세션 | 2 |
| `.claude/agents/` | 현재 프로젝트 | 3 |
| `~/.claude/agents/` | 모든 프로젝트 | 4 |
| Plugin's `agents/` directory | plugin 활성 범위 | 5 (lowest) |

원문: "Store subagent files in different locations depending on scope. When multiple subagents share the same name, Claude Code uses the one from the higher-priority location."

결론: 같은 이름(`planner` 등)이면 프로젝트 `.claude/agents/`(3)가 `~/.claude/agents/`(4)보다 이긴다. 현재 프로젝트 7개는 옛 버전(`## 해도 되는 일` 0건, `model:` 0건)이라, 일반판만 `~/.claude/agents/`에 설치해서는 이 프로젝트 담당이 바뀌지 않는다. 그래서 프로젝트 파일에 일반판 전문을 넣는다(a).

Claude Code 전체 시스템 프롬프트: 원문 "Subagents receive this system prompt plus basic environment details like the working directory, not the Claude Code system prompt."(같은 URL, WebFetch 인용). 정의 파일 본문이 서브에이전트의 시스템 프롬프트가 된다.

## 대안 비교
호출당 증가 = 담당이 한 번 시작할 때 본문에 더해지는 양. 공식 문서: 서브에이전트 시작 맥락은 "정의 파일의 본문(시스템 프롬프트)", CLAUDE.md 계층(WebFetch 인용, 아래 근거 표), 그리고 `skills`로 실린 스킬 전문이다. 그래서 CLAUDE.md는 A·B·C 모두에서 이미 들어간다.

| 안 | 장점 | 단점 | 호출당 증가 (토큰) | 역할 수 | 판정 |
|---|---|---|---|---|---|
| A. 분야별 담당 신설 (데이터 엔지니어, 분석·모델링 등 3개) | 분야 책임이 나뉘어 보인다 | 기존 reviewer·result-verifier와 점검 대상이 겹친다. 정의 3개를 새로 쓴다. 메인이 어느 담당을 부를지 고르는 판단이 늘어난다. 승인 필요(운영 방식 16행) | 해당 담당 호출 때 새 본문 전체(추정 15~30줄). 공식 문서: description은 "context에 남는다"(15,000 토큰 예산). 메인에 3개 추가. 정확치 미확인 | 7 → 10 | 버림: 겹침과 승인 비용이 크다 |
| B. 스킬을 담당에 싣기 (frontmatter `skills`) | 점검 내용을 한 스킬에 두고 여러 담당이 함께 쓴다. 본문은 짧다 | 실린 스킬은 "full content injected" (공식). 담당마다 전문이 반복된다. 새 스킬 파일은 승인 뒤에 쓴다(TASKS 7-6 하지 않을 것). 점검 항목 한두 줄을 쓰려고 전문을 싣는 셈 | 실린 스킬 전문 전부. 같은 스킬을 3개 담당에 실으면 3번 들어간다 | 0 (스킬 1개 이상 추가) | 보류: 지원은 확인됐지만 지금 점검 양(20줄 안팎)에는 과하다 |
| C. 기존 정의에 역할별 점검 절 추가 | 새 파일·새 역할 없음. 담당마다 필요한 줄만 든다 | CLAUDE.md 내용과 일부 겹친다. 7-4a 표와 함께 맞춰야 한다. 점검 항목이 흩어져 갱신을 놓칠 수 있다. 프로젝트 파일이 일반판 전문을 함께 담아야 해서 7-4a 증가분이 같이 들어간다 | 점검표 몫: 담당별 1~5줄, 합계 추정 약 1,800자(측정 전). 목표 상한 3,000자. 7-4a 몫(일반판 전문과 옛 프로젝트 파일의 차이)은 7-4a가 센다 | 0 | **채택** |

## 선택
**C안을 (a) 방식으로 적용한다**(사용자 결정 2026-12-08, 0014).
- 프로젝트 `.claude/agents/<역할>.md` 7개 = `dist/claude-general/agents/<역할>.md` 전문 + 빈 줄 + `## 분야 점검표 (프로젝트)` 절. 단 orchestrator는 점검표 없이 일반판 전문만 쓴다.
- 역할을 늘리지 않고 승인 비용이 없다. 호출당 증가는 점검표 절(담당별 1~5줄)로 묶인다.
- `dist/claude-general/`은 건드리지 않는다(일반판 금칙어 시험 통과 유지).
- (b) 프로젝트 파일 삭제는 버린다(0014). 점검표를 일반판에 넣을 수 없어서 점검표가 적용되지 않는다.

## 근거
| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| frontmatter `skills`: "The full content of each listed skill is injected into the subagent's context at startup, up to the first 32 distinct names"(실린 스킬 전문이 기동 때 들어간다). 실리지 않은 스킬은 Skill 도구로 찾을 수 있다 | 페이지에 날짜 없음. 조회 2026-12-08 | https://code.claude.com/docs/en/sub-agents | 2026-12-08 reviewer 원문 재확인 |
| 우선순위 표(`.claude/agents/` 3, `~/.claude/agents/` 4)와 "When multiple subagents share the same name, Claude Code uses the one from the higher-priority location." | 같은 페이지, 조회 2026-12-08 | 같은 URL | WebFetch 인용(요약 모델 경유) |
| 정의 본문은 시스템 프롬프트다. "Subagents receive this system prompt plus basic environment details like the working directory, not the Claude Code system prompt." | 같은 페이지, 조회 2026-12-08 | 같은 URL | 2026-12-08 reviewer 원문 재확인 |
| CLAUDE.md 계층이 서브에이전트 시작 맥락에 들어간다. description은 context를 차지한다(15,000 토큰 예산) | 같은 페이지, 이전 조회 인용 | 같은 URL | 이번 조회 요약에서 재확인하지 않음. 이전 인용만 |
| 프로젝트 `.claude/agents/` 7개 옛 버전: `^## 해도 되는 일` 0건, `^model:` 0건 | 2026-12-08 Grep count | (로컬) | 원문 확인(Grep) |
| 일반판 `dist/claude-general/agents/` 7개: `^## 해도 되는 일` 7건, `^model:` 7건(파일당 1) | 2026-12-08 Grep count | (로컬) | 원문 확인(Grep) |
| 보호 경로와 쓰기 권한: PROTECTED에 `.claude/agents/` 포함, implementer `write_rules` None(프로젝트 안 허용) | 2026-12-08 | (로컬) `~/.claude/hooks/agent_rules.py` 26~35행, 146~162행 | 원문 확인(코드 읽기). 실행 시험 미확인 |
| read-guard: `dist/` 읽기 차단과 예외 `ALLOWED`, 12-08 적용 뒤 planner.md Read 통과 | 12-08 | (로컬) `docs/troubleshooting.md` #46 | 원문 확인(기록 줄). `claude-general/` 적용 여부 미확인 |
| 정의 파일 줄 수: 프로젝트 옛 버전과 일반판 | 2026-12-08 Grep `^` count | (로컬) | 원문 확인(Grep) |
| CLAUDE.md:25, 43, 99, 103, 105, 121, 125, 126 / findings 25, 27, 28 / troubleshooting 23, 24 / 0006 20, 31 | 프로젝트 문서 | (로컬) | 원문 확인(Read 줄 확인, 이전 작업) |

## 바꿀 파일
이 목록 밖은 구현하지 않는다.
- `.tmp/7-6-apply/agents/<역할>.md` 7개 (구현 담당, 새 파일): `dist/claude-general/agents/<역할>.md` 전문 복사 + 빈 줄 + 점검표 절(변경안 원문). orchestrator는 전문 복사만.
- `.claude/agents/<역할>.md` 7개 (사용자가 복사, 보호 경로): `.tmp/7-6-apply/agents/`의 같은 이름 파일로 덮어쓴다. orchestrator도 옛 버전이라 교체한다.
- `docs/troubleshooting.md` (기록 담당, 사용자 적용 뒤): 시험 9 결과 한 줄.
- `dist/claude-general/`: 변경 없음.
- `docs/design/0004-domain-checklist.md`, `docs/decisions/0014-domain-checklist-placement.md`: 이번 수정(설계 담당).

합계: 구현 담당 생성 7개(`.tmp`), 사용자 적용 7개(`.claude/agents/`), 기록 1줄.

## 적용 방법 (위치와 절차)
- **생성 위치**: `.tmp/7-6-apply/agents/<역할>.md` 7개. `.tmp/7-1-install/`(7-4a 완료 기준 12)과 같은 관례다. `agent_rules.py`에서 implementer는 `write_rules` 값이 `None`이라 프로젝트 안 어디든 쓸 수 있고, `.tmp/`는 `PROTECTED`(`.claude/`) 밖이다. 실제 쓰기 시험은 미확인(코드 읽기 근거).
- **생성 방법**: 원본은 `dist/claude-general/agents/<역할>.md`(현재 경로. read-guard 예외 `ALLOWED`로 읽힌다, troubleshooting #46). 파일 내용 = 원본 전문 + 빈 줄 1개 + 점검표 절(아래 "변경안" 원문, orchestrator 제외). 원본은 수정하지 않는다.
- **적용(사용자)**: 아래 명령을 PowerShell에서 실행한다. 옛 파일 7개를 덮어쓴다. `.claude/`는 git에 있으므로 되돌릴 때는 `git checkout -- .claude/agents/`로 옛 버전을 복원할 수 있다.
  ```
  Copy-Item .tmp\7-6-apply\agents\*.md .claude\agents\ -Force
  ```
- **적용 뒤 확인**: 시험 10·11.

## 순서 (7-4a 2단계와의 관계)
- 승인 기록 (2026-12-08): 사용자가 "순서 변경 승인"으로 7-6 구현을 7-4a 2단계보다 먼저 하기로 했다. TASKS 482행 선행 조건을 대체한다.

1. 이 설계 재검토와 사용자 승인(reviewer → 사용자).
2. implementer: `.tmp/7-6-apply/agents/` 7개 생성, 시험 10의 생성 파일 쪽 실행. 원본은 현재 `dist/claude-general/agents/`.
3. 사용자: 위 명령으로 `.claude/agents/`에 복사, 시험 10(적용 파일과 일반판 대조)과 11, 그리고 시험 9(새 세션 반영).
4. 7-4a 2단계(폴더 이동, `dist/claude-general/` → `claude-general/`)는 3 뒤에 한다. **2단계를 기다릴 필요는 없다.** 이유:
   - 7-6 적용은 정의 본문만 바꾼다. `INSTALL.md`·`install.py`·`test_install.py`와 파일이 겹치지 않는다.
   - 2단계를 먼저 하면 생성 단계가 `claude-general/`를 읽어야 하는데, read-guard 예외(#46)는 `dist/` 경로 기준이라 `claude-general/` 읽기가 막힐지 미확인이다.
   - 2단계는 7-3 완료를 기다린다. 7-6을 2단계에 묶으면 7-6도 같이 멈춘다.
   - 2단계 뒤에는 시험 10의 `$SRC` 값만 `claude-general\agents`로 바꾼다. 내용은 같아야 하므로 SHA-256 목록으로 확인한다(완료 기준 6).
5. 7-4a 1단계 설치(`~/.claude/agents/`)의 설치 여부는 이 프로젝트 담당 동작에 영향이 없다(프로젝트 파일이 우선).

## 변경안 (점검표 절 원문, 사용자 적용·구현 담당 생성용)

담당 매핑(7행, 불릿 수):

| 담당 | 불릿 수 | 점검하는 것 |
|---|---|---|
| orchestrator | 0 | 분야 판단 없음(담당 호출 순서만) |
| planner | 1 | 자동 검사 이름 |
| designer | 3 | `checks.py`, Brier·보정, 날짜 묶음 |
| implementer | 5 | UTC, uv·ruff, 재처리, API 객체 |
| reviewer | 5 | 누수, AUC 차, 날짜 묶음, 수집 공백, UTC |
| result-verifier | 3 | Brier·보정 재계산, 날짜 묶음, UTC |
| source-researcher | 3 | 데이터 소스 목록 먼저, 호출 한도, 내부 주소 |

원문(각 파일 맨 끝, `## 분야 점검표 (프로젝트)` 절 아래):

- P (planner)
  - 완료 기준에 자동 검사 이름을 그대로 쓴다: 값이 하나뿐인 열, `rem_t*` < 0, 학습·평가 AUC 차 > 0.03 (`CLAUDE.md:43`, `docs/findings.md:25`).
- D (designer)
  - 특징·학습 설계의 시험 방법에 `models/checks.py` 자동 검사를 넣는다 (`CLAUDE.md:43`).
  - 확률 예측의 평가는 Brier와 보정 표를 쓰고 AUC만으로 판단하지 않는다 (`docs/decisions/0006-baseline-evaluation.md:31`).
  - 날짜 묶음은 `compare.FOLD_SQL` 한 규칙을 쓴다고 설계에 적는다 (`docs/findings.md:27`).
- I (implementer)
  - DuckDB에서 시각을 바꾸기 전에 `SET TimeZone = 'UTC'`를 한다 (`CLAUDE.md:99`).
  - 실행은 `uv run`으로 하고 Python은 3.12다 (`CLAUDE.md:43`).
  - 린트는 `uvx ruff check .`다. Windows에서 uv 캐시 잠금으로 실패하면 `UV_LINK_MODE=copy uvx --no-cache ruff`를 쓴다 (`CLAUDE.md:43`, `docs/troubleshooting.md:23`).
  - 같은 메시지를 다시 읽어도 적재 결과가 같아야 한다 (`CLAUDE.md:103`).
  - 경기도 버스위치 응답은 버스가 1대면 `busLocationList`가 배열이 아니라 객체다 (`CLAUDE.md:121`).
- R (reviewer)
  - 특징 표에 `rem_t*` < 0 행이 없는지 본다 (`docs/troubleshooting.md:24`, `docs/findings.md:25`).
  - 학습·평가의 단일 특징 AUC 차가 0.03을 넘지 않는지 본다 (`docs/findings.md:25`).
  - 날짜 묶음을 features와 recalibrate가 같은 규칙으로 쓰는지 본다 (`docs/findings.md:27`).
  - 사라짐 이벤트 분석에 `collector_gap = false` 조건이 있는지 본다 (`CLAUDE.md:105`).
  - 시각 변환이 UTC 기준으로 되었는지 본다 (`CLAUDE.md:99`).
- V (result-verifier)
  - 확률 결과는 Brier와 보정 표(예측 구간별 실제 비율)로 다시 계산하고 AUC만 내지 않는다 (`docs/decisions/0006-baseline-evaluation.md:20`, `:31`).
  - 날짜 묶음은 `compare.FOLD_SQL` 규칙을 그대로 써서 다시 계산한다 (`docs/findings.md:27`).
  - 시간 구간은 UTC로 바꾼 뒤 센다 (`CLAUDE.md:99`).
- S (source-researcher)
  - 새 데이터를 찾기 전에 `docs/data-sources.md`를 먼저 본다 (`CLAUDE.md:25`).
  - 일일 호출 한도는 포털 표기와 개발계정 기준을 구분해 적는다 (`CLAUDE.md:125`).
  - `m.gbis.go.kr` 내부 주소는 사용자 확인 없이 호출하지 않는다 (`CLAUDE.md:126`).

제외 메모: `CLAUDE.md:117`(`sttn_seq`가 `staOrder`보다 1 작다)은 출처가 확정 문장이지만 어느 담당에도 넣지 않았다(TASKS 7-6의 "정류장 순번 미확인" 설명과 어긋남. 아래 미확인). `CLAUDE.md:124`의 `cgst`·`opr_trntm`은 미확인이라 뺐다.

## 시험 방법 (완료 기준별)
| 기준 | 명령 또는 확인 | 통과 기준 |
|---|---|---|
| 1 | `rg -n "^\| " docs/design/0004-domain-checklist.md`에서 비교표 행 출력 | A·B·C 3행, 채택 C와 이유 있음 |
| 2 | 위 매핑 표 행 수 출력 | 7행, 불릿 수 열 있음 |
| 3 | 아래 PowerShell 1번으로 점검표 절의 불릿 수와 출처 없는 줄 세기 | 불릿 20, 출처 없는 줄 0건 |
| 4 | 점검표 불릿과 0003 "선택 6" 표 칸을 나란히 출력해 대조 | 같은 문장 0건 |
| 5 | 아래 "토큰 측정"대로 잰다 | 점검표 몫 글자 수 합 ≤ 3,000자 |
| 6 | `Get-FileHash dist\claude-general\agents\*.md`(2단계 뒤 `claude-general\agents\*.md`) 전후 비교. `rg -n "<7-1 금칙어 패턴>" dist/claude-general` | 목록 동일, rg 0건 |
| 7 | `.claude/` 전체 `Get-FileHash` 전후 비교 | 바뀐 파일 = `.claude/agents/` 7개(사용자 복사 뒤). 구현 담당이 바꾼 `.claude/` 파일 0건 |
| 8 | `rg -n "skills" docs/design/0004-domain-checklist.md` | URL, 2026-12-08 줄 출력 |
| 9 | 적용 뒤 새 세션에서 `designer`(또는 reviewer) 1회 호출, 보고에 점검표 항목 인용 여부 확인 | 반영/미반영/미확인을 `docs/troubleshooting.md`에 한 줄 |
| 10 | 아래 PowerShell 2번(두 벌 시험). 생성 뒤에는 `$DIR`을 `.tmp\7-6-apply\agents`로, 적용 뒤에는 `.claude\agents`로 | 불일치 0건 |
| 11 | `Grep -c "^## 해도 되는 일" .claude/agents/*.md`, `Grep -c "^model:" .claude/agents/*.md`, `Grep -c "^## 분야 점검표 \(프로젝트\)" .claude/agents/*.md` | 해도 되는 일 파일당 1(합 7), model: 파일당 1(합 7), 점검표 절 6(orchestrator 0) |

PowerShell 1번(기준 3, 생성 뒤 `.tmp` 대상):
```
$n = 0; $bad = 0
Get-ChildItem .tmp\7-6-apply\agents\*.md | ForEach-Object {
  $parts = (Get-Content -Raw -Encoding utf8 $_.FullName) -split '(?m)^## 분야 점검표 \(프로젝트\)'
  if ($parts.Count -eq 2) {
    foreach ($line in ($parts[1] -split "`n")) {
      if ($line -match '^\s+- ') { $n++; if ($line -notmatch '\.md:[0-9]') { $bad++ } }
    }
  }
}
"불릿 $n, 출처 없음 $bad"
```

PowerShell 2번(기준 10, 두 벌 시험. `$DIR`을 바꿔 두 번 돌린다):
```
& {
  $DIR = '.tmp\7-6-apply\agents'   # 적용 뒤에는 '.claude\agents'
  $SRC = 'dist\claude-general\agents'   # 2단계 뒤에는 'claude-general\agents'
  if (-not (Test-Path $DIR)) { '대상 경로 없음'; return }
  if (-not (Test-Path $SRC)) { '원본 경로 없음'; return }
  $bad = 0
  foreach ($r in 'orchestrator','planner','designer','implementer','reviewer','result-verifier','source-researcher') {
    $p = Get-Content -Raw -Encoding utf8 "$DIR\$r.md"
    $d = Get-Content -Raw -Encoding utf8 "$SRC\$r.md"
    $parts = $p -split '(?m)^## 분야 점검표 \(프로젝트\)'
    if ($r -eq 'orchestrator') { if ($parts.Count -ne 1 -or $p -ne $d) { $bad++ } }
    elseif ($parts.Count -ne 2 -or $parts[0].TrimEnd() -ne $d.TrimEnd()) { $bad++ }
  }
  "불일치 $bad건"
}
```

토큰 측정(기준 5):
- 파일 크기(바이트): `(Get-Item <파일>).Length`을 옛 `.claude\agents\*.md`, 일반판 `dist\claude-general\agents\*.md`, 생성본 `.tmp\7-6-apply\agents\*.md`에 대해 잰다. 이 바이트 값은 참고용이며 상한 판정에 쓰지 않는다.
- 두 몫을 나눈다. (i) 7-4a 몫 = 일반판 합 − 옛 프로젝트 합. 7-4a가 센다. (ii) 7-6 몫 = 생성본 합 − 일반판 합 = 점검표 절. **상한은 (ii)에만 건다.**
- 상한 단위는 글자 수다. 점검표 절의 `.Length`(문자 수) 합으로 재고, 바이트는 함께 적는다. `wc -c`는 바이트라 한글이 3배로 잡히므로 상한과 단위를 섞지 않는다.

## 남은 위험·미확인
- `skills` 필드의 2026-12-08 reviewer 원문 재확인(페이지 날짜 없음, 2023-12 이후 여부 미확인). 공식 페이지 뒤 14,375자는 읽지 않았다. 2023-12 이후 자료인지 확인 불가(페이지에 날짜 없음). B안 보류 판단은 이 인용에 기대므로 원문 확인 전까지 "보류"로 둔다.
- 글자 수와 바이트는 이 설계 세션에서 못 쟀다(Bash 없음). 구현 담당이 생성 뒤 잰다.
- 호출당 description 상주 비용의 정확한 토큰 수는 미확인이다.
- 점검표가 반려 수나 결과를 바꾸는지는 측정 전이라 미확인이다.
- 두 벌 누락 위험: 일반판 `dist/`를 고치면 프로젝트 파일도 다시 만들고 시험 10을 다시 돌려야 한다. 빠지면 시험 10이 잡는다(실행은 담당 호출 때 사용자가 한다).
- 프로젝트 파일이 우선이므로 `~/.claude/agents/` 설치본을 고쳐도 이 프로젝트에는 적용되지 않는다(#62). 다른 프로젝트에는 적용된다.
- `docs/troubleshooting.md`의 번호가 중복이다. #41은 22행(서브에이전트)과 24행(뒤 정류장 값), #42는 21행과 23행. 이 설계는 줄 번호로 인용했다. 번호 정리는 기록 담당의 일이다.
- TASKS 7-6 본문은 "정류장 순번 기준"을 CLAUDE.md의 미확인 항목으로 적었다. 그러나 `CLAUDE.md:117`은 미확인 표기가 없다. TASKS 설명을 고칠지 사용자 판단이 필요하다. 이 설계는 해당 항목을 점검표에 넣지 않았다.
- CLAUDE.md 내용과 점검표 불릿이 겹친다. CLAUDE.md가 바뀌면 점검표 절도 같이 고쳐야 한다.
- B안 보류: 나중에 점검 내용이 50줄을 넘고 여러 담당이 같은 내용을 쓰면 B를 다시 본다.
- `.tmp/` 쓰기와 `dist/` 읽기는 코드 읽기 근거만 있다. 실제 훅 동작은 생성 단계에서 확인한다(미확인).
