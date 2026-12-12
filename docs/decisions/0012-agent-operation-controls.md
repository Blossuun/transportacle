# 0012. 운영 규칙 보강: 반려 등급, 작업 분류, 호출·커밋 규칙, 역할 경계, 토큰, 담당 모델 (7-4a)
- **상태**: 채택 (2026-12-08 사용자 승인, 7-4a), 일부 대체됨(0016) (1항 판정에 조건부 통과, 4항·기각 대안의 작성 담당 재사용 번복, 7항은 유지하고 "같은 실행"을 한 호출로 해석). 설계서 `docs/design/0003-agent-operation-controls.md`
- **결정자**: 사용자
- **범위**: 7-4a만 다룬다. Bash 허용 목록 훅, 쓰기 거부 훅, `disallowedTools`의 Bash 여부는 7-4b(보류)로 옮겼다.
- **짝**: 0009(메인은 조율만, 메인 Bash 제외 유지), 0010(일반판 설치, Bash 남은 위험은 7-4b 대상)

## 배경
- 2026-12-06 세션에서 반려 한도가 문구 지적으로 소진됐다(문제 1), 분류 없는 운영 작업을 메인이 직접 했다(문제 2), 담당에게 기억으로 틀린 수치를 전달했다(문제 3, #44), 담당을 재사용해 맥락이 남았다(문제 5), 커밋 대상에 다른 세션 파일이 섞일 위험이 있었다(문제 10).
- 담당 정의 7개에 `model`이 없다. 사용자 설정 `env`의 `CLAUDE_CODE_SUBAGENT_MODEL: haiku`가 적용된 것으로 관측된다. 2026-12-08 세션 `subagents/*.meta.json` 상위 80건의 `model`은 모두 `claude-haiku-5-5`다.
- 공식 sub-agents: frontmatter `model`이 환경 변수보다 앞선다(2026-12-08 조회, 날짜 표기 없음). 이슈 #68392는 `inherit`일 때 호출별 `model`이 무시된다는 보고로, 우리 값(`haiku`)과 직접 해당하지 않는다.
- 2026-12-08 확인: `dist/claude-general/agents/`의 파일을 Read하면 사용자 읽기 훅(`read-guard.mjs`)이 막는다(#46). 1단계 정의 파일 수정이 막힐 수 있다. 설계서 "선행 확인 1" 참조.

## 결정
1. **반려 등급**: 치명·중대·문구. 반려 한도 2회는 치명·중대만 센다. 문구만 있으면 통과하고 수정 목록을 보고에 붙인다.
2. **작업 분류**: orchestrator에 7행 표를 둔다. 경량은 planner가 `경량`으로 표시한 작업(설계 판단 없는 한두 파일)이며 TASKS 운영 방식 2번과 같다.
3. **담당 전달**: 호출 전 수치·파일명 줄을 Grep으로 다시 확인하고 `파일:줄` 출처를 붙인다.
4. **호출 단위**: 담당은 단계마다 새로 호출한다. 재작업도 새 호출이며 사유만 넘긴다. reviewer와 implementer를 재사용하지 않는다. 준수는 메인 보고의 호출 목록과 `subagents/*.meta.json` 파일 수로 대조한다(대응은 미확인).
5. **커밋**: 사용자가 요청할 때만. 요청 시 implementer 커밋 전용 호출 1회가 `git status --porcelain`을 담당 목록과 대조하고, 목록 밖 항목이 있으면 커밋하지 않는다. 명시 경로만 `git add`한다. 메인은 `git status`를 추측하지 않는다.
6. **역할 경계**: 역할 7개 × (해도 되는 일 / 하면 안 되는 일) 표를 설계서에 원본으로 두고, 정의 파일 7개에 같은 항목을 옮긴다.
7. **토큰 절약**: 담당에게 파일 내용 대신 경로와 줄 범위를 넘긴다. 같은 실행에서 이미 읽은 파일은 다시 읽지 않는다. reviewer는 치명·중대를 먼저 본다.
8. **모델**(별칭으로 지정, E안 확정, 2026-12-08 사용자 "추천대로"): orchestrator `inherit`, planner `haiku`, designer `opus`, implementer `haiku`, reviewer `opus`, result-verifier `opus`, source-researcher `haiku`.
11. **웹 조사 경계**(2026-12-08 사용자 결정): designer는 설계 근거로 쓸 원문만 확인한다. 그 밖의 조사는 source-researcher가 맡는다.
12. **보호 경로**: 모든 역할 공통으로 `.claude/hooks/`, `.claude/agents/`, `.claude/settings*.json`, `.claude/agent-structure.json`, `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json`을 고치지 않는다. 역할 표의 칸에는 넣지 않고 공통 한 줄로 둔다.
13. **읽기 차단 예외 (가)**(2026-12-08 사용자 결정): `~/.claude/hooks/read-guard.mjs`에 `dist/claude-general/agents/`만 예외로 둔다. 바꿀 줄과 시험은 설계서 "선행 확인 1"에 있고, 사용자가 적용한다.
9. **설정 변경안**(사용자 적용, 선택): `~/.claude/settings.json`의 `env`에서 `CLAUDE_CODE_SUBAGENT_MODEL` 키를 지운다. 정의가 `model`을 가진 역할은 이 값과 무관하지만, 정의가 없는 서브에이전트가 조용히 haiku로 도는 것을 막는다.
10. **worktree 기각**: `isolation: worktree`는 쓰지 않는다. 공식 sub-agents 문서(frontmatter `isolation` 행, 2026-12-08 원문 확인): "By default, the copy branches from your default branch rather than the parent session's `HEAD`." 커밋 전 설계서·TASKS가 복사본에 없고, 제거 여부는 "can remove"로만 적혀 있다.

## 이유
- **모델 E안**: 판정 계열(reviewer, designer, result-verifier)은 게이트이자 오류 비용이 커서 opus. 작성·구현·조사 계열(planner, implementer, source-researcher)은 haiku를 유지한다. 판정 게이트가 작성 계열 결과를 본다. 공식 단가(2026-12-08 조회, 페이지 날짜 표기 없음, https://platform.claude.com/docs/en/about-claude/pricing): Opus 5.5 $4/$20, Sonnet 5.5 $2/$10, Haiku 5.5 $0.10/$0.50(100,000 토큰 이하), $0.50/$2.50(초과). 배율은 캐시 없는 입력·출력 기준 Sonnet 20배, Opus 40배, 캐시 적중 입력 기준 Sonnet 10배, Opus 20배(Haiku 100,000 이하 대비)다.
- **비용 추정(가정, 측정 전)**: 호출당 입력 60,000 토큰, 출력 5,000 토큰, 캐시 없음으로 계산한 상한 쪽. 전형 호출은 planner 1, designer 1, implementer 1 + 커밋 1, reviewer 3, 나머지 0. 작업 1건 전형 비용은 현재 전 haiku 약 $0.06, C안(판정·작성 모두 sonnet/opus) 약 $1.87(현재의 약 31배), 치명만 opus(O안) 약 $1.36(약 23배), E안 약 $1.39(약 23배)다. 상한 비용은 현재 $0.18, C안 $5.78, E안 $4.49다.
- **비용을 줄이는 안 비교**: R안(reviewer 재심 상한 6회)은 전형 비용이 줄지 않고, 반려 상한 2회(0009)와 맞지 않아 기각. O안(reviewer를 sonnet으로, 치명일 때만 opus)은 전형 비용을 가장 많이 줄이지만 검수 게이트를 낮추므로 기각. E안은 게이트를 유지하고 작성 계열은 현재 그대로 두어 절감을 얻는다.
- **추천 조건**: 1단계 뒤 한 작업을 측정한다(토큰 실측 방법 미확인). reviewer가 planner·implementer 결과를 반려하는 횟수가 C안 기준보다 늘면 판정·작성 계열 배정을 다시 정한다.
- **frontmatter 값 선택**: 공식 허용값(`opus`, `haiku`, `inherit`)을 쓴다. 전체 모델 ID는 추측하지 않는다. 별칭의 세대는 적용 뒤 meta.json으로 확인한다.
- **호출 상한**: 규칙에서 나온다. 단계마다 최대 3회, 작업 1건당 reviewer 최대 9회.
- **환경 변수 제거 권고**: 공식 우선순위상 필수는 아니다. 정의가 없는 서브에이전트가 haiku로 도는 것을 막는다.

## 버린 대안
| 안 | 버린 이유 |
|---|---|
| 전 담당 haiku(지금 관측된 상태) | 판정 담당 품질을 뒷받침할 근거가 없다. 판정 게이트를 낮춘다 |
| 전 담당 sonnet | 설계·판정 품질 근거가 없다. 전형 비용은 opus 대비 절반이지만 게이트가 약해진다 |
| C안: 작성 계열도 sonnet, 판정 opus | 전형 비용이 E안의 약 1.3배(약 $1.87 vs $1.39)인데 작성 계열 품질 근거는 같다. 측정 뒤 되돌림 조건으로 둔다 |
| O안: reviewer sonnet, 치명일 때만 opus | 검수 게이트를 낮춘다. 치명 판정 자체를 sonnet이 하게 된다 |
| R안: reviewer 재심 상한 6회 | 반려 상한 2회(0009)와 맞지 않는다. 전형 비용은 줄지 않는다 |
| 재작업을 같은 담당에 재사용 | 맥락이 남는다(문제 5). 지시 4와 다르다 |
| 메인 Bash 허용(읽기 git만 훅) | 공식 `disallowedTools`는 지정자로 Bash 일부만 못 연다. 0009 결정을 바꾼다. 7-4b에서 다룬다 |
| worktree 격리 | 커밋 전 설계서·TASKS가 복사본에 없다(공식 기준점) |
| reviewer 도구에서 Bash 제거 | 점검표의 테스트 재실행을 잃는다. 7-4b에서 다룬다 |

## 남은 위험
- 1단계 정의 파일 수정은 읽기 훅(#46) 예외(결정 13)가 사용자 적용된 뒤에만 시작한다. 예외 시험(설계서 시험 (1))이 통과하기 전에는 시작하지 않는다. 훅 변경의 열린 세션 반영은 미확인이다.
- 단가 상승(승인 완료): E안은 판정 3역할을 haiku에서 opus로 올린다. 판정 3역할 단가는 40배(캐시 없음), 작업 1건 추정 비용은 현재의 약 23배다(가정, 측정 전). Haiku 입력 10만 토큰 초과 단가가 되면 상한 합계가 약 $4.49에서 약 $4.76으로 늘어난다(설계서 G절).
- 작성 계열 haiku의 결과 품질은 미측정이다. implementer가 긴 실행에서 입력 100,000 토큰을 넘으면 haiku 단가가 5배 된다(그래도 sonnet의 1/4).
- 모델 별칭 세대와 frontmatter 적용 여부는 미확인이다(적용 뒤 meta.json과 `/tasks`로 확인). 우선순위 시험은 designer(opus)로 한다.
- `orchestrator`의 `model: inherit`가 메인 스레드에 적용되는지 미확인.
- 재작업 새 호출은 입력 토큰을 늘린다(미측정). 실제 토큰 사용량은 측정하지 않았다.
- meta.json의 `model`이 요청값인지 실제 실행 모델인지 미확인. 사용자 Claude Code 버전도 미확인.
- 등급 구분(치명·중대)은 reviewer 판단에 달린다. 문구 등급 남용으로 중대를 낮출 수 있다.
- Bash 우회와 쓰기 거부는 규칙만 있고 훅 강제가 없다(7-4b).
- 공식 sub-agents와 pricing 페이지에 날짜 표기가 없어 2023-12 이후 여부를 날짜로 확인하지 못했다. 2026 세대 모델명이 있어 최근 자료로 판단했다.
