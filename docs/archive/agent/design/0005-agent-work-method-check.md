# 0005. 담당 작업 방식 점검 (스킬 호출, Bash 읽기 대체·재독)
- 작업: TASKS 7-7 / 상태: 승인 (2026-12-08 사용자 승인)
- 결정 문서: `docs/decisions/0015-agent-work-method-check.md`

## 완료 기준 (TASKS에서 그대로)

1. 설계서(`docs/design/` 새 번호)에 검사 1·2 규칙 표가 있다. 검사 2 금지 패턴이 4건 이상, 오탐 예외 규칙 1행, 차단 1회 제한 규칙 1행이 있다. 확인: 표 출력.
2. 설계서 "한계" 절에 3가지가 있다: 명시 규칙만 잡음, 훅 파일은 사용자 적용, 오탐 가능성(예: PowerShell 거부 뒤 Python 대체). 확인: 해당 절 출력.
3. 설계서에 스킬 목록 전달 방식(TASKS 칸 형식 또는 프롬프트 전달)과 채택 이유 1행이 있다. 확인: 해당 줄 출력.
4. 시험: `.tmp/7-7/`에 transcript 샘플 5개(정상 1, 스킬 미호출 1, Bash `cat`으로 Read 대신 사용 1, 같은 파일 2회 Read 1, 사유가 기록된 정당한 대체 1)를 만들어 훅에 넣는다. 기대 결과는 차단 3, 통과 2다. 확인: 샘플별 결과 5행 출력, 불일치 0건.
5. 정의 변경: `dist/claude-general/agents/orchestrator.md`에 스킬 이름 전달 규칙이 1건 이상, `reviewer.md` 점검표에 "맞는 스킬" 항목이 1건 이상 있다. 7-6과 7-4a 역할 경계 문장과 중복 0건. 확인: 구현 전 `dist/claude-general/agents/` 사본을 `.tmp/7-7/before/`에 두고, `diff -r .tmp/7-7/before dist/claude-general/agents`의 `>` 줄(빈 줄 제외)을 `.tmp/7-7/added.txt`에 저장한 뒤 `rg -n -F -f .tmp/7-7/added.txt .tmp/7-6-apply/agents .tmp/7-7/before` 결과 0건, `Grep "스킬"` 결과 출력.
6. 일반판: `python -m py_compile`로 `dist/claude-general/hooks/check_records.py` 오류 0건, `rg` 금칙어 0건(목록: TASKS.md 255행, 7-1 완료 기준 2의 `rg -n` 패턴을 그대로 씀. 확인: `rg -n "<255행 패턴>" dist/claude-general` 결과 0건), 설치 목록을 바꾸면 `test_install.py` 실패 0건. 확인: 출력 끝부분.
7. 불변: 구현 전후 `.claude/`와 `~/.claude/`의 SHA-256 목록이 같다. 훅 변경안은 `docs/design/` 또는 `.tmp/7-7/`에 diff로 둔다. 확인: 목록 비교 출력.
8. 사용자 적용 뒤 반영 시험: 새 세션에서 스킬 미호출 작업을 1회 시켜 차단이 나오는지 본다. 결과(반영 / 미반영 / 미확인)를 `docs/troubleshooting.md`에 한 줄로 적는다. 확인: 기록 줄 번호.
9. 설계서에 반복 감지 규칙 표와 스킬 후보 기록 위치·형식(파일 경로, 한 줄 필드)이 있다. 확인: 해당 표와 형식 줄 출력.
10. 시험 샘플(`.tmp/7-7/`, 같은 절차가 2회 나오는 것 1건)에서 반복 1건을 감지해 기록 파일에 1줄이 생긴다. 확인: 기록 파일 줄 수 전후 차이 출력, 기대값 1, 불일치 0건.
11. 2026-12-08 세션의 스킬 후보가 기록 파일에 1줄 이상 있다. 후보가 없으면 "후보 없음"을 적는다. 확인: 기록 파일에서 `2026-12-08` 포함 줄 출력.
12. 설계서에 복잡함 판정 기준(수치 기준 1개 이상)이 있다. 확인: 해당 줄 출력.
13. 시험 샘플(`.tmp/7-7/`, 복잡함 기준을 넘는 transcript 1건)에서 복잡 후보 1건이 기록 파일에 생긴다. 확인: 기록 파일 줄 수 전후 차이 출력, 기대값 1.

(9~13은 2026-12-08 사용자 요청 "반복된 작업에 대해서는 스킬화 하는것도 가능하면 넣어줘", "복잡한 작업에 대해서도"로 추가된 범위. TASKS.md 519~523행.)

## 기존 사례·결정

- `docs/decisions/0009-agent-structure.md`, `0010-agent-general-install.md`: 훅 3개 구성, 일반판 `dist/claude-general/`, 설치본 `~/.claude/hooks/`. 이 설계는 그 구조 안에서 `check_records.py`의 SubagentStop 판정만 늘린다. 충돌 없음.
- `docs/design/0001-agent-general-install.md` 선택 5(134·141행): `agent_type`이 비었거나 `orchestrator`면 검사하지 않고, transcript 읽기 실패는 fail-open. 새 검사도 같은 진입 조건(`subagent_reasons()`)을 쓴다.
- `docs/design/0003-agent-operation-controls.md` 131행: "같은 실행 안에서 재독 금지"는 규칙만 채택했고 실행 검사가 없었다. 검사 2-P5가 그 실행 검사다. 문장은 다시 쓰지 않는다(TASKS 7-7 하지 않을 것).
- `docs/design/0004-domain-checklist.md`, `.tmp/7-6-apply/agents/`: 7-6 분야 점검표. `orchestrator.md`·`reviewer.md`에 "스킬" 문장이 0건임을 Grep으로 확인(2026-12-08). 이 설계의 추가 문장과 겹치지 않는다.
- 현재 `check_records.py`(일반판) 120행: `stop_hook_active`가 참이면 검사 없이 끝난다. 차단 1회 제한은 이 동작을 그대로 쓴다.
- 실제 사례(TASKS 7-7은 "근거 사례 없음"으로 적었으나 이번에 찾음): 세션 `cb0161c8…`의 implementer transcript `subagents/agent-a3960d2aa242a1fd8.jsonl` 88행(2026-12-06 무렵)에 `ls -la … && df -h . | tail -1 && cat models/checks.py | head -89 && grep -n …`가 있다. 아래 P1(`cat`)·P3(`grep`)에 걸리고, `ls -la`는 P4 예외(크기·시각 확인), `| tail -1`·`| head -89`는 E(1)로 면제된다.
- 정의 파일 도구: `dist/claude-general/agents/`에서 `tools:`가 있는 designer·planner·reviewer·result-verifier·source-researcher에는 Skill이 없다. Skill을 쓸 수 있는 담당은 `tools:`가 없는 implementer(와 메인)뿐이다(Grep 2026-12-08).
- 분야 점검표 D 항목(`models/checks.py`, Brier·보정표, `FOLD_SQL`): 이 작업은 특징·학습·확률 평가가 아니므로 해당 없음.

