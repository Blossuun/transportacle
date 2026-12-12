# 0006. 공유 기준 문서 묶음과 반려 처리 (담당 격리 대신 공유)
- 작업: TASKS 7-8, 7-8a / 상태: 승인 (2026-12-09 사용자 승인)
- 결정 문서: `docs/decisions/0016-shared-reference-bundle.md` (초안, 이 설계와 함께 승인받는다)

## 완료 기준 (TASKS에서 그대로)

7-8 완료 기준 1~18은 `TASKS.md:662-679`, 7-8a 완료 기준 1은 `TASKS.md:697`이 원본이다. 템플릿은 "그대로" 옮기라고 하지만, 이 작업이 정하는 "사실마다 원본 1곳" 원칙에 따라 복사 대신 줄 참조로 둔다. 아래 "시험 방법" 표가 기준 번호별로 대응한다.

## 기존 사례·결정

- `docs/decisions/0009-agent-structure.md:16` "작성자의 설명은 받지 않는다", `:24` "산출물 파일이 인수인계와 평가 대상을 겸한다": 묶음 공유와 부딪힌다(정책 충돌 1). 작성자 설명을 받지 않는 원칙은 유지한다.
- `docs/decisions/0012-agent-operation-controls.md:14`(1항 반려 등급), `:17`(4항 호출 단위, 재사용 금지), `:20`(7항 재읽기 금지), `:30`(비용 추정, 호출당 입력 60,000 토큰 가정), `:45`(기각 대안 "재작업을 같은 담당에 재사용"): 정책 충돌 3·5·7.
- `docs/design/0003-agent-operation-controls.md:226`(역할 표, "산출물 경로"), `:237`(토큰 절약, "산출물 경로"): 정책 충돌 4.
- `docs/decisions/0014-domain-checklist-placement.md:10`(초안·승인 대기): 프로젝트 `.claude/agents/<역할>.md` = dist 전문 + 맨 끝 `## 분야 점검표 (프로젝트)` 절. orchestrator는 0개. 사용자 적용 절차가 이 구조를 지킨다.
- `~/.claude/hooks/agent_rules.py:27-31` 쓰기 경로: orchestrator = `docs/user-corrections.md`, `docs/troubleshooting.md`, 메모리 / planner = `TASKS.md` / designer = `docs/design/`, `docs/decisions/` / implementer = 제한 없음(설계 목록으로 제한) / reviewer = 없음. 반려 기록(`docs/troubleshooting.md`)은 orchestrator 쓰기 경로 안이다.
- `docs/troubleshooting.md`: `## 수집·운영` 머리는 5행, 다음 절 `## 데이터 소스·API`는 49행(2026-12-09 Grep). 표 범위는 "머리 줄 다음 줄부터 다음 `## ` 줄 앞까지"로 센다.
- `.claude/agents/`(2026-12-09 Grep): `## 분야 점검표 (프로젝트)` 절이 designer:59, implementer:47, planner:47, reviewer:60, result-verifier:36, source-researcher:38에 있고 모두 파일의 마지막 `## ` 절이다. orchestrator에는 없다.
- 사용자 지적 원문(`docs/user-corrections.md:7`, 12-08): "서로 역할은 달라도 보는 문서는 같으면 되잖아. 책임을 분리하랬지 격리하라고는 안했어".
- 분야 점검표 D 항목(`models/checks.py`, Brier·보정 표, `FOLD_SQL`): 이 작업은 특징·학습·확률 평가가 아니므로 해당 없음.

## 대안 비교

### 1. 묶음 위치 (완료 기준 1)

| 안 | 사실 중복 | 쓰기 주체 | 호출당 입력 | 정의 변경 범위 | 불일치 위험 | 판정 |
|---|---|---|---|---|---|---|
| (a) 작업별 공유 문서 하나 | 있음(TASKS·설계·결정의 사실을 새 파일에 옮김) | 없음: planner는 `TASKS.md`만, orchestrator는 기록 3곳만 쓸 수 있어(`agent_rules.py:27-28`) 계획 단계에 쓸 담당이 없다. designer는 설계 단계부터만 쓴다 | 공유 문서 + 원본 확인(두 벌) | 정의 5개 + 쓰기 경로 변경(훅, 사용자 적용) | 큼(복사본과 원본이 어긋남) | 버림 |
| (b) TASKS 절에 참조 문서 목록 | 작음(경로만) | planner가 작업마다 목록 작성 | 목록 + 원본 | 정의 5개(목록을 읽으라는 줄) + planner 쓰기 규칙 | 중간(작업마다 목록에서 ④ 반려 기록이나 새 결정이 빠질 수 있음, 갱신은 planner 재호출) | 버림 |
| (c) 정의에 고정 4종 목록, 작업별 실제 경로는 orchestrator가 호출 때 조립 | 없음(원본만 경로·줄 범위로 지정) | 정의는 사용자 적용, 호출별 경로는 orchestrator(Grep으로 찾음, 쓰기 없음) | 4종 원본만(줄 범위) | 정의 5개 | 작음(4종이 고정이라 빠질 항목이 없다. 경로 조립 실수는 담당이 같은 4종 규칙으로 다시 확인 가능) | **선택** |

선택 이유: (c)만 사실 복사와 새 쓰기 주체 없이 모든 담당이 같은 4종을 보게 한다. TASKS에 새 칸을 두지 않는다(작업별 결정 문서는 TASKS 절·설계서가 이미 인용한다).

