# 0009. 메인은 조율만, 담당 에이전트가 계획·설계·구현·평가

> 안내: 훅 구현(판정·설치 방식)은 `docs/decisions/0010-agent-general-install.md`로 옮겼다. 이 프로젝트의 `.claude/hooks/`는 `.claude/hooks-old/`로 옮겨졌고, 판정은 `~/.claude/hooks/` 일반판이 한다.

- **상태**: 일부 대체됨 (훅 구현은 0010), 일부 대체됨(0016) (reviewer 입력을 기준 문서 묶음으로)
- **결정자**: 사용자

## 배경

메인 스레드 하나가 조사, 계획, 구현, 기록을 모두 하자 단계 사이에 멈추는 지점 없이 서둘러 진행했다(사용자 평가). 계획·설계가 맞는지, 근거가 낡지 않았는지, 필요한 것만 구현했는지를 따로 확인하는 장치도 없었다.

## 결정

- 메인 스레드는 `orchestrator`(`.claude/settings.json`의 `agent`)로 돌며 파일을 거의 쓰지 않는다(`docs/user-corrections.md`, `docs/troubleshooting.md`, 메모리만).
- 흐름: planner → reviewer → 사용자 승인 → designer → reviewer → 사용자 승인 → implementer → reviewer(+result-verifier). 반려는 단계당 2회까지, 넘으면 사용자에게. planner가 `경량`으로 표시한 작업은 설계를 건너뛴다.
- reviewer는 단계별 점검표(낡지 않았나, 근거가 적절한가, 필요한 것만인가, 완결·정확한가)로 판정하고 웹으로 근거를 직접 확인한다. 작성자의 설명은 받지 않는다.
- 감시는 훅으로 강제한다. 에이전트별 쓰기 경로는 `.claude/hooks/agent_rules.py`, 편집 전 차단은 `guard_paths.py`(PreToolUse, `agent_type` 사용), 담당 종료 시 범위 밖 변경·산출물·기록 검사는 `check_records.py`(SubagentStop). 훅·에이전트 정의·설정은 어느 에이전트도 고칠 수 없다.
- 중첩 호출은 끈다(`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`).

## 이유

- 사용자 승인이 계획과 설계 사이에 있어야 한다. 중간 관리자(개발 담당)가 설계와 구현을 한 번에 부르면 승인을 위해 멈추기 어렵다.
- 지시문은 지키지 않을 수 있고 훅은 건너뛸 수 없다. 공식 문서(code.claude.com sub-agents·hooks, 2026-12-06 확인)에 훅 입력의 `agent_type`, SubagentStop의 `agent_transcript_path`·차단이 있다.
- 담당은 맥락 없이 시작하므로 산출물 파일(TASKS 항목, 설계서)이 인수인계와 평가 대상을 겸한다.

## 버린 대안

| 안 | 버린 이유 |
|---|---|
| 3단 중첩(메인 → 개발 → 설계·구현) | 중간 승인 지점이 숨는다. 문서상 3단까지 가능하지만 구조가 보이지 않는다 |
| 단계별 리뷰어 3개 | 정의 관리만 늘어난다. 점검표를 단계별로 나눈 리뷰어 하나로 충분 |
| 지시문만으로 역할 제한 | 지금 문제(서두름)가 지시문을 지키지 않아 생겼다 |
| 메인 `tools` 허용 목록으로 제한 | 앱 전용 MCP 도구(작업 목록 등)까지 빠질 수 있어 `disallowedTools`로 막고 쓰기는 훅으로 제한 |

## 남은 위험

- 데스크톱 앱에서 `agent` 설정이 적용되는지: 확인됨(2026-12-06, 사용자 새 세션 시험, troubleshooting #42 관련). 메인 편집이 orchestrator 규칙으로 차단됨.
- Bash로 쓴 파일은 편집 전에 막지 못하고 담당 종료 시 `git status`로만 잡는다. `.gitignore` 대상(`data/`, `logs/`)은 잡지 못한다.
- 메인 Stop 훅은 이제 편집 도구로 고친 것만 본다(#34의 Bash 수정 감지는 담당 쪽으로 옮김).
- general-purpose·fork 같은 범용 에이전트는 경로 규칙 밖이다(보호 파일만 막음). orchestrator 지시문으로만 막는다.
- 단계마다 호출이 늘어 토큰과 시간이 증가한다.