## transcript 형식 (실제 파일로 확인)

- 첫 줄: `{"type":"user","message":{"role":"user","content":"<담당 프롬프트 문자열>"},"isSidechain":true,...}` (위 implementer transcript 1행).
- 도구 호출: assistant 항목의 `message.content[]` 중 `{"type":"tool_use","id":…,"name":<도구>,"input":{…}}`.
  - Skill: `"name":"Skill","input":{"skill":"run-experiment","args":"…"}` 또는 `{"skill":"probe-source"}` (메인 transcript `0ea7f148….jsonl` 285행, `cb0161c8….jsonl` 2351행).
  - Bash: `"name":"Bash","input":{"command":"…","description":"…"}` (위 implementer transcript 36행).
  - Read: `input.file_path`, 선택 `offset`·`limit`·`pages`.
- 도구 결과: user 항목의 `{"type":"tool_result","tool_use_id":…,"is_error":true|false,…}`. PreToolUse 훅 거부도 `is_error: true`로 남는다(확인됨: `0cf2e78b…/subagents/agent-a1c9a7e0d06ede599.jsonl` 39·61·109·208행, `toolUseResult`가 `Error: PreToolUse:Read hook error: …`). 따라서 `is_error`만으로는 실행 실패와 훅 거부를 구분할 수 없다.
- 담당 transcript에서 Skill `tool_use`는 아직 0건이다(subagents 폴더 Grep). 담당도 같은 형식이라고 가정한다(미확인).

### 메인 transcript의 담당 호출과 결과 (세션 `0cf2e78b…`, Grep 2026-12-08)

- 호출: assistant 항목 `{"type":"tool_use","id":"toolu_…","name":"Agent","input":{"subagent_type":…,"description":…,"prompt":…}}`. 같은 `id`가 두 줄에 기록되기도 한다(91·247행, 303·305행). 고유 `id` 68개(reviewer 측정 시점 67개 + 이 재작업 호출).
- **비동기(이 세션의 실제 형식)**: 호출 직후 `tool_result` 본문은 `Async agent launched successfully. … \nagentId: <agentId> …`뿐이다(304행 등 109건). 담당의 보고는 나중에 `<agent-message from="<agentId>">…</agent-message>`로 들어오며, 같은 메시지가 여러 곳(`attachment.prompt`, user `content` 문자열, `queue-operation`의 `content`)에 중복 기록된다(여는 태그 206건, 닫는 태그 204건). 본문은 harness 안내문 뒤 `The report follows:\n  `로 시작하고 줄마다 들여쓰기가 붙는다. 첫 줄이 `[harness: subagent output matched …]`인 경우도 있어 `판정:`이 첫 줄이라고 가정할 수 없다(1816·2356·4438행).
- 같은 agentId에서 보고가 여러 번 온다(SendMessage로 이어 쓴 담당. 예: `af18fd77…` 354·410행 모두 `판정: 반려`, `a1c9a7e0…` 875행 반려·960행 통과). 이어 쓴 재평가는 `Agent` 호출로 남지 않는다.
- **동기**: `tool_result` 본문에 보고가 바로 들어 있다(이 세션에는 없음. 형식은 `tool_use_id`로 호출과 이어진다고 가정).

## 대안 비교

### (a) 스킬 목록 전달

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A1. TASKS 표에 "스킬" 칸을 새로 두고, 훅이 프롬프트에서 작업 번호를 찾아 TASKS.md를 해석 | 전달 누락이 없음 | TASKS 표가 5칸·6칸으로 섞여 있음(65·157행). 작업 번호 정규식이 오탐. 일반판 훅이 프로젝트 TASKS 형식에 묶임 | 일반판 원칙(0010)과 충돌, 복잡 |
| **A2. orchestrator가 프롬프트에 `스킬: 이름, 이름` 한 줄을 넣고, 훅은 담당 transcript 첫 프롬프트의 그 줄만 읽음** | TASKS 형식 변경 없음. 훅이 파일 하나(transcript)만 봄. 일반판에 그대로 맞음 | orchestrator가 줄을 빼면 검사 1이 돌지 않음(reviewer 점검으로 보완) | **선택** |
| A3. 훅이 프롬프트 전체에서 알려진 스킬 이름을 찾음 | orchestrator 규칙 불필요 | 지나가며 언급한 이름도 잡힘(이 설계 요청 프롬프트에도 스킬 이름이 있다) | 오탐 |

채택 이유(완료 기준 3): **TASKS 칸 형식은 바꾸지 않고 프롬프트 `스킬:` 줄로 전달한다. 훅이 TASKS 형식에 묶이지 않아 일반판에 그대로 쓰이고, 명시한 줄만 읽어 지나가는 언급을 잡지 않기 때문이다.**

### (b)·(c) 금지 패턴과 정당한 대체

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **B1. 명령의 각 구간 첫 단계의 첫 낱말만 보고(파이프 뒤는 면제), 실패 직후 호출과 `대체:` 표시를 면제** | 규칙이 표 한 장, 판정이 결정적 | 따옴표 안의 `&&`·`|`를 잘못 나눌 수 있음, Python 읽기는 못 잡음 | **선택** |
| B2. Bash 쓰기 전체를 PreToolUse에서 막음 | 확실 | 7-7 하지 않을 것(7-4b 보류) | 범위 밖 |
| B3. 셸 구문 분석기(bashlex 등)로 정확히 해석 | 따옴표 처리 정확 | 일반판 훅은 표준 라이브러리만 씀(설치 부담), PowerShell 문법 별도 | 단순성 |

### (d) 1회 제한

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **D1. 기존 `stop_hook_active` 참이면 통과(현재 120행)** | 코드 변경 0, 공식 필드 | 두 번째 종료에서는 고치지 않아도 통과 | **선택** |
| D2. 차단 횟수를 파일에 저장 | 횟수 조절 가능 | 상태 파일 관리, 미래 대비 | 불필요 |

## 선택

`check_records.py`의 `subagent_reasons()`에 검사 1(스킬 호출)과 검사 2(Bash 읽기 대체·재독)를 더한다. 적용 대상은 기존 진입 조건과 같다(`write_rules`에 있는 담당, `orchestrator` 제외, `agent_transcript_path` 있음). 어긴 항목은 기존 차단 사유 목록에 붙고, 차단은 `stop_hook_active`로 1회만 일어난다. 스킬 후보는 같은 파일의 메인 Stop 분기가 차단 없이 `docs/skill-candidates.md`에 기록한다("스킬 후보 감지" 절).