### 2. 원인 2 측정 수단 (완료 기준 2)

| 안 | 효과 | 권한 영향 | 7-4b 보류 중 쓰기 우회 위험 | 정의 변경 범위 | 판정 |
|---|---|---|---|---|---|
| (a) designer에 Bash + 7-7 훅 감시 | 미확인. 설계 때 해시·diff까지 직접 잼 | designer `tools:`에 Bash 추가(`.claude/agents/` 사용자 적용) | 있음: Bash 쓰기 차단이 없어(7-4b 보류) `docs/design` 밖 쓰기를 편집 전에 막지 못하고 종료 시 `git status`로만 잡는다(0009:38). 7-7 훅은 읽기 대체만 본다 | designer frontmatter + 본문 1줄 | 버림 |
| (b) 건수·줄 번호·문구는 작성 담당이 Grep으로 직접 재고, Bash가 필요한 값(해시·diff·컴파일·테스트)은 "미확인(구현 측정)"으로 적어 implementer가 고치기 전에 먼저 잰다. result-verifier는 쓰지 않는다 | 미확인. 이번 완료 기준 대부분(건수·문구)은 Grep으로 잴 수 있다 | 없음 | 없음(도구 변경 없음) | designer 1줄, implementer 1줄 | **선택** |
| (c) 측정 스크립트를 미리 둠 | 미확인. 스크립트가 다루는 검사만 | 스크립트 실행 권한이 필요(designer는 Bash가 없어 결국 implementer 실행) | 없음 | 정의 + 새 스크립트 파일과 그 시험(작업마다 검사가 달라 유지 부담) | 버림 |

선택 이유: (b)는 도구·권한을 바꾸지 않고 7-4b 보류와 무관하며, Grep(ripgrep 기반)이 이미 대부분의 측정을 한다. 미래 대비 스크립트(c)는 넣지 않는다.

### 3. 반려 처리

| 항목 | 안 | 판정과 이유 |
|---|---|---|
| 이어서 고치기 | (가) 작성 담당에게 SendMessage, 실패하면 새로 부름 / (나) 지금처럼 새로 부르고 사유만 | (가) 선택. 공식 문서: 끝난 담당에 SendMessage를 보내면 새 `Agent` 호출 없이 재개되고 대화 기록 전부를 유지한다(근거 표). orchestrator 관측 1건(2026-12-09)도 재개됨. (나)는 반려 4회 중 3회가 "바뀐 줄의 새 문제"였다는 분석(원문 기록 미확인)의 원인이다. reviewer는 독립성을 위해 매번 새로 부른다 |
| 계획 단계 평가 범위 | (가) 계획 열을 5가지(목표, 범위, 하지 않을 것, 완료 기준 측정 가능성, 정책 충돌)로 줄이고 명령 세부는 설계로 / (나) 지금 표 유지 | (가) 선택. 현재 `reviewer.md:37-41` 계획 열 대조: 낡지 않았나 → "정책 충돌"로 고침, 근거 → 목표(유지), 필요한 것만 → 범위·하지 않을 것(유지), 완결 → 측정 가능성(명령 세부 제외 문구 추가), 맞는 스킬 → TASKS 담당·도구 칸 이름 확인이라 범위의 일부로 유지 |
| 조건부 통과 | (가) 중대만, 수정 합계 2줄 이하, 반려 한도에 세지 않음 / (나) 중대 전부 허용 / (다) 두지 않음 | (가) 선택. (나)는 중대 반려를 사실상 없애 게이트를 낮춘다. (다)는 한 줄 수정에도 재평가 호출이 든다. 치명은 조건부 통과 금지 |

조건부 통과 규칙(0016에 같은 내용):
- 등급 대응: 치명 → 반려(조건부 통과 금지). 중대 → 반려, 단 중대 수정이 합쳐 2줄 이하이고 줄마다 파일·줄·바꿀 문구를 적을 수 있으면 조건부 통과. 문구만 → 통과(지금과 같음).
- 반려 한도: 조건부 통과는 반려 2회에 세지 않는다. orchestrator가 Grep으로 확인했을 때 바꿀 문구가 그 파일에 없으면 그때 반려 1회로 세고 reviewer를 새로 부른다.
- 처리: 작성 담당이 SendMessage로 이어서 고친다 → orchestrator는 Grep으로 문구 반영만 확인 → 재평가 없이 사용자 승인 단계로 간다. 반려 기록 줄은 적지 않는다(반려가 아니다).

## 선택

1. 묶음은 (c): 정의 5개에 고정 4종, 호출 때 orchestrator가 경로·줄 범위로 조립한다.
2. 측정은 (b): Grep 자체 측정 + "미확인(구현 측정)"을 implementer가 먼저 잰다.
3. 반려 처리: 작성 담당 SendMessage 이어서 고치기, 계획 단계 평가 범위 5가지, 중대 2줄 이하 조건부 통과(치명 금지, 한도 불산입).
4. 결정 0016 신설. 0009·0012는 상태 줄에만 `일부 대체됨(0016)`을 더한다(이 설계 단계에서 designer가 함께 고침, 본문 불변).

### 묶음 4종 조립 규칙 (orchestrator)

