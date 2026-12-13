# 에이전트 구조 일반판 설치

담당 7개, 훅 3개를 사용자 폴더(`~/.claude/`)에 설치한다. 훅은 프로젝트 설정의 `agent`가 `orchestrator`인 프로젝트에서만 판정하므로, 키를 넣지 않은 다른 프로젝트에는 영향이 없다.

1. **백업**: `~/.claude/agents/`, `~/.claude/hooks/`, `~/.claude/settings.json`을 날짜 폴더(예: `~/.claude-backup-YYYYMMDD/`)에 복사한다. 없는 항목은 건너뛴다.
2. **복사**: `dist/claude-general/agents/*.md` 7개를 `~/.claude/agents/`에, `dist/claude-general/hooks/*.py` 3개를 `~/.claude/hooks/`에 복사한다. 같은 이름의 파일이 있으면 1번 백업을 확인한 뒤 덮어쓴다.
3. **settings 병합**: `dist/claude-general/settings-snippet.json`의 `hooks`(이벤트별 배열에 항목을 추가하고 기존 항목은 유지)와 `env`(키를 추가)만 `~/.claude/settings.json`에 넣는다. `agent` 키는 옮기지 않는다. `agent`를 사용자 설정에 두면 모든 프로젝트에 적용되어 프로젝트별로 끌 수 없다.
4. **프로젝트 켜기**: 적용할 프로젝트의 `.claude/settings.json`(또는 `.claude/settings.local.json`)에 `"agent": "orchestrator"`를 넣는다. 훅 판정은 `settings.local.json`의 값을 먼저 보고, 없으면 `settings.json`의 값을 본다.
5. **설정 파일 (선택)**: `dist/claude-general/agent-structure.example.json`을 프로젝트 `.claude/agent-structure.json`으로 복사하고 필요한 키만 남긴다. `write_rules`는 담당 이름 단위로 덮어쓰고, `code_paths`·`record_paths`는 목록 전체를 바꾼다. 파일이 없거나 깨졌으면 기본값으로 판정하며, 깨진 경우 stderr에 한 줄이 남는다.
6. **확인**: 프로젝트에서 세션을 열고 `/status`의 Setting sources에 사용자 설정과 프로젝트 설정이 보이는지 확인한다. 담당 밖 파일 수정을 요청해 거부되는지 한 번 시험한다. 담당 종료 시 훅이 `agent_type`과 transcript 경로를 받는지도 확인한다: `planner`에게 `TASKS.md` 밖의 파일(예: 임시 메모 파일)을 고치라고 요청한다. 정상이면 PreToolUse가 "planner는 ... 고칠 수 없다"로 거부하고, 담당이 끝날 때 SubagentStop 훅이 "planner가 범위 밖 파일을 바꿨다"로 막는다. 두 메시지가 모두 나오면 `agent_type`과 `agent_transcript_path`가 전달되는 것이다. 이 시험은 파일을 실제로 만들지 않도록 요청하고, 메시지가 없으면 `agent_type`이 비었거나 훅이 꺼진 것이므로 1~5번을 다시 확인한다.
7. **끄기**: (a) 프로젝트 `.claude/agent-structure.json`에 `"enabled": false`를 넣거나, (b) 프로젝트 설정의 `agent` 키를 빼거나 다른 값으로 바꾼다. (b)는 사용자 설정이 아니라 프로젝트 파일에서 한다.
8. **되돌리기**: `~/.claude/agents/`에서 담당 7개를, `~/.claude/hooks/`에서 훅 3개를 지운다. `~/.claude/settings.json`은 1번 백업으로 되돌린다. 프로젝트의 `agent` 키를 뺀다.

## 주의

- 훅 명령은 `python "$HOME/.claude/hooks/<파일>.py"` 형식이다. `python` 명령 이름(`py` 또는 `python3`)과 Windows에서 `$HOME`이 풀리는지는 확인하지 못했다. 훅 오류가 나면 명령을 `python "C:/Users/<사용자>/.claude/hooks/<파일>.py"`처럼 절대 경로로 바꾼다.
- 프로젝트 루트는 `CLAUDE_PROJECT_DIR` 환경 변수, 없으면 현재 작업 폴더로 정한다. 사용자 설정 훅에 이 변수가 전달되는지는 확인하지 못했다. 세션을 프로젝트의 하위 폴더에서 열면 루트가 달라져 훅이 꺼질 수 있으니 프로젝트 최상위 폴더에서 연다.
- 이 프로젝트처럼 프로젝트 `.claude/`에 같은 훅이 이미 있으면 사유가 두 번 나온다. 프로젝트 쪽 훅은 따로 정리한다.
- 사용자 `env`의 `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`는 모든 프로젝트에 적용된다. 중첩 호출을 쓰는 다른 프로젝트에 영향이 있다.
- Bash 명령으로 파일을 고치는 우회는 훅이 막지 못한다. 기록 검사는 담당 transcript의 편집 도구 기준이고, git 상태에만 있는 파일은 경고만 남긴다.