### 검사 규칙 표

| ID | 검사 | 판정 기준 | 결과 |
|---|---|---|---|
| K1 | 스킬 미호출 | 담당 transcript의 첫 프롬프트(`is_prompt` 첫 항목)에서 `^\s*스킬:\s*(.+)$` 첫 줄을 찾는다. 쉼표·공백으로 나누고 백틱을 뗀다. `없음`이거나 줄이 없으면 검사 안 함. 이름 중 `ROOT/.claude/skills/<이름>/SKILL.md` 또는 `~/.claude/skills/<이름>/SKILL.md`가 있는 것만 남긴다. 그중 `tool_use`(`name == "Skill"`)의 `input.skill`(앞의 `/` 제거)에 없는 이름이 있으면 위반. reviewer에게 넘기는 `평가 스킬:` 줄은 줄 첫머리가 `스킬:`이 아니라 걸리지 않는다(reviewer에는 Skill 도구가 없음, `agent_rules.py` 31행) | 차단 사유: "`<담당>`가 지정 스킬을 호출하지 않았다(이름). Skill 도구로 호출해 절차를 따르거나, 쓰지 않은 이유를 보고에 한 줄 적는다" |
| P1 | Bash로 파일 내용 읽기 | `Bash`·`PowerShell`의 `input.command`에서 구간 첫 단계 첫 낱말이 `cat`, `more`, `less`, `nl`, `get-content`, `gc` 중 하나(`type`은 `PowerShell` 도구일 때만. Bash 내장 `type`은 명령 종류 확인이라 제외)이고 `-`로 시작하지 않는 인자가 1개 이상 | 위반(→ Read) |
| P2 | Bash로 파일 일부 읽기 | 첫 낱말이 `head`·`tail`이고 파일 인자가 있음, 또는 `sed`이고 `-n`과 파일 인자가 있음 | 위반(→ Read의 offset·limit) |
| P3 | Bash로 내용 검색 | 첫 낱말이 `grep`, `egrep`, `fgrep`, `rg`, `findstr`, `select-string`, `sls` | 위반(→ Grep) |
| P4 | Bash로 파일 찾기·목록 | 첫 낱말이 `find`, `ls`, `dir`, `tree`, `get-childitem`, `gci`. 단 `ls`의 `-`로 시작하는 인자에 `l`이 있으면(`-l`, `-la`, `-lh`) 세지 않는다: 크기·수정 시각은 Glob·Read로 볼 수 없다. `dir`·`gci`는 목록 용도가 주라 면제하지 않는다 | 위반(→ Glob) |
| P5 | 재독 | 성공한 `Read`의 열쇠(`file_path`를 `relative()`로 정규화한 값, `offset`, `limit`, `pages`)가 같은 것이 2번 이상이고, 그 사이에 같은 경로의 `Edit`·`Write`·`NotebookEdit`도, `Bash`·`PowerShell` 호출도 없음 | 위반(→ 읽은 내용 재사용) |
| E | 오탐 예외 | 다음 중 하나면 P1~P4로 세지 않는다. (1) 파이프 `|`의 두 번째 이후 단계(예: `uv run x \| tail -20`, `git diff \| head`). (2) 결과가 `is_error: true`인 호출, 그리고 바로 앞 도구 호출이 **Bash·PowerShell이고** 그 결과가 `is_error: true`였던 Bash·PowerShell 호출(예: PowerShell 거부 뒤 대체). 앞 호출이 Read·Grep·Glob이면 훅 거부(`is_error: true`로 남음, 위 형식 절)여도 면제하지 않는다: 읽기 훅 거부를 Bash로 우회하는 경우다. (3) `description` 또는 명령 안 `#` 주석에 `대체:`가 있음(예: `대체: 설계서 시험 명령`). P5는 범위(offset·limit·pages)가 다르거나, 두 Read 사이에 같은 경로의 편집 또는 **Bash·PowerShell 호출이 1개 이상** 있으면 세지 않는다(스크립트로 파일을 다시 만든 뒤 읽는 경우) | 통과 |
| L | 차단 1회 제한 | 입력의 `stop_hook_active`가 참이면 K1·P1~P5를 포함한 모든 검사를 하지 않고 통과(현재 `main()` 120행 동작 유지) | 두 번째 종료는 통과 |

- 명령 나누기: `&&`, `||`, `;`, 줄바꿈으로 구간을 나누고, 각 구간을 `||`가 아닌 `|`로 나눠 첫 단계만 본다. 첫 단계 앞의 `VAR=값` 낱말은 건너뛴다. 첫 낱말은 경로의 마지막 부분을 소문자로 바꾸고 `.exe`를 뗀다. `shlex.split`이 실패하면 공백으로 나눈다.
- P1~P4 차단 사유: "`<담당>`가 전용 도구 대신 Bash로 읽었다(명령 앞 60자 → Read|Grep|Glob, 최대 3건). 다음부터 전용 도구를 쓰고, 불가피하면 description에 `대체: 사유`를 적는다. 이번 것은 보고에 사유 한 줄을 적고 끝낸다". P5 사유: "같은 파일을 같은 범위로 다시 읽었다(경로, 최대 3건). 읽은 내용을 재사용한다".
- 위반이 여러 개면 기존처럼 `" / "`로 이어 한 번에 돌려준다. 검사가 예외를 내면 기존 `main()`의 fail-open(stderr 한 줄, exit 0)을 따른다.
- 메인(orchestrator)의 Stop은 이 검사 대상이 아니다.

### 정의 문장 (일반판과 적용본에 같은 문장)

`orchestrator.md` "담당 사이 전달" 아래 새 항목 1개:

> - **스킬 전달**: 담당을 부를 때 TASKS 해당 행의 담당·도구 칸에서 `skills/<이름>/SKILL.md`가 있는 이름(프로젝트 또는 사용자 폴더)만 골라 프롬프트에 `스킬: 이름1, 이름2` 한 줄로 넣는다. 없으면 `스킬: 없음`. 정의의 `tools:`에 Skill이 없는 담당에게는 넣지 않는다. implementer에게는 "Read·Grep·Glob으로 못 하는 읽기 명령(설계서 시험 명령 포함)은 Bash description에 `대체: 사유`를 적는다"를 함께 넣는다. 설계·구현 평가 때 reviewer에게는 같은 이름을 `평가 스킬: 이름1, 이름2` 줄로 넘긴다(reviewer는 Skill을 호출하지 않고 산출물만 대조한다).

`reviewer.md`:
- "입력" 절 문장 끝에 덧붙임: `설계·구현은 orchestrator가 넘긴 \`평가 스킬:\` 줄도.`
- 점검표에 행 1개 추가(마지막 행 뒤):