- ① `TASKS.md`의 작업 행 줄과 세부 절 줄 범위(Grep `^\| <번호> \|`와 `^<번호> 세부`).
- ② `docs/design/`에서 Grep `작업: TASKS.*[ ,]<번호>\b`로 찾은 설계서(없으면 생략). 앞쪽 `[ ,]`로 `17-8`에, 뒤쪽 `\b`로 `7-8a`에 `7-8`이 걸리지 않게 한다.
- ③ ①·②가 인용한 `docs/decisions/` 문서. 상태가 전부 "대체됨"인 것만 뺀다. "일부 대체됨"은 넣고, 대체한 결정(예: 0016)도 넣는다.
- ④ `docs/troubleshooting.md`에서 Grep `\| \[<번호> [^\]]+ 반려\]` 결과 중 `## 수집·운영` 표 범위(머리 줄 다음 줄 ~ 다음 `^## ` 줄 앞)에 든 줄. 7-8 적용 전 머리말 없는 반려 줄은 대상이 아니다.

### 반려 기록 형식 (orchestrator, `## 수집·운영` 표 맨 위)

`| <직전 #+1> | <MM-DD> | [<번호> <계획|설계|구현> 반려] <사유 요지 한 문장> | 등급: 치명 또는 등급: 중대 | <수정 내용 한 줄 또는 "수정 대기"> | ⏳ |` — 그 단계가 재평가 통과 또는 조건부 통과 확인(Grep 반영 확인)으로 끝날 때 같은 줄 상태를 ✅로 고친다. 문구만 있는 통과와 조건부 통과는 적지 않는다(조건부 통과가 Grep 확인에서 어긋나 반려로 바뀌면 적는다).

## 정책 충돌 표 (완료 기준 8)

공통 원칙: 결정 문서 본문은 고치지 않는다. 바뀌는 내용은 0016에 적고 옛 결정은 상태 줄에만 `일부 대체됨(0016)`을 더한다.

| # | 현재 정책 (위치) | 처리 | 줄 단위 변경안 |
|---|---|---|---|
| 1 | 0009:16 "작성자의 설명은 받지 않는다", `reviewer.md:8` "산출물과 완료 기준만으로", `reviewer.md:29` "산출물 경로" | 바꿈(0009 본문 유지, 상태 줄만) | 0009:5 상태 줄에 `, 일부 대체됨(0016)` 추가(완료). `reviewer.md:8` 끝 문장 → "작성자의 설명이 아니라 기준 문서 묶음과 완료 기준으로 판단한다." `reviewer.md:29` → "단계(`계획` \| `설계` \| `구현`), TASKS 작업 번호, 기준 문서 묶음 경로(구현은 바꾼 파일 목록도). 설계·구현은 orchestrator가 넘긴 `평가 스킬:` 줄도." 작성자 설명 금지(`reviewer.md:22`)는 유지 |
| 2 | `orchestrator.md:15`, `:34`, `:44`의 "산출물 경로" | 바꿈 | `:15` → "담당에게 기준 문서 묶음 경로·작업 번호·줄 범위 전달". `:34` → "2. **계획 평가**: `reviewer`에 단계 `계획`, 묶음 경로와 작업 번호만 넘긴다. planner의 설명은 넘기지 않는다." `:44` 첫 문장 → "앞 담당의 긴 설명 대신 묶음 경로와 작업 번호를 넘긴다." 같은 흐름의 `:36`·`:38`·`:39`도 "묶음 경로와 작업 번호"로 맞춘다(아래 바꿀 파일) |
| 3 | 0012:20 7항 "같은 실행에서 이미 읽은 파일은 다시 읽지 않는다"(전역 CLAUDE.md 같은 문구), 0012:30 비용 추정 | 유지(해석만 0016에): "같은 실행"은 한 호출. 재읽기 금지는 한 호출 안에서만 적용하고 담당은 호출마다 묶음을 다시 읽는다. 이어서 고치기(재개)는 같은 호출 맥락이라 마지막으로 읽은 뒤 바뀐 파일만 다시 읽는다 | 0012 상태 줄에 `일부 대체됨(0016)`(완료). `orchestrator.md:48`, `reviewer.md:31`에 "한 호출 안에서만" 문장(아래). 비용 영향 미확인 |
| 4 | `docs/design/0003-agent-operation-controls.md:226`, `:237` "산출물 경로" | 유지(설계 기록이라 고치지 않음) | 0016 "대체 범위"에 두 줄을 적는다. 0003 상태 줄도 고치지 않는다(설계서는 결정이 아니라 승인 당시 기록) |
| 5 | `orchestrator.md:27` "재작업을 같은 담당 재사용으로 처리", `:46` "reviewer와 implementer를 재사용하지 않는다", 0012:17(4항), 0012:45(기각 대안) | 바꿈 | `:27` 줄 삭제. `:46` → "- **호출 단위**: reviewer는 평가·재평가마다 새로 부르고 재사용하지 않는다. 작성 담당(planner·designer·implementer)은 단계 처음에 새로 부르고, 반려나 조건부 통과 뒤에는 그 산출물을 만든 담당에게 SendMessage로 사유를 보내 이어서 고치게 한다(SendMessage가 거부되면 새로 부르고 사유와 묶음 경로를 넘긴다). 보고에 호출 목록(담당명, 단계, 순번, 이어 고치기 여부)을 적는다." 0012 본문 불변, 상태 줄만(완료), 번복은 0016 |
| 6 | `reviewer.md:35-41` 점검표 계획 열 | 바꿈 | `:37` 계획 칸 → "정책 충돌: 현재 결정 문서와 부딪히는 점과 처리를 적었다. \"대체됨\" 문서 인용 없음". `:40` 계획 칸 → "완료 기준마다 확인할 검사가 있다(명령 세부는 보지 않는다)". `:38`·`:39`·`:41` 계획 칸 유지(목표, 범위·하지 않을 것, TASKS 칸 스킬 이름). 표 바로 뒤에 "계획 단계 평가 범위" 문장 추가(아래) |
| 7 | `reviewer.md:48` "치명 또는 중대가 하나라도 있으면 반려", `:49` 한도, `orchestrator.md:42` 등급·한도, 0012:14(1항) | 바꿈 | `reviewer.md:48`·`:49`, `orchestrator.md:42`를 아래 문구로. 0012 본문 불변, 상태 줄만(완료) |

