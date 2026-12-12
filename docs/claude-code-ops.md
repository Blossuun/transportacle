# Claude Code 운영 구조 기록

- 작업: TASKS 7-5 / 작성일: 2026-12-08 / 상태: 완료
- 목적: 운영 구조에서 바꾼 것, 이유, 측정값, 남은 일을 한 곳에서 본다. 원문 내용은 각 링크에 있다.

## 1. 바꾼 것

| 항목 | 날짜 | 상태 | 원문 |
|---|---|---|---|
| 에이전트 구조: 메인은 조율만, 담당이 계획·설계·구현·평가 | 2026-12-06 | 일부 대체됨 (훅 구현은 0010) | [0009](decisions/0009-agent-structure.md) |
| 일반판 설치: `~/.claude/` 설치, 훅은 프로젝트 `agent` 키가 있을 때만 동작 | 2026-12-06 | 채택 (설치 적용은 사용자) | [0010](decisions/0010-agent-general-install.md), [설계 0001](design/0001-agent-general-install.md) |
| 모델 배정: 판정 3역할(reviewer, designer, result-verifier) E안 | 2026-12-08 | 채택 (2026-12-08) (모델은 사용자 "추천대로" 결정) | [0012](decisions/0012-agent-operation-controls.md), [설계 0003](design/0003-agent-operation-controls.md) |
| 역할 경계: 메인 Bash 제외 유지, Bash 허용 목록은 7-4b로 옮김 | 2026-12-08 | 채택 (2026-12-08) | [0012](decisions/0012-agent-operation-controls.md) |
| 토큰 절약: 담당에 파일 내용 대신 경로와 줄 범위를 넘긴다 | 2026-12-08 | 채택 (2026-12-08) | [0012](decisions/0012-agent-operation-controls.md) 항목 7, [설계 0003](design/0003-agent-operation-controls.md) |
| read-guard 예외: `dist/claude-general/agents/` 읽기 허용 | 2026-12-08 | 사용자 결정, 적용됨 (read-guard.mjs 6행 ALLOWED, 2026-12-08 planner.md Read 통과, troubleshooting #46) | [0012](decisions/0012-agent-operation-controls.md) 항목 13, [troubleshooting #46](troubleshooting.md) |

## 2. 측정값

측정 세션: 2026-12-08. 값은 TASKS 7-5 완료 기준 4를 그대로 옮겼다. 토큰은 designer만 기록했다.

| 담당 | 실행 시간 (측정 순서대로) | 토큰 | 출처 |
|---|---|---|---|
| planner | 108초, 61초, 31초 | 미기록 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |
| reviewer | 60초, 58초, 36초 | 미기록 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |
| designer | 382초, 151초, 100초 | 18만 → 23만 → 26만 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |
| reviewer | 81초, 118초, 20초 | 미기록 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |
| implementer | 146초, 116초 | 미기록 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |
| reviewer | 158초, 85초 | 미기록 | 담당 완료 알림의 duration_ms·subagent_tokens (2026-12-08 세션) |

미확인: `logs/claude/`, `logs/runs/`와 대조하지 않았다.

## 3. 반려가 시간을 키우는 원인

| 번호 | 원인 | 근거 |
|---|---|---|
| 1 | 새 reviewer가 처음부터 다시 확인한다 | 설계 2회차 reviewer는 118초가 걸렸고 URL 3개를 다시 열었다 (2026-12-08 reviewer 보고) |
| 2 | 문제를 한 번에 다 짚지 않는다 | 설계의 웹 조사 경계 문제와 계획의 원 문제 4 누락이 2회차에서 나왔다 (2026-12-08 reviewer 보고) |
| 3 | 이어 부른 담당은 맥락이 커진다 | designer가 18만 → 23만 → 26만 토큰으로 늘었다 (위 측정표) |
| 4 | 차례를 기다린다 | 반려 1회는 메인 전달 → 수정 → 새 reviewer → 메인 판단을 거치고, 2회째는 사용자 결정을 기다린다. 추정 |
| 5 | haiku 품질이 낮다 | 모든 담당이 haiku였다(설계 0003, meta.json 80건은 메인 보고 값, 미대조). implementer가 기존 규칙을 말없이 지운 반려가 있었다. 인과는 추정 |

## 4. 반려 사유 18건 분류

정당·결과 바꿈 12, 형식 4, 메인 실수 2, 합계 18

- 정당·결과 바꿈 12: 7-3 선행, 원 문제 4, 비용 비교(C안에서 E안으로), 웹 경계, 규칙 삭제 등
- 형식 4: 처리 표 행 수, 대조 출력, 상태 문구 등
- 메인 실수 2: 승인 기록 누락, 근거를 요약만 적음
- 출처: 메인(orchestrator)이 2026-12-08 세션에서 reviewer 보고를 분류해 사용자에게 보고한 값. 원본 대조는 미확인.

## 5. 남은 일과 미확인

| 항목 | 상태 | 근거 |
|---|---|---|
| 설치 적용 | 사용자 적용 대기. INSTALL.md 6번 확인은 7-3 (대기) | TASKS 7-2(완료), 7-3, [troubleshooting #48](troubleshooting.md) |
| haiku env 제거 (`CLAUDE_CODE_SUBAGENT_MODEL`) | 사용자 설정 변경 대기 | [troubleshooting #48b](troubleshooting.md), [0012](decisions/0012-agent-operation-controls.md) |
| 7-4a 2단계 (폴더 이동·install) | 1단계 재작업 적용됨, 2단계는 7-3 뒤 | TASKS 7-4a |
| 7-4b Bash 우회 훅, 쓰기 거부 훅, disallowedTools | 보류 | TASKS 7-4b |

미확인: 토큰 규칙의 원문 근거, 반려 원인 4·5의 인과.