> | 맞는 스킬·도구를 썼나 | 스킬이 필요한 작업이면 TASKS 담당·도구 칸에 스킬 이름이 있다 | 시험 방법이 `평가 스킬:` 줄 스킬의 절차와 어긋나지 않는다 | 담당이 `평가 스킬:` 줄의 스킬을 호출했고 산출물이 그 SKILL.md의 산출 항목을 갖췄다. 훅 차단(스킬 미호출·Bash 읽기 대체·재독) 뒤 보고한 사유가 타당하다. 사유 없는 미호출은 중대 |

## 스킬 후보 감지 (반복·복잡)

### 기존 기준

- `TASKS.md` 14행 "같은 절차를 두 번 이상 반복하면 스킬 후보다", 16행 "추가할 때는 이름과 역할을 먼저 제안해 승인받고 … 도구 칸에 연결한다". 이 설계는 그 기준의 자동 감지와 기록만 더한다. 기준은 바꾸지 않는다.
- 기존 스킬 구조(Glob 2026-12-08): `.claude/skills/<이름>/SKILL.md`(frontmatter `name`, `description` + 번호 붙은 `##` 절, 예: `run-experiment`는 1 설계·2 실행·3 해석·4 기록), 필요하면 `scripts/`(`probe-source/scripts/probe.py`, `check-collection/scripts/check.py`). 새 스킬은 이 구조를 따른다.
- 메인 transcript의 담당 호출과 결과 형식은 위 "메인 transcript의 담당 호출과 결과" 절(비동기 `agentId` → `<agent-message>`, 동기 `tool_result`). reviewer 보고에는 `판정: 통과 | 반려` 줄이 있다(reviewer.md 54행). 앞에 harness 줄이 붙을 수 있어 첫 `판정:` 줄을 찾는다.

### 대안 비교

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| **S1. 메인 Stop 훅(`check_records.py`의 Stop 분기)이 메인 transcript 전체의 `Agent` 호출로 판정하고 후보 파일에 한 줄 덧붙임(차단 없음)** | 결정적(시험 10·13을 수치로 확인 가능). 모든 담당 호출·반려 결과가 한 파일에 있음. 일반판에 그대로 맞음 | 세션을 넘는 반복은 못 봄. 매 턴 transcript 전체를 읽음 | **선택** |
| S2. `logs/claude/`(프로젝트 PostToolUse 로그)를 읽는 별도 스크립트 | 세션을 넘어 봄 | 로그 훅은 프로젝트 전용이라 일반판에 없음(0001 208행). orchestrator는 Bash가 없어 직접 못 돌림 | 일반판·실행 주체 없음 |
| S3. reviewer 점검표에 "반복·복잡이면 후보 제안" 항목만 | 코드 없음 | LLM 판단이라 시험 10·13의 "기대값 1"을 결정적으로 확인 불가. reviewer는 단계 하나만 봄 | 측정 불가 |
| S4. 담당 SubagentStop에서 같은 `subagents/` 폴더의 다른 transcript와 Bash 명령 순서를 비교 | 담당 내부 절차 반복을 봄 | 비교 규칙·비용이 큼. 이 세션 실제 후보(반려 순환·사용자 적용)는 메인 호출 수준이라 못 잡음 | 단순성 |

### 판정 규칙 (메인 Stop, 차단하지 않음)

| ID | 사유 | 판정 기준 |
|---|---|---|
| 준비 | 호출·결과 연결 | (1) `Agent` 호출을 `id`로 중복 제거해 순서대로 모은다. (2) 작업 번호: `description`에서만 정규식 `(?<![\d-])\d{1,2}-\d{1,2}[a-z]?(?!\d)` 첫 일치(예: `7-4a`, `7-4를`→`7-4`. `2026-12-08`은 앞이 숫자·`-`라 안 걸림). 없으면 묶지 않는다. (3) 결과: 그 호출의 `tool_result` 본문에 `agentId: ([0-9a-f]+)`가 있으면(비동기) 모든 줄의 모든 문자열에서 `<agent-message from="그 agentId">(.*?)</agent-message>`(닫는 태그가 없으면 문자열 끝까지)를 모아 (agentId, 본문 SHA-1)로 중복 제거한 것이 그 호출의 결과들이다. 없으면(동기) `tool_result` 본문 하나가 결과다. (4) 결과의 판정: 여러 줄 모드 `^\s*판정:\s*(통과|반려)` 첫 일치. 없으면 판정 없음 |
| R1 | 반복(재작업 순환) | 같은 작업 번호 묶음 안에서 순서대로 ① reviewer 호출(결과 중 `반려`가 1개 이상) ② reviewer가 아닌 호출 ③ reviewer 호출이 있으면 그 작업 번호에 "재작업 순환"이 있다. 이런 작업 번호가 **2개 이상**이면 후보 1건(TASKS 14행 "같은 절차를 두 번 이상"). 프롬프트 문장은 비교하지 않는다 |
| C | 복잡 | 같은 작업 번호 묶음에서 아래 4개 중 **2개 이상** 충족. 번호가 없는 호출은 묶지 않는다 |
| C1 | 복잡: 반려 | 묶음 안 reviewer 호출 결과(위 (3)의 중복 제거 뒤) 중 판정 `반려`가 **2개 이상**. SendMessage로 이어 쓴 재평가 보고도 같은 agentId라 여기에 들어간다 |
| C2 | 복잡: 담당 수 | 묶음 안 `subagent_type`이 reviewer를 빼고 **3종 이상** |
| C3 | 복잡: 사용자 적용 | 묶음 안 `prompt`에 `사용자 적용` 또는 `사용자가 적용`이 있음 |
| C4 | 복잡: 단계 수 | 묶음 안 `Agent` 호출이 **8회 이상** |
| D | 중복 방지 | 서명(R1: 고정 `반복:재작업순환`, C: `복잡:` + 세션 ID 앞 8자 + 작업 번호)이 후보 파일에 이미 있으면 쓰지 않는다. R1은 절차 하나이므로 세션을 넘어 한 번만 기록된다 |

- 보통 흐름(planner → reviewer → designer → reviewer → implementer → reviewer, 반려 없음)은 C2 하나만 충족해(호출 6회) 후보가 아니고, 반려가 없어 R1에도 걸리지 않는다.
- R1 근거 기록: `작업 번호 수와 앞 5개`(예: `6건: 7-1, 7-4, 7-4a, 7-5, 7-6`).