## 바꿀 파일

구현(implementer)은 아래 1~6만 고친다. 줄 번호는 2026-12-09에 읽은 dist 기준이며, 구현 때는 줄 번호가 아니라 인용한 지금 문구로 찾는다. 7-6·7-7 적용으로 문구가 달라져 찾을 수 없으면 멈추고 보고한다. 아래 바꿀 문구 안의 `\"`는 `"`로, 표·인용 안의 `\|`는 `|`로 실제 문자를 쓴다(이 설계서의 마크다운 이스케이프일 뿐이다). 정규식 안의 `\|`·`\[`·`\]`·`\b`는 그대로 둔다.

1. `dist/claude-general/agents/orchestrator.md`
   - `:14` → "- 담당을 단계 순서대로 호출(reviewer는 매번 새로, 작성 담당은 반려 뒤 이어서)"
   - `:15` → "- 담당에게 기준 문서 묶음 경로·작업 번호·줄 범위 전달"
   - `:27` "- 재작업을 같은 담당 재사용으로 처리" 줄 삭제
   - `:33` 끝에 " 기존 작업을 고치면 묶음 경로와 작업 번호도 넘긴다." 추가
   - `:34` → "2. **계획 평가**: `reviewer`에 단계 `계획`, 묶음 경로와 작업 번호만 넘긴다. planner의 설명은 넘기지 않는다."
   - `:36` 첫 문장 → "4. **설계**: `designer`에 묶음 경로와 작업 번호를 넘긴다."(뒤 문장 유지)
   - `:38` → "6. **구현**: `implementer`에 묶음 경로와 작업 번호를 넘긴다(경량이면 묶음에 설계서가 없다)."
   - `:39` 첫 문장 → "7. **구현 평가**: `reviewer`에 단계 `구현`, 묶음 경로와 작업 번호, implementer가 보고한 바꾼 파일 목록을 넘긴다."(뒤 문장 유지)
   - `:42` → "- **반려 등급**: 등급은 셋이다. **치명**: (지금 정의 그대로). **중대**: (그대로). **문구**: (그대로). 반려 한도 2회는 치명·중대 반려만 센다. **조건부 통과**는 reviewer가 치명 없이 중대 수정이 합쳐 2줄 이하일 때만 낸다(치명에는 조건부 통과가 없다). 작성 담당이 고치면 reviewer가 적은 파일에 바꿀 문구가 들어갔는지 Grep으로만 확인하고 재평가 없이 승인 단계로 넘긴다. 문구가 없으면 반려 1회로 세고, 작성 담당이 먼저 다시 고친 뒤 reviewer를 새로 부른다. 한 단계에서 반려가 2회에 이르면 이 순서보다 멈춤이 우선이며, 멈추고 사용자에게 사유를 보인다."
   - `:44` 첫 문장 → "- **담당 사이 전달**: 앞 담당의 긴 설명 대신 묶음 경로와 작업 번호를 넘긴다."(뒤 문장 유지)
   - `:44` 뒤에 새 줄: "- **기준 문서 묶음**: 모든 담당이 같은 묶음을 읽는다. 부르기 전에 경로와 줄 범위로 만든다(내용 복사 금지): ① 작업 번호의 TASKS.md 행과 세부 절, ② `docs/design/`에서 Grep `작업: TASKS.*[ ,]<번호>\b`로 찾은 설계서(있을 때), ③ ①·②가 인용한 결정 문서(상태가 전부 \"대체됨\"인 것만 빼고, \"일부 대체됨\"이면 대체한 결정도 넣는다), ④ 같은 작업 번호의 반려 기록 줄(머리말 `[작업번호 단계 반려]`, Grep `\| \[<번호> [^\]]+ 반려\]` 결과 중 아래 반려 기록 표 범위 안). 사실마다 원본 1곳, 다른 곳은 링크."
   - 그 뒤 새 줄: "- **반려 기록**: 반려할 때마다 `docs/troubleshooting.md`의 `## 수집·운영` 표(없으면 첫 표) 맨 위에 한 줄을 적는다. `#`은 직전 값 + 1, 날짜는 반려일, 문제 칸은 머리말 `[작업번호 단계 반려]`(작업 번호와 단계 계획·설계·구현) 뒤에 사유 한 문장, 원인 칸은 `등급: 치명` 또는 `등급: 중대`, 조치 칸은 수정 내용 한 줄(전에는 \"수정 대기\"), 상태는 ⏳(그 단계가 재평가 통과 또는 조건부 통과 확인으로 끝날 때 ✅). 문구만 있는 통과와 조건부 통과는 적지 않는다(조건부 통과가 Grep 확인에서 어긋나 반려로 바뀌면 적는다)."
   - `:46` → 정책 충돌 5의 문구
   - `:48` → "- **토큰 절약**: 담당에게는 경로와 줄 범위만 넘긴다. 재읽기 금지는 한 호출 안에서만 적용한다(담당은 호출마다 묶음을 다시 읽고, 이어서 고칠 때는 마지막으로 읽은 뒤 바뀐 파일만 다시 읽는다)."
