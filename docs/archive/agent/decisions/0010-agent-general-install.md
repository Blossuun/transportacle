# 0010. 에이전트 일반판은 사용자 폴더에 설치하되 훅은 프로젝트의 `agent` 키가 있을 때만 동작

- **상태**: 채택 (2026-12-06, 사용자 승인 및 설치 적용). 설계서 `docs/design/0001-agent-general-install.md`
- **결정자**: 사용자 (승인 항목 1~7은 설계서 "선택 6")

## 배경

0009의 담당·훅 구조를 다른 프로젝트에서도 쓰려면 `~/.claude/`에 설치해야 한다. 그런데 사용자 설정의 훅과 `agent`는 모든 프로젝트에 적용된다(공식 문서). 그대로 옮기면 다른 프로젝트의 메인 스레드가 orchestrator 규칙으로 막힌다. 또 이 프로젝트의 기본 목록(프로젝트 폴더 이름)을 일반판에 넣을 수 없다.

## 결정

1. 산출물은 `dist/claude-general/`(프로젝트 안, `.claude/` 밖, 커밋 안 함)에 만든다.
2. 훅 3개는 프로젝트 설정의 `agent` 값이 `"orchestrator"`일 때만 판정한다. 값이 없으면 출력 없이 끝난다.
3. 프로젝트별 설정은 `.claude/agent-structure.json`(JSON)에 둔다. 키가 없으면 기본값, `"enabled": false`면 끈다.
4. 훅 루트는 `CLAUDE_PROJECT_DIR`, 없으면 cwd. 메모리 폴더는 루트를 `[^A-Za-z0-9]`→`-`로 바꾼 이름을 쓴다(미확인).
5. PROTECTED에 `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json`과 `.claude/agent-structure.json`을 넣는다.
6. `agent` 키는 사용자 `settings.json`에 넣지 않고 프로젝트 설정에 넣는다(TASKS의 스니펫 요구와 다름).
7. 기본 CODE 목록은 코드 확장자와 `.claude/`로 한다(추천 C). 기본 기록 경로에서 `HANDOFF.md`를 뺀다.
8. SubagentStop의 범위 판정은 담당 transcript의 편집 도구 경로만 쓴다. mtime 기반 목록은 경고만 남긴다(오탐 수정, 설계서 선택 7).

## 이유

- 사용자 설정에 `agent`를 두면 끄는 방법이 없다. 프로젝트 설정 키를 빼도 사용자 값이 남는다.
- 활성화를 `agent` 키에 묶으면 설치만으로 다른 프로젝트가 영향을 받지 않는다. TASKS의 "`agent` 키를 빼거나 바꾸면 끈다"와 맞는다.
- 설정 파일을 `.claude/settings.json`의 사용자 키로 두면, 설정 실수가 훅 전체를 끌 수 있다(공식 문서 `-p` 예시). 별도 JSON 파일이 안전하다.
- 기본 CODE를 확장자 기준으로 하면 프로젝트 이름이 빠지고, 현재 판정과 차이는 3건(grafana yaml 2, flink Dockerfile 1)에 그친다.

## 버린 대안

| 대안 | 버린 이유 |
|---|---|
| 사용자 `settings.json`에 `agent` 넣기 | 프로젝트별 끄기가 안 된다 |
| 항상 동작 (활성화 조건 없음) | 설치 후 모든 프로젝트 메인 스레드가 막힌다 |
| `agent-structure.json`이 있을 때만 동작 | 설정이 없으면 기본값으로 판정한다는 완료 기준 4와 어긋난다 |
| `.claude/settings.json`에 사용자 키 추가 | 설정 파일 오류가 훅 전체를 끌 수 있다 |
| TOML 또는 YAML 설정 | Python 버전 요구(TOML 3.11+) 또는 PyYAML 의존성 |
| 기본 CODE에 현재 프로젝트 목록 유지 | 프로젝트 전용 목록을 빼라는 TASKS 요구 위반 |
| 기본 CODE를 기록 밖 전부로 | 루트 설정 파일(`pyproject.toml` 등)까지 기록을 요구해 차이가 7건 |
| 루트를 훅 입력 `cwd`로 | `cd`로 바뀔 수 있다 |
| 플러그인으로 패키징 | TASKS 7-1 "하지 않을 것"(플러그인 패키징). 사용자 폴더 복사가 범위 |

## 남은 위험

- 데스크톱 앱에서 `agent` 적용 여부 미확인(0009와 같음).
- 사용자 폴더 훅의 `CLAUDE_PROJECT_DIR` 수신 여부 미확인. 하위 폴더에서 시작하면 훅이 꺼진다(fail-open).
- 메모리 폴더 인코딩 규칙 미확인.
- 이 프로젝트에 사용자 훅을 설치하면 프로젝트 훅과 중복 실행된다. 정리는 별도 작업.
- SubagentStop의 `agent_transcript_path`는 공식 필드 목록에 있다. `agent_type`의 빈 값 조건은 미확인이고, 커뮤니티 보고는 열람 불가라 확인 불가.
- 메모리 폴더 인코딩은 이 PC 한 경로(관측값 `C--Users-SSUUNN-Desktop-WorkSpace-Project-transportacle`)로만 확인됐다. 공식 규칙은 없다.
- `dist/`가 실수로 커밋될 수 있다(`.gitignore` 미변경).
- 범위 판정을 transcript로 바꾸면 담당의 Bash 편집으로 생긴 범위 밖 파일은 차단되지 않고 경고만 남는다. 0009의 "Bash 쓰기는 종료 시 git status로 잡는다"가 경고 수준으로 약해진다. 메인이 `git status`를 확인해야 한다.
- 사용자 `env`의 `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`는 모든 프로젝트에 적용된다.