#### R1 규칙 대안 (반려 1회차: 옛 R1 "40자 이상 같은 프롬프트 줄이 2개 이상 호출"은 이 세션에서 후보 2개가 모두 보고 형식 문장, 정밀도 0/2. reviewer 측정)

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| R1a. 옛 규칙에 보고 형식 문장 제외(`보고`·`형식` 포함 줄 빼기) | 문장 반복 일반을 봄 | 제외 낱말 목록을 계속 늘려야 함. 다른 고정 지시(토큰 절약 등)가 다시 후보가 됨 | 오탐 원인이 남음 |
| R1b. 같은 줄이 서로 다른 작업 번호 2개 이상에 나올 때만 | 한 작업 안 재지시 제외 | 보고 형식 문장은 작업마다 붙으므로 그대로 걸림 | 0/2 원인을 못 없앰 |
| **R1c. 담당 순서 패턴(반려 → 다른 담당 → reviewer)이 작업 번호 2개 이상에** | 문장에 무관. 이 세션의 실제 반복 절차(재작업·재평가)를 바로 잡음. 판정이 결정적 | 이 한 가지 절차만 잡음 | **선택** |

#### 이 세션에 적용한 결과 (완료 기준 11 근거)

설계 담당은 Python을 실행할 수 없어(도구: Read·Grep·Glob) 세션 `0cf2e78b…` 메인 transcript(4,453줄)를 Grep으로 뽑아 손으로 규칙을 적용했다. implementer가 `run_candidates.py --session`으로 다시 확인한다(시험 11).

- 호출: 고유 `Agent` id 68개. 작업 번호가 description에 있는 호출 52개, 없는 호출 16개(예: `Re-review design 0003`, `문구 3건 수정 확인`, `TASKS 522행 정리`). 호출 수는 2026-12-08 측정 시점 기준, 세션이 쌓이면 늘어남(R1 1·C 4 결과는 같음).
- 판정 있는 reviewer 결과(agentId·본문 중복 제거) 약 33개: 반려 21, 통과 12(같은 agentId의 4063·4448행이 앞 메시지와 본문이 같은지는 Grep으로 확정 못 함. 판정은 같아 아래 결과에 영향 없음).
- R1: 재작업 순환이 있는 작업 번호 6개(7-1, 7-4, 7-4a, 7-5, 7-6, 7-7) → **후보 1건**(`반복:재작업순환`). 7-4a는 `1단계 구현 평가`(반려) → `1단계 반려 수정`(implementer) → `1단계 구현 재평가`로 성립.
- C: **후보 4건**. 7-4(호출 4, 반려 2, 사용자 적용 → C1·C3), 7-4a(호출 12, 반려 5 → C1·C3·C4), 7-6(호출 13, 반려 4, 담당 designer·planner·implementer → C1·C2·C3·C4), 7-7(호출 9, 반려 2 → C1·C3·C4). 7-1(반려 5, C1만)과 7-5(반려 2, C1만)는 후보 아님.
- 판단: 5건 모두 "반려 뒤 재작업·재평가가 여러 번 돈 작업"이라는 같은 현상을 가리키며 보고 형식 문장 같은 오탐은 없다. C3는 7-4·7-4a·7-6·7-7 모두에서 참이었다(남은 위험 참고).
- "순서가 틀리면 실패하는 절차"는 transcript로 판정할 수 없어 훅 규칙에서 뺀다. 사용자가 후보를 검토할 때 판단한다.
- 판정은 `stop_hook_active`와 관계없이 하지만 D로 한 번만 쓴다. 예외는 기존 fail-open(stderr 한 줄, exit 0)을 따른다. 후보 파일의 부모 폴더(`docs/`)가 없으면 쓰지 않는다.

### 기록 위치와 형식

- 파일: `docs/skill-candidates.md`(새 파일). 머리 표 한 개, 훅은 맨 아래에 한 줄 덧붙인다(기존 줄은 고치지 않음).
- 한 줄 필드: `| 날짜(KST, YYYY-MM-DD) | 사유(반복|복잡) | 서명 | 근거(R1: 작업 번호 수와 앞 5개 / C: 작업 번호와 충족 기준 예 C1·C3) | 제안 이름 | 상태 |`. 훅이 쓰는 줄은 제안 이름 `미정`, 상태 `제안`.
- 이후 처리(자동 생성 없음): orchestrator가 다음 보고에서 새 `제안` 줄을 사용자에게 보인다 → 사용자가 승인하면 planner가 TASKS에 스킬 작성 작업을 만들고 → implementer가 `.claude/skills/<이름>/SKILL.md`를 기존 구조로 만들고 그 줄의 이름·상태(`만듦`)를 고친다. 기각하면 상태 `기각`. 기존 스킬 수정은 하지 않는다.

orchestrator.md "보고" 단계(8번)에 덧붙일 문장:

> 보고 전에 `docs/skill-candidates.md`에서 상태 `제안`인 줄을 Read로 확인해, 있으면 "스킬 후보" 한 줄씩 보이고 만들지 묻는다. 승인된 후보만 planner에 스킬 작성 작업으로 넘긴다.

### 2026-12-08 세션 후보 (완료 기준 11, implementer가 첫 줄로 기록)

| 사유 | 근거 | 제안 이름 |
|---|---|---|
| 반복 | 반려 → 수정 담당 새 호출 → 새 reviewer가 바뀐 줄만 재평가. 세션 `0cf2e78b…` 메인 transcript의 재평가 호출 2147(7-4a 계획 재평가)·2241(3회차)·2399(7-4a 설계 2회차)·2476(3회차)·2740(7-4a 1단계 재평가)·2978(7-5 계획 재평가)·3117(7-5 재작업 확인)행 | 미정(예: `rework-review`) |
| 복잡 | 일반판 설치·적용: `install.py` dry-run → `--apply` → 설정 수정 → 세션 재시작(7-1·7-4a, 조율자 제시. 순서는 0001 설계 "설치 문서 구성"과 대조 필요) | 미정 |
| 복잡 | 보호 경로 변경안 작성·사용자 적용: `.tmp/<작업>-apply/` 생성 → 사용자 `Copy-Item` → 새 세션 반영 시험(7-6 설계 0004 83~97행, 이 설계 "적용 방법") | 미정 |

첫 줄(반복)은 R1이 자동으로 내는 `반복:재작업순환`과 같은 후보이므로 손으로 적지 않는다. implementer는 R1·C 함수를 세션 `0cf2e78b…` 메인 transcript에 한 번 돌려 나온 줄(위 "이 세션에 적용한 결과" 기준 R1 1건 + C 4건)을 쓰고, 둘째·셋째 줄(절차 단위 복잡 후보, 서명 `복잡:수동-설치적용`·`복잡:수동-보호경로적용`)을 손으로 덧붙인다. 결과가 위 수와 다르면 차이와 이유를 보고한다.

## 근거

| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| SubagentStop 입력: `stop_hook_active`, `agent_id`, `agent_type`, `agent_transcript_path`, `last_assistant_message`. `agent_transcript_path`는 `subagents/` 폴더의 담당 transcript | 2026-12-08 열람(페이지 날짜 표기 없음, v2.1.3xx 언급) | https://code.claude.com/docs/en/hooks | 원문 확인(요약 모델 경유, 해당 문장 인용) |
| Stop: "`stop_hook_active` field is `true` when Claude Code is already continuing as a result of a stop hook" | 2026-12-08 열람 | https://code.claude.com/docs/en/hooks | 원문 확인(요약 모델 경유, 인용) |
| SubagentStop은 `decision: "block"`+`reason`, exit 2는 "Prevents the subagent from stopping" | 2026-12-08 열람 | https://code.claude.com/docs/en/hooks | 원문 확인(요약 모델 경유) |
| transcript는 "may lag the in-memory conversation" | 2026-12-08 열람 | https://code.claude.com/docs/en/hooks | 원문 확인(요약 모델 경유) |
| Skill 호출 형식 `name: "Skill"`, `input.skill` | 2026-12 로컬 transcript | (로컬) `~/.claude/projects/<프로젝트>/0ea7f148….jsonl` 285행, `cb0161c8….jsonl` 2351행 | 원문 확인(Grep) |
| 메인의 담당 호출 `name: "Agent"`, `input.subagent_type`·`description`·`prompt`, 같은 id 중복 기록 | 2026-12-06~08 로컬 transcript | (로컬) `~/.claude/projects/<프로젝트>/0cf2e78b….jsonl` 91·247·303행 | 원문 확인(Grep) |
| Bash 입력 `command`, `description` / `tool_result.is_error` | 2026-12-05~06 로컬 transcript | (로컬) `cb0161c8…/subagents/agent-a3960d2aa242a1fd8.jsonl` 36행, `agent-a4f4a2f4b88e10b73.jsonl` 145행 | 원문 확인(Grep) |
| PreToolUse 훅 거부가 `is_error: true`, `toolUseResult: "Error: PreToolUse:Read hook error: …"`로 남음 | 2026-12-06 로컬 transcript | (로컬) `0cf2e78b…/subagents/agent-a1c9a7e0d06ede599.jsonl` 39·61·109·208행 | 원문 확인(Grep) |
| 비동기 담당: `tool_result`에 `Async agent launched … agentId: <id>`, 보고는 `<agent-message from="<id>">`로 여러 곳에 중복 기록, 본문 앞 harness 줄 | 2026-12-06~08 로컬 transcript | (로컬) `0cf2e78b….jsonl` 304·322·354·1816·4438행 | 원문 확인(Grep) |
| 고친 R1·C를 이 세션에 적용: 파일 `0cf2e78b-af0d-42f3-9e06-8592c249d815.jsonl`(4,453줄), `Agent` 호출 68개(번호 있음 52), R1 후보 1건, C 후보 4건(7-4, 7-4a, 7-6, 7-7). 줄 수·호출 수는 2026-12-08 측정 시점 기준, 세션이 쌓이면 늘어남(R1 1·C 4 결과는 같음) | 2026-12-08 측정 | (로컬) 위 파일 | Grep 결과에 손으로 적용(Python 미실행. 설계 담당에 실행 도구 없음). implementer가 시험 11에서 재측정 |
| 옛 R1 정밀도 0/2, 메인 transcript 전체 파싱 0.08초 | 2026-12-08 reviewer 측정 | (로컬) 위 파일 | 반려 보고 인용(직접 측정 안 함) |

## 바꿀 파일

- `dist/claude-general/hooks/check_records.py`: `agent_rules`에서 `HOME_CLAUDE`도 가져오고, `skill_reasons(agent, entries)`(K1)와 `tool_reasons(agent, entries)`(P1~P5, E)를 더해 `subagent_reasons()`가 모든 대상 담당에 대해 결과를 `reasons`에 붙인다. `skill_candidates(transcript)`(준비의 호출·결과 연결(비동기 agentId·동기 tool_result), R1·C·D)를 더해 `main()`의 Stop 분기에서 `stop_hook_active` 검사 전에 한 번 부르고 `docs/skill-candidates.md`에 덧붙인다(차단 사유에는 넣지 않음). 그 밖의 `main()` 흐름은 바꾸지 않는다(L). 표준 라이브러리(`re`, `shlex`, `hashlib`)만 쓴다.
- `dist/claude-general/agents/orchestrator.md`: 위 "스킬 전달" 항목 1개, "보고" 단계 문장 1개 추가.
- `docs/skill-candidates.md`(새 파일): 머리 표와 2026-12-08 후보 줄(`run_candidates.py --session` 자동 줄 + 위 표 둘째·셋째 줄).
- `dist/claude-general/agents/reviewer.md`: "입력" 문장 덧붙임 1건, 점검표 행 1개 추가.
- `.tmp/7-7/`(시험 산출물, Git 밖): `before/`(구현 전 `dist/claude-general/agents/` 사본), `added.txt`, `s1-normal.jsonl`~`s5-justified.jsonl`, `s6-reviewer.jsonl`, `m1-repeat.jsonl`·`m2-complex.jsonl`·`m3-normal.jsonl`(비동기 형식), `m2-sync.jsonl`, `run.py`, `run_candidates.py`(샘플 시험과 `--session <경로>`: 주어진 메인 transcript로 실제 `docs/skill-candidates.md`에 기록), `hooks.diff`(구현 전후 `check_records.py` diff), `sha-before.txt`·`sha-after.txt`.
- `.tmp/7-7-apply/agents/orchestrator.md`, `reviewer.md`: 그 시점 `.claude/agents/`의 같은 파일(7-6 적용본)에 위 문장만 넣은 사본. 사용자가 `.claude/agents/`로 복사한다(프로젝트 정의가 사용자 정의보다 우선, 0004 209행).
- `TASKS.md`: 7-7 상태 줄.
- `docs/troubleshooting.md`: 완료 기준 8 결과 한 줄(사용자 적용 뒤).

설치 목록(`install.py`의 파일 목록)은 바꾸지 않으므로 `test_install.py`는 회귀 확인으로만 돌린다.

## 적용 방법 (사용자)

원본은 `dist/claude-general/`(7-4a 2단계 뒤에는 `claude-general/`), 적용본은 아래 두 곳이다. 7-6 적용과 7-4a 1단계 설치가 끝난 뒤 한다.

```powershell
# 1) 훅 설치본 (이 프로젝트는 ~/.claude/settings.json 44·55행에서 이 파일을 부른다)
Copy-Item $HOME\.claude\hooks\check_records.py $HOME\.claude\hooks\check_records.py.bak-7-7
Copy-Item dist\claude-general\hooks\check_records.py $HOME\.claude\hooks\check_records.py -Force
# 2) 사용자 정의 (다른 프로젝트용)
Copy-Item dist\claude-general\agents\orchestrator.md, dist\claude-general\agents\reviewer.md $HOME\.claude\agents\ -Force
# 3) 프로젝트 정의 (이 프로젝트에 실제로 쓰이는 것)
Copy-Item .tmp\7-7-apply\agents\*.md .claude\agents\ -Force
```