2. `dist/claude-general/agents/reviewer.md`
   - `:8` 끝 문장, `:29` → 정책 충돌 1의 문구
   - `:29` 뒤에 새 줄: 공통 묶음 줄(아래 "공통 줄")
   - `:31` → "토큰: 치명·중대 항목부터 확인한다. 재읽기 금지는 한 호출 안에서만 적용하고, 평가·재평가마다 묶음을 처음부터 읽는다."
   - `:31` 뒤에 새 줄: "재평가: 첫 평가에서 막는 사유를 한 번에 모두 적는다. 재평가는 직전 반려 사유 항목별 충족 여부를 적고, 묶음 재읽기로 새로 생긴 문제를 본다. 바뀐 줄만 보는 diff 범위는 두지 않는다."
   - `:37`·`:40` 계획 칸 → 정책 충돌 6의 문구
   - 표 뒤(`:42`와 `:43` 사이) 새 줄: "계획 단계 평가 범위: 목표, 범위, 하지 않을 것, 완료 기준의 측정 가능성, 정책 충돌만 본다(표의 \"맞는 스킬\" 계획 칸은 TASKS 담당·도구 칸의 이름 확인이라 범위에 든다). rg 패턴, 종료 코드, 표 칸 이름 같은 명령 수준 세부는 설계 단계에서 보며 계획 단계의 반려 사유로 쓰지 않는다."
   - `:48` → "- 판정: 치명이 있으면 반려한다(치명에는 조건부 통과를 쓰지 않는다). 중대가 있으면 반려하되, 중대 수정이 합쳐 2줄 이하이고 줄마다 파일·줄·바꿀 문구를 적을 수 있으면 조건부 통과로 둔다. 문구만 있으면 판정은 통과이고 수정 목록을 보고에 붙인다."
   - `:49` → "- 반려 한도 2회는 치명·중대 반려만 센다. 조건부 통과는 세지 않는다(고친 문구가 orchestrator 확인에서 없으면 그때 반려 1회)."
   - `:55` → "판정: 통과 | 조건부 통과 | 반려"
   - `:57` 뒤에 두 줄: "조건부 통과 수정: 파일:줄 \| 지금 문구 \| 바꿀 문구 (합쳐 2줄 이하)" / "직전 반려 사유 대조(재평가일 때): 항목별 충족·미충족"
3. `dist/claude-general/agents/planner.md`
   - `## 하면 안 되는 일` 끝(`:23` 뒤)에 새 줄: "- 완료 기준에 rg 패턴·종료 코드·표 칸 이름 같은 명령 세부 쓰기(설계 몫. 계획에는 확인할 검사만 적는다)"
   - `:27` 뒤에 새 줄: 공통 줄(불릿 기호 없이 문단으로)
   - `:37` "수치·파일·명령으로 확인 가능한 것만" → "수치·파일·검사로 확인 가능한 것만"
   - `:45` → "작업 번호, 완료 기준, 요청 항목별 대조(충족·미충족·미확인), 경량 여부, 미확인, 제안(있으면). 여섯 줄 안팎."
4. `dist/claude-general/agents/designer.md`
   - `## 원칙` 끝(`:36` 뒤)에 새 줄 두 개: 공통 줄 / "- 자체 측정: 건수·줄 번호·문구 존재는 Grep으로 직접 세어 적는다. 해시·diff·컴파일·테스트 출력처럼 Bash가 필요한 값은 \"미확인(구현 측정)\"으로 적고 시험 방법에 명령을 둔다."
   - `:57` → "설계서 경로, 선택 한 줄, 바꿀 파일 수, 완료 기준별 대조(충족·미충족·미확인), 미확인."
5. `dist/claude-general/agents/implementer.md`
   - `## 원칙` 끝(`:37` 뒤)에 새 줄 두 개: 공통 줄 / "- 설계서에 \"미확인(구현 측정)\"으로 적힌 값은 파일을 고치기 전에 먼저 재서 보고에 적는다. 설계 값과 달라 설계를 바꿔야 하면 멈추고 보고한다."
   - `:45` → "바꾼 파일 목록, 완료 기준별 대조(충족·미충족·미확인)와 확인 명령·출력 끝부분, 남긴 기록, 설계와 다른 점, 미확인."
6. `TASKS.md` 328행(7-8) 상태 칸만(구현 결과 기록). 오류가 나면 `docs/troubleshooting.md`(CLAUDE.md 기록 규칙).

공통 줄(planner·designer·implementer·reviewer 같은 문장):
"- 기준 문서 묶음: 시작할 때 orchestrator가 넘긴 묶음(① 작업 번호의 TASKS.md 절, ② 설계서(있을 때), ③ 관련 결정(상태가 전부 \"대체됨\"인 것만 뺀다), ④ `docs/troubleshooting.md`의 같은 작업 번호 반려 기록 줄, 머리말 `[작업번호 단계 반려]`)을 넘겨받은 줄 범위대로 모두 읽는다. 모든 담당이 같은 묶음을 본다. 사실마다 원본 1곳, 다른 곳은 링크."

이 설계 단계에서 designer가 이미 고친 것(구현 대상 아님): `docs/decisions/0009-agent-structure.md:5`, `docs/decisions/0012-agent-operation-controls.md:2` 상태 줄, `docs/decisions/0016-shared-reference-bundle.md` 신설, 이 설계서.

사용자 적용 대상(어느 에이전트도 못 고침): `.claude/agents/orchestrator.md`, `planner.md`, `designer.md`, `implementer.md`, `reviewer.md`. `result-verifier.md`·`source-researcher.md`는 바꾸지 않는다.

변경하지 않는 것: `dist/claude-general/agents/result-verifier.md`, `source-researcher.md`, 훅, settings, `docs/design/0003-*`.

## 시험 방법

명령은 저장소 루트에서 implementer 또는 reviewer가 Bash로 실행한다. "같은 줄"은 rg의 한 물리 줄이다. 정의 파일의 불릿과 문단은 한 물리 줄이므로 "같은 문단"도 같은 물리 줄로 판정한다(아래 15·16·18의 한 줄 패턴).

준비(구현 전): `.tmp/7-8/before/`에 `dist/claude-general/agents/*.md` 7개를 복사한다. `.claude/`와 `~/.claude/`의 파일별 SHA-256 목록을 `.tmp/7-8/hash-before.txt`에 남긴다(구현 뒤 같은 명령으로 `.tmp/7-8/hash-after.txt`를 만들어 비교).

표 범위 세기(④, 7-8a 공통): 아래 한 줄이 `## 수집·운영` 머리 줄 다음 ~ 다음 `## ` 줄 앞에서 패턴에 맞는 줄 수와 줄 번호를 낸다. `<번호>`에 작업 번호.
`python -c "import re,sys;L=open('docs/troubleshooting.md',encoding='utf-8').read().splitlines();s=L.index('## 수집·운영');e=next((i for i in range(s+1,len(L)) if L[i].startswith('## ')),len(L));p=re.compile(r'\| \['+re.escape(sys.argv[1])+r' [^\]]+ 반려\]');h=[i+1 for i in range(s+1,e) if p.search(L[i])];print(len(h),h)" <번호>`
orchestrator(Bash 없음)는 Grep `^## `와 Grep 패턴의 줄 번호를 비교해 같은 범위만 센다.