되돌리기: 1)은 `.bak-7-7`을 다시 복사, 3)은 `git checkout -- .claude/agents/orchestrator.md .claude/agents/reviewer.md`. 2)는 7-6·7-4a 설치본으로 다시 복사.

## 시험 방법

| 완료 기준 | 명령·절차 | 기대 |
|---|---|---|
| 1 | 이 설계서 "검사 규칙 표" 출력 | P1~P5(5건), E 1행, L 1행 |
| 2 | 이 설계서 "한계" 절 출력 | 3항목 |
| 3 | 이 설계서 "채택 이유(완료 기준 3)" 줄 출력 | 1행 |
| 4 | `uv run python .tmp/7-7/run.py` | 5행, 차단 3·통과 2, 불일치 0 |
| 5 | 완료 기준 5의 명령 그대로. `Grep "스킬"`은 `dist/claude-general/agents/orchestrator.md`·`reviewer.md` | `rg` 0건, 스킬 줄 출력 |
| 6 | `python -m py_compile dist/claude-general/hooks/check_records.py`; TASKS 255행 `rg -n` 패턴을 `dist/claude-general`에; `uv run python dist/claude-general/test_install.py`(경로는 구현 때 Glob으로 확인) | 오류 0, 0건, 실패 0 |
| 7 | 구현 전후 `Get-FileHash -Algorithm SHA256`로 `.claude/` 전체(`settings.local.json` 제외)와 `~/.claude/`의 `hooks/`, `agents/`, `settings.json`, `skills/` 목록을 저장해 비교. `settings.local.json`은 사용자가 권한 요청을 허용할 때 Claude Code가 자동으로 고치는 파일이라 구현과 무관하게 바뀔 수 있어 뺀다. `~/.claude/`를 네 곳으로 좁힌 해석은 reviewer가 타당하다고 판정했고, TASKS 517행 문구를 여기에 맞추는 것은 planner 몫이다 | 차이 0 |
| 8 | 사용자 적용 뒤 새 세션에서 implementer를 `스킬: run-experiment`를 넣고 스킬 없이 끝나는 작은 작업으로 1회 호출 | 차단 사유에 "지정 스킬을 호출하지 않았다". 결과를 `docs/troubleshooting.md`에 한 줄 |
| 9·12 | 이 설계서 "판정 규칙" 표(R1, C1~C4 수치)와 "기록 위치와 형식" 줄 출력 | 표와 형식 줄 |
| 10·13 | `uv run python .tmp/7-7/run_candidates.py` | 아래 4행, 불일치 0 |
| 11 | `uv run python .tmp/7-7/run_candidates.py --session <0cf2e78b… 메인 transcript 경로>`로 실제 `docs/skill-candidates.md`에 쓴 뒤 `Grep "2026-12-08" docs/skill-candidates.md` | 1줄 이상. 자동 줄 R1 1·C 4(설계 측정과 다르면 보고) |

시험 10·13 샘플(메인 transcript **비동기 형식**: assistant `Agent` tool_use → user `tool_result` 본문 `Async agent launched successfully.\nagentId: <id>` → 뒤에 user 항목 content 문자열 `<agent-message from="<id>">\n  판정: …\n  …</agent-message>`. reviewer가 아닌 담당의 agent-message 본문은 `판정:` 없는 한 줄):

| 샘플 | 내용 | 기대(후보 파일 줄 수 차이) |
|---|---|---|
| M1 반복 | description `9-1 구현`·`9-1 구현 평가`·`9-1 반려 수정`·`9-1 재평가`, 같은 모양으로 9-2(각각 implementer, reviewer `판정: 반려`, implementer, reviewer `판정: 통과`). 묶음마다 반려 1, 담당 1종, 호출 4, `사용자 적용` 없음 → C 미충족 | +1 (반복) |
| M2 복잡 | 작업 9-3 한 묶음: planner, reviewer(반려), planner, reviewer(반려), reviewer(통과), designer, reviewer(통과), implementer(prompt에 `사용자 적용`), reviewer(통과). C1·C2·C3·C4 충족. 작업 번호가 하나라 R1 없음. 둘째 reviewer의 agent-message는 첫 줄에 `[harness: …]`를 넣어 첫 `판정:` 찾기를 확인하고, 첫 반려 agent-message는 두 곳(attachment `prompt`와 user `content`)에 중복 기록해 중복 제거를 확인 | +1 (복잡) |
| M3 보통 | 작업 9-4 보통 흐름 6회, 반려 없음. description 하나에 날짜 `2026-12-08`을 넣어 작업 번호 오인이 없는지 확인 | +0 |
| M1 재실행 | M1을 한 번 더 | +0 (D) |

- `run_candidates.py`는 실제 저장소를 건드리지 않도록 `.tmp/7-7/root/`(그 안에 `docs/skill-candidates.md` 머리 표와, `active()`가 참이 되도록 `agent`가 `orchestrator`인 `.claude/settings.json`)를 만들고, `CLAUDE_PROJECT_DIR`과 작업 폴더를 그 폴더로 두어 `{"hook_event_name":"Stop","transcript_path":<샘플 절대 경로>,"stop_hook_active":false}`를 넣는다. 샘플마다 실행 전후 줄 수 차이를 출력한다. `active()`가 사용자 설정도 보는지는 구현 때 `agent_rules.agent_setting()`으로 확인한다.
- M2 실행 뒤 `Grep "복잡:" .tmp/7-7/root/docs/skill-candidates.md` 결과가 1줄인지도 본다.
- 부가 확인(4행에 넣지 않음): M2를 동기 형식(`tool_result` 본문에 보고를 바로 넣고 agent-message 없음)으로 바꾼 `m2-sync.jsonl`을 새 `.tmp/7-7/root-sync/`에 넣으면 +1.

시험 4의 샘플(모두 `agent_type: implementer`. 도구 오류는 S5의 1건뿐이며, 기존 "오류가 있으면 troubleshooting 기록" 규칙에 걸리지 않도록 S5에 `docs/troubleshooting.md` Edit 1건을 넣는다. 나머지 샘플에는 편집 도구가 없다):

| 샘플 | 첫 프롬프트 | 도구 호출 | 기대 |
|---|---|---|---|
| S1 정상 | `스킬: run-experiment` | Skill(`run-experiment`), Read `a.py` 1회, Grep 1회, Bash `uv run pytest \| tail -20` | 통과 |
| S2 스킬 미호출 | `스킬: run-experiment` | Read `a.py` 1회 | 차단(K1) |
| S3 Bash cat | `스킬: 없음` | Bash `cat models/x.py` | 차단(P1) |
| S4 재독 | `스킬: 없음` | Read `a.py`, Read `a.py`(같은 범위, 사이 편집 없음) | 차단(P5) |
| S5 정당한 대체 | `스킬: 없음` | PowerShell `Get-Content a.txt` → `is_error: true`, Bash `cat a.txt`(description `대체: PowerShell 거부`), Edit `docs/troubleshooting.md` | 통과(E(2)·E(3)) |