| 기준 | 명령·절차 | 기대 |
|---|---|---|
| 1 | 이 설계서 "대안 비교 1" 표와 "선택 이유" 줄 출력 | 표 1개, 선택 (c), 이유 1행 |
| 2 | "대안 비교 2" 표와 "선택 이유" 줄 출력 | 표 1개, 선택 (b), 이유 1행 |
| 3 | `rg -n "상태.*0016" docs/decisions/0009-agent-structure.md`; `rg -c "reviewer 입력" docs/decisions/0016-*.md`; `rg -c "한 호출 안에서" docs/decisions/0016-*.md`; `rg -c -F "이어서 고치기" docs/decisions/0016-*.md`; `rg -c -F "계획 단계 평가 범위" docs/decisions/0016-*.md`; `rg -c -F "조건부 통과" docs/decisions/0016-*.md`; `rg -n -F "일부 대체됨(0016)" docs/decisions/0009-agent-structure.md docs/decisions/0012-agent-operation-controls.md` | 각 1 이상. 마지막은 0009:5, 0012:2 각 1줄. 상태 줄 형식은 "기존 상태, 일부 대체됨(0016) (대체 항목. 0016 승인 대기 날짜)" |
| 4 | `diff -rq .tmp/7-8/before dist/claude-general/agents` | 다른 파일이 정확히 designer, implementer, orchestrator, planner, reviewer 5개 |
| 5 | `rg -c "기준 문서 묶음" dist/claude-general/agents` | 위 5개 파일 각각 1 이상 |
| 6 | `rg -n "산출물 경로와 작업 번호" dist/claude-general/agents/orchestrator.md`(0건, 종료 코드 1); `rg -n "산출물 경로" .tmp/7-8/before/orchestrator.md .tmp/7-8/before/reviewer.md`(구현 전 4줄: 15·34·44, 29) 와 같은 명령의 구현 후 dist 결과(0건) 대조, `rg -n "묶음 경로" dist/claude-general/agents/orchestrator.md dist/claude-general/agents/reviewer.md`로 바뀐 줄 출력; `rg -c "충족·미충족·미확인" dist/claude-general/agents/planner.md dist/claude-general/agents/designer.md dist/claude-general/agents/implementer.md` | 4줄 모두 "묶음 경로"로 바뀜(유지 0). 세 파일 각 1 이상 |
| 7 | `rg -c "직전 반려 사유" dist/claude-general/agents/reviewer.md`; `rg -c "묶음 재읽기" dist/claude-general/agents/reviewer.md` | 각 1 이상 |
| 8 | 이 설계서 "정책 충돌 표" 출력 | 7행, 처리 칸 빈칸 0 |
| 9 | `rg -n "3103\|216000107\|41007164\|uv\.lock\|compose\.yaml\|analyze-step\|check-collection\|probe-source\|run-experiment\|HANDOFF\|2023-12\|staOrder\|collector/\|pipeline/\|models/\|analysis/\|flink/\|tools/\|db/\|catalog/" dist/claude-general` (패턴은 `TASKS.md:348` 그대로, 표 안이라 `\|`로 적음) | 0건 |
| 10 | 사용자 적용 절차의 (1)·(4) 출력 | 4개 파일 개수 1·해시 전후 동일, orchestrator `rg -c` 출력 없음·종료 코드 1 |
| 11 | `rg -c "사실마다 원본 1곳" dist/claude-general/agents` | 5개 파일 각 1 이상 |
| 12 | `rg -n "묶음 경로와 작업 번호" dist/claude-general/agents/orchestrator.md` | 1 이상 |
| 13 | `rg -n "한 호출 안에서만" dist/claude-general/agents/orchestrator.md dist/claude-general/agents/reviewer.md` | 두 파일 각 1 이상 |
| 14 | `rg -n "수집·운영" dist/claude-general/agents/orchestrator.md`; `rg -n -F "[작업번호 단계 반려]" dist/claude-general/agents/orchestrator.md` | 첫 명령은 "반려 기록" 줄 1줄이고 그 줄에 "작업 번호", "단계", "등급", "사유"가 모두 있다(묶음 줄은 표 이름을 쓰지 않아 걸리지 않는다). 둘째 1 이상 |
| 15 | `rg -c -F "[작업번호 단계 반려]" dist/claude-general/agents`(판정용); `rg -c "\| \[작업번호 [^\]]+ 반려\]" dist/claude-general/agents`(참고 출력) | 이중 패턴 정리: 정의에는 머리말 리터럴만 쓰므로 판정은 `-F` 결과로 하고 5개 파일 각 1 이상이면 통과. 정규식은 troubleshooting 표 줄(앞에 `\| `가 있음)을 찾는 패턴이라 정의에서는 0이 정상이며 출력만 한다 |
| 16 | `rg -n -F "SendMessage" dist/claude-general/agents/orchestrator.md`(1 이상); `rg -n -F "재작업을 같은 담당 재사용으로 처리" …/orchestrator.md`(0건); `rg -n -F "reviewer와 implementer를 재사용하지 않는다" …/orchestrator.md`(0건); 같은 줄 판정: `rg -n "^- \*\*호출 단위\*\*: reviewer는.*새로.*작성 담당.*SendMessage.*이어서 고치" dist/claude-general/agents/orchestrator.md` | 마지막 1줄 |
| 17 | `rg -n -F "계획 단계 평가 범위" dist/claude-general/agents/reviewer.md`(1 이상); `rg -n -F "rg 패턴" dist/claude-general/agents/planner.md`(1 이상). 금칙 실증: `rg -n "^## " dist/claude-general/agents/planner.md`로 `## 하면 안 되는 일`과 다음 `## ` 줄 번호를 내고, "rg 패턴" 줄 번호가 그 사이임을 대조. reviewer 쪽은 `rg -n "계획 단계 평가 범위.*명령 수준 세부.*반려 사유로 쓰지 않는다" dist/claude-general/agents/reviewer.md` 1줄 | "rg 패턴" 줄이 금지 절 안. 실제 planner가 명령 세부를 안 쓰는지는 적용 뒤 행동이라 미확인 |
| 18 | `rg -n -F "조건부 통과" dist/claude-general/agents/reviewer.md dist/claude-general/agents/orchestrator.md`(파일별 1 이상); `rg -n "치명.*조건부 통과\|조건부 통과.*치명" …/reviewer.md …/orchestrator.md`(1 이상); `rg -n -F "하나라도 있으면 반려" dist/claude-general/agents/reviewer.md`(0건); 같은 문단 판정: `rg -n "^- 판정: 치명이 있으면 반려한다\(치명에는 조건부 통과를 쓰지 않는다\)\. 중대.*2줄 이하.*조건부 통과" dist/claude-general/agents/reviewer.md` | 마지막 1줄 |
| 7-8a 1 | 대상 작업 3건마다 위 "표 범위 세기" 한 줄 실행; 집계 줄 번호는 Grep `\[7-8a 집계\]`; 집계 줄이 표 범위 안이고 수치가 같은지 대조. 집계 줄 형식: `\| <#> \| <MM-DD> \| [7-8a 집계] <번호1> n1, <번호2> n2, <번호3> n3, 합 N \| 7-8 적용 뒤 경량 아닌 작업 3건(건수 부족이면 "미확인(건수 n)") \| 효과 판정 없음 \| ✅ \|`. `[7-8a 집계]`는 `반려]`로 끝나지 않아 ④ 패턴에 걸리지 않는다 | 수치 일치, 집계 줄 1 |

시험 후 공통: `.claude/`와 `~/.claude/`의 SHA-256 목록이 구현 전후 같다(implementer는 보호 경로를 고치지 않는다).

## 사용자 적용 절차 (완료 기준 10)

`.claude/agents/`는 보호 경로라 사용자가 한다. 저장소 루트 PowerShell 기준.

1. 적용 전 기록: 대상 4개(planner, designer, implementer, reviewer)마다 절 개수와 절 해시를 적는다. 절은 `## 분야 점검표 (프로젝트)` 줄부터 파일 끝까지다(현재 네 파일 모두 마지막 `## ` 절, 2026-12-09 Grep). 텍스트 모드로 읽어 줄 끝 차이를 없앤다.
   `foreach ($r in 'planner','designer','implementer','reviewer') { python -c "import sys,hashlib;t=open(sys.argv[1],encoding='utf-8').read();h='\n## 분야 점검표 (프로젝트)\n';i=t.find(h);s=t[i+1:].rstrip('\n') if i>=0 else '';print(sys.argv[1],t.count(h),hashlib.sha256(s.encode()).hexdigest())" ".claude/agents/$r.md" }`
   전체 해시도 남긴다: `Get-FileHash .claude/agents/*.md | Select Hash,Path`.