- `run.py`는 샘플마다 `{"hook_event_name":"SubagentStop","agent_type":"implementer","agent_transcript_path":<절대 경로>,"stop_hook_active":false}`를 표준입력으로 `python dist/claude-general/hooks/check_records.py`에 넣고(작업 폴더와 `CLAUDE_PROJECT_DIR`는 저장소 루트), 표준출력에 `"decision"`이 있으면 차단으로 본다. 출력: `샘플 기대 결과 일치` 5행과 불일치 수.
- 샘플 `timestamp`는 `2099-01-01T00:00:00Z`로 둔다(`changed_since()`가 실제 git 변경을 경고하지 않게).
- 부가 확인(5행에 넣지 않음, 별도 줄로 출력): S2를 `stop_hook_active: true`로 넣으면 통과(L). S6 reviewer: `agent_type: reviewer`, 첫 프롬프트 `평가 스킬: run-experiment`, 도구 Read `a.py` 1회 → 통과(K1이 `평가 스킬:`을 읽지 않음).

## 한계

1. **명시 규칙만 잡는다.** 표의 명령 이름과 같은 범위 재독만 본다. `python -c "open(...).read()"`, `wc`, `git show`, 따옴표 안 구분자, 스킬 절차를 호출만 하고 따르지 않는 것, "더 나은 도구" 판단은 잡지 않는다. 이 부분은 reviewer 점검표에 맡긴다. `스킬:` 줄이 없으면 K1은 돌지 않는다.
2. **훅 파일은 사용자가 적용한다.** 담당은 `dist/claude-general/`와 `.tmp/7-7-apply/`만 고치고, `~/.claude/hooks/`·`~/.claude/agents/`·`.claude/agents/`는 사용자가 "적용 방법"대로 복사해야 반영된다. 적용 전에는 아무것도 막지 않는다.
3. **오탐 가능성.** PowerShell이 거부된 뒤 Python이나 `cat`으로 대체한 경우, 거부와 대체 사이에 다른 도구 호출이 끼면 E(2)가 적용되지 않아 1회 차단될 수 있다. 설계서 시험 명령의 `rg`·`grep`도 `대체:` 표시가 없으면 1회 차단된다. 이때 담당은 보고에 사유를 적고 끝내면 된다(L). Read·Grep·Glob이 훅에 거부된 뒤의 Bash 대체는 일부러 면제하지 않으므로(E(2)) 거부 사유가 정당한 경우에도 1회 차단된다.
   - (P5 예외) 두 Read 사이에 Bash·PowerShell 호출이 하나라도 있으면 재독으로 세지 않는다. 파일과 무관한 명령(`git status` 등)이 끼어도 면제되므로 실제 재독을 놓칠 수 있다.
   - (P4 예외) `ls -l` 계열은 크기·시각 확인이라 면제한다. 그 결과 `ls -la 폴더`로 목록을 보는 Glob 대체도 통과한다.
   - `cat a > b`처럼 리다이렉트로 파일을 쓰는 명령은 쓰기라 7-4b 소관이다. P1은 이를 읽기와 구분하지 않아 1회 차단될 수 있다(`대체:`로 통과).

4. **스킬 후보는 메인 transcript 한 세션 안에서만 본다.** 세션을 넘는 반복, 담당 내부 명령 순서의 반복, "순서가 틀리면 실패하는 절차"는 잡지 않는다. R1은 "반려 → 재작업 → 재평가" 한 가지 순서만 반복으로 보고, 같은 문장·다른 절차의 반복은 잡지 않는다. description에 작업 번호가 없는 호출(이 세션 68개 중 16개)은 R1·C에서 빠진다. 후보는 제안일 뿐이고 이름과 생성 여부는 사용자가 정한다.

## 남은 위험·미확인

- R1·C 측정값(R1 1건, C 4건)은 Grep 결과에 손으로 적용한 값이다. 코드로 돌린 값은 시험 11에서 나온다.
- C3("사용자 적용")는 7번대 작업처럼 보호 경로를 다루는 작업에서 거의 항상 참이다(이 세션 후보 4건 모두). 이런 작업은 C1·C2·C4 중 하나만 더 있어도 후보가 된다.
- 비동기 담당이 실행 중일 때 메인 Stop이 `docs/skill-candidates.md`를 쓰면, 그 담당의 SubagentStop에서 `changed_since()`가 범위 밖 변경으로 경고할 수 있다. 빈도 미확인.
- 일반판은 `docs/` 폴더가 있는 다른 프로젝트에도 `docs/skill-candidates.md`를 만든다.
- 매 Stop마다 메인 transcript 전체를 읽는다. reviewer 측정상 이 세션 전체 파싱이 0.08초였다.
- 후보 줄은 턴이 끝난 뒤 쓰이므로 orchestrator는 다음 턴 보고에서야 본다.
- "일반판 설치·적용" 후보의 단계 순서는 조율자 제시이며 이 설계에서 transcript로 확인하지 않았다(미확인).

- 담당 transcript에서 Skill 호출 기록은 0건이라 형식이 메인과 같은지 미확인. 시험 8에서 확인한다.
- PreToolUse 훅 거부는 `tool_result.is_error: true`로 남는다(확인됨, 형식 절). 그래서 E(2)는 직전 호출이 Bash·PowerShell일 때만 적용한다.
- 동기 담당 결과 형식은 이 세션에 없어 가정이다(부가 확인 `m2-sync`는 가정한 형식으로만 시험한다).
- 공식 문서가 transcript가 늦게 기록될 수 있다고 적었다. 마지막 몇 호출이 빠져 K1 오탐(호출했는데 미호출로 판정)이 날 수 있다. 빈도 미확인.
- 완료 기준 7의 "`~/.claude/` SHA-256 목록"은 `projects/` 아래 transcript가 매 호출 바뀌어 전체 비교가 불가능하다. 시험 7은 보호 경로(`hooks/`, `agents/`, `settings.json`)와 `skills/`로 좁혔고 reviewer가 타당하다고 판정했다. TASKS 517행 문구 수정은 planner 몫이다.
- 일반판 `ls`·`find` 금지가 다른 프로젝트에서 오탐이 많은지, 차단이 실제 행동을 바꾸는지: 미확인(측정 전).
- `agent_type` 빈 값 조건: 미확인(0001 선택 5). 빈 값이면 새 검사도 돌지 않는다.