2. 교체(4개): dist 전문 + 빈 줄 + 보존한 절.
   `foreach ($r in 'planner','designer','implementer','reviewer') { python -c "import sys;d,p=sys.argv[1],sys.argv[2];h='\n## 분야 점검표 (프로젝트)\n';t=open(p,encoding='utf-8').read();i=t.find(h);assert i>=0;open(p,'w',encoding='utf-8',newline='\n').write(open(d,encoding='utf-8').read().rstrip('\n')+'\n\n'+t[i+1:])" "dist/claude-general/agents/$r.md" ".claude/agents/$r.md" }`
3. orchestrator: `Copy-Item dist/claude-general/agents/orchestrator.md .claude/agents/orchestrator.md` (점검표 절 0개 유지).
4. 적용 후 확인: (1)의 명령을 다시 실행해 4개 파일의 개수(1)와 절 해시가 전후 같은지 본다. `rg -c "## 분야 점검표 \(프로젝트\)" .claude/agents/orchestrator.md` 출력 없음·종료 코드 1. `Get-FileHash`로 result-verifier·source-researcher 해시가 전과 같은지 본다. 이어서 `rg -c "기준 문서 묶음" .claude/agents`로 5개 파일 반영을 본다.
5. 반영은 새 세션부터다. 결과를 `docs/troubleshooting.md`에 한 줄로 적는다(orchestrator).

## 남은 위험·미확인

- 선행 작업 상태: 7-7·7-6 사용자 적용, 7-4a 1단계 설치는 TASKS 상태 칸 기준 "확인 필요"다. 구현은 인용 문구로 위치를 찾고, 못 찾으면 멈춘다.
- SendMessage 재개: 공식 문서와 orchestrator 관측 1건뿐이다. 공식 문서는 "Before v2.1.304" 버전에서 끝난 직후 재개한 담당이 최근 작업을 잊을 수 있다고 적었다. 사용자 Claude Code 버전은 미확인. 재개된 담당에서 `guard_paths.py`(PreToolUse)의 `agent_type`과 `check_records.py`(SubagentStop)가 다시 동작하는지 미확인.
- 반려 감소 효과, 묶음 재읽기의 호출당 입력·비용 영향: 미확인(측정 전). 0012:30 비용 추정은 고치지 않았다.
- 조건부 통과 남용(중대를 2줄로 쪼개 적기)은 reviewer 판단에 달린다. 이를 막는 훅은 없다. orchestrator는 Grep으로 문구 반영만 보므로 지정 줄 밖 변경과, 구현 단계에서 고친 뒤 테스트를 다시 돌리지 않은 것은 잡지 못한다(미확인, 사용자 승인 때 판단).
- "반려 4회 중 3회가 바뀐 줄의 새 문제" 분석의 원문 기록: 미확인.
- 일반판에 `## 수집·운영` 표 이름이 들어간다. 그 절이 없는 프로젝트는 "첫 표"로 적는다. 금칙어 패턴에는 걸리지 않는다.
- planner 정의의 "\"대체됨\" 문서를 근거로 인용" 금지와 "일부 대체됨" 문서의 묶음 포함이 헷갈릴 수 있다. 묶음 규칙은 "전부 대체됨만 뺀다"로 적었다.
- 0009·0012 상태 줄은 0016 승인 전에 바꿨다(오케스트레이터 지시). 0016이 반려·기각되면 두 상태 줄의 `, 일부 대체됨(0016) …` 부분을 되돌려야 한다.
- `.claude/agents/result-verifier.md`·`source-researcher.md`의 점검표 절과 결정 0014 대상의 일치 여부: 미확인(범위 밖).
- 정의 파일 줄 끝(LF/CRLF): 미확인. 적용 절차는 텍스트 모드로 절 해시를 비교하므로 영향이 없고, 파일 전체 해시는 달라질 수 있다.

## 근거

| 내용 | 날짜 | URL·위치 | 원문 확인 |
|---|---|---|---|
| "Claude uses the `SendMessage` tool with the agent's ID or name as the `to` field to resume it." "Resumed subagents retain their full conversation history, including all previous tool calls, results, and reasoning." "Before v2.1.304, a subagent that Claude messaged or resumed right after it finished could forget its most recent work." | 조회 2026-12-09, 페이지 날짜 표기 없음(버전 v2.1.304·v2.1.319 언급으로 최근 자료로 판단) | https://code.claude.com/docs/en/sub-agents | 예(WebFetch 인용, 앞 100,000자만 읽음) |
| 끝난 planner·reviewer에 SendMessage를 보내자 "Resuming agent …"를 반환하며 재개, 두 담당 모두 이어서 작업 완료 | 2026-12-09 | orchestrator 관측 1건(이 세션) | 이 작업자는 직접 보지 못함 |
| 담당별 쓰기 경로 | 2026-12-09 | `~/.claude/hooks/agent_rules.py:27-31` | 예(Grep) |
| `## 수집·운영` 5행, 다음 절 49행 | 2026-12-09 | `docs/troubleshooting.md` | 예(Grep) |
| 사용자 지적 원문 | 12-08 | `docs/user-corrections.md:7` | 예 |
| 반려 4회 중 3회가 "바뀐 줄의 새 문제" | 2026-12-09 | `TASKS.md:652`(coordinator 분석) | 원문 기록 미확인 |
