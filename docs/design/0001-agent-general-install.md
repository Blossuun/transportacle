# 0001. 에이전트 구조 일반판 (사용자 폴더 설치용)
- 작업: TASKS 7-1 / 상태: 승인 (2026-12-06, 선택 6의 1~6 승인. 범위 판정 변경은 선택 7)
- 결정 배경: `docs/decisions/0009-agent-structure.md`, 결정 문서 `docs/decisions/0010-agent-general-install.md`

## 완료 기준 (TASKS에서 그대로)
1. 임시 위치 파일 목록이 범위와 같다: 담당 `.md` 7개, 훅 `.py` 3개, 설정 스니펫 `.json` 1개, 설정 예시 1개(형식은 설계서에 따름), 절차 문서 `.md` 1개. 확인: 파일 목록 출력.
2. 금칙어 0건: 임시 위치에서 `rg -n "3103|216000107|41007164|uv\.lock|compose\.yaml|analyze-step|check-collection|probe-source|run-experiment|HANDOFF|2023-12|staOrder|collector/|pipeline/|models/|analysis/|flink/|tools/|db/|catalog/"` 결과 0건.
3. 판정 동일: 설계서 시험표(담당 7개 × 경로, 최소 20행. 허용·거부, PROTECTED, 프로젝트 밖, 메모리 폴더, 기록 경로, 코드 경로, 기록 없는 코드 수정, 범위 밖 변경, 산출물 없음 포함)를 현재 `.claude/hooks/*.py`와 일반판에 넣어 결과를 비교. 불일치는 "설계에서 정할 충돌" 차이 목록에 적힌 항목만 허용하고 나머지는 0건. 확인: 시험 출력의 행 수와 불일치 수.
4. 덮어쓰기: 임시 샘플 프로젝트에서 설정 파일로 쓰기 경로 1개와 기록 경로 1개를 바꾸면 그 값이 적용되고, 설정이 없으면 기본값으로 판정한다. 확인: 시험 출력.
5. 끄기: 샘플 설정에서 끄기 스위치를 켜면 guard_paths.py와 check_records.py가 출력 없이 종료(exit 0)한다. 확인: 시험 출력.
6. 이 프로젝트 `.claude/` 불변: 구현 전후 `.claude/` 아래 모든 파일의 SHA-256 목록이 같다(구현 전 목록을 임시 위치에 저장).
7. 미확인 4건을 설계서에 공식 문서 URL·확인 날짜와 함께 적는다. 확인하지 못하면 "미확인". (a) 프로젝트 settings의 `agent`가 사용자 settings보다 우선하는지, (b) 같은 이름의 프로젝트 에이전트가 사용자 에이전트보다 우선하는지, (c) 사용자 폴더 훅에 `CLAUDE_PROJECT_DIR`이 주어지는지, (d) SubagentStop 입력의 `agent_transcript_path` 필드(공식 문서에서 재확인 못 함).
8. 설치 문서에 번호 목록으로 복사 대상(`~/.claude/agents/`, `~/.claude/hooks/`), settings 병합 방법, 설정 파일 작성, 끄기, 되돌리기 순서가 있다. 확인: 문서 열람.

## 기존 사례·결정
- 이 저장소: `docs/decisions/0009-agent-structure.md`(흐름, 훅 3개 구성, 중첩 끔 `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH=1`), 현재 `.claude/agents/*.md`, `.claude/hooks/agent_rules.py`·`guard_paths.py`·`check_records.py`, `.claude/settings.json`(`agent`: `orchestrator`, hooks 3개 + PostToolUse 로그 2개).
- 충돌 없음. 0009의 "남은 위험"(데스크톱 앱에서 `agent` 적용 여부, Bash 우회)은 그대로 남는다.
- 외부 사례: 공식 문서 외에 커뮤니티 이슈 3건을 검색했다(근거 표 163~165행, 열람 불가, 검색 요약만). 이 보고에 기대지 않고 `check_records.py`의 현재 실패 처리를 확인했다(선택 5).
- `HANDOFF.md`는 열지 않았다(이 작업과 무관한 기획 문서).

## 대안 비교

### 배포 방식
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| 플러그인 배포 (agents·hooks를 플러그인으로 패키징) | 설치·제거 명령이 한 번에 되고 버전 관리가 쉽다 | 플러그인 패키징 절차와 매니페스트를 새로 만들어야 하고, 이번 설계의 시험 대상(훅 파일 3개 + 담당 7개)을 바꾼다. 플러그인 설치 경로(`~/.claude/plugins`) 동작은 이번에 확인하지 않았다 | TASKS 7-1 "하지 않을 것"의 "플러그인 패키징"에 해당. 사용자 폴더 복사가 범위 |
| 사용자 폴더 복사 (`~/.claude/agents/`, `~/.claude/hooks/`, settings 병합) **(선택)** | TASKS 범위와 일치. 파일 그대로 복사한다 | 설치·되돌리기를 사람이 손으로 한다(설치 문서로 보완) | — |

### 임시 산출물 위치
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A. `dist/claude-general/` (프로젝트 루트, `.claude/` 밖) | 프로젝트 안이라 구현 담당이 쓸 수 있고, 기록용 세션 폴더보다 오래 남는다. `.claude/` 해시(완료 기준 6)에 영향 없음 | git에 untracked로 보인다. `.gitignore`는 바꾸지 않으므로 실수로 커밋될 수 있다 | (선택) 커밋은 하지 않는다는 조건으로 수용 |
| B. 세션 scratchpad 폴더 | 세션 전용, 프로젝트에 흔적이 없다 | 세션 임시 폴더는 재부팅·정리로 지워질 수 있고, 기록 문서에 "임시 아님"으로 남기기 어렵다(공식 문서: OS가 지울 수 있음) | 사용자가 나중에 `~/.claude/`로 복사해야 하는 산출물이라 지속성이 필요하다 |
| C. 프로젝트 `build/`, `staging/` | 이름만 다르고 A와 같다 | 쓰임새가 드러나지 않는다 | A와 차이가 없다 |

시험 스크립트와 샘플 프로젝트는 완료 기준 1(파일 목록이 범위와 같다)을 지키려고 **프로젝트 안 `.tmp/7-1-test/`**에 둔다(사용자 결정, 2026-12-06). `.tmp/`는 `dist/claude-general/`과 `.claude/` 밖이며 완료 기준 1의 목록에 들어가지 않는다. 시험 명령: `uv run --no-project --python 3.12 python .tmp\7-1-test\run_tests.py`. 시험 출력은 보고에 붙인다.

### 프로젝트별 설정 파일 위치·형식
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| A. `<프로젝트>/.claude/agent-structure.json` (JSON) | 표준 라이브러리 `json`만으로 읽는다. Claude Code 설정 스키마와 무관하다. `.claude/` 안에 있어 설정 찾는 위치가 한 곳이다 | `.claude/` 아래라 담당 쓰기 금지 목록에 넣어야 한다(PROTECTED에 추가) | **선택** |
| B. `.claude/settings.json`의 사용자 키 | 설정 파일이 하나 | 설정 파일이 잘못되면 Claude Code가 그 파일 전체를 적용하지 않는다(공식 문서: `-p` 실행에서 "These settings did not load ... including hooks"). 훅까지 같이 꺼질 수 있다 | 훅이 자기 설정 때문에 꺼지면 안 된다 |
| C. TOML (`tomllib`) | 읽기 전용이라 문법이 명확하다 | `tomllib`은 Python 3.11 이상. 사용자 PC의 `python` 버전을 확인하지 않았다(미확인) | 설치 조건이 늘어난다 |
| D. YAML | 사람이 읽기 쉽다 | 표준 라이브러리에 없다(PyYAML 필요) | 의존성 추가 |
| E. 환경 변수(`env`) | 설정 파일 불필요 | 목록(쓰기 경로 여러 개)을 담기 어렵다 | 목록형 설정에 맞지 않는다 |

### 훅 활성화 조건 (언제 훅 3개가 판정하는가)
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| G1. 프로젝트 설정의 `agent` 값이 `"orchestrator"`일 때만 동작 (`settings.local.json` 먼저, 없으면 `settings.json`) | 사용자 설치 후 다른 프로젝트는 영향이 없다. TASKS의 "`agent` 키를 빼거나 바꾸면 끈다"와 맞는다. 설정 파일이 없어도 기본값으로 판정한다(완료 기준 4) | 사용자 `settings.json`에 `agent`를 넣으면 이 조건이 안 맞는다(선택 6의 승인 항목) | **선택** |
| G2. `agent-structure.json`이 있을 때만 동작 | 구현이 단순 | 설정 파일이 없으면 꺼지므로 "설정이 없으면 기본값으로 판정"(완료 기준 4)과 어긋난다 | 완료 기준과 충돌 |
| G3. 항상 동작 | 구현이 가장 단순 | 설치하면 모든 프로젝트의 메인 스레드가 orchestrator 규칙으로 막힌다 | 다른 프로젝트를 망가뜨린다 |
| G4. 사용자 `settings.json`에 `agent` 넣기 | 모든 세션에서 orchestrator | 프로젝트별로 끌 방법이 없다(프로젝트에서 키를 빼도 사용자 값이 남는다. 공식 문서: 사용자 설정은 "every project on this machine") | 끄기 요구를 만족하지 못한다 |

### 프로젝트 루트 계산
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| R1. `CLAUDE_PROJECT_DIR` 환경 변수, 없으면 현재 작업 폴더(cwd) | TASKS 요구. 공식 문서: "the project root where the session started"로 정의됨 | 사용자 훅에서 이 변수가 실제로 오는지 미확인(완료 기준 7-(c)) | **선택**. 미확인은 시험 항목으로 둔다 |
| R2. 훅 입력의 `cwd` 필드 | 모든 훅 입력에 있는 공식 공통 필드 | `cd`로 바뀔 수 있다(CwdChanged 이벤트가 있음). 세션 시작 위치가 아니다 | 세션 중 바뀌면 루트가 틀린다 |
| R3. 훅 파일 위치(`parents[2]`) | 현재 방식 | 사용자 폴더 훅은 프로젝트를 찾을 수 없다 | TASKS에서 금지 |

### 메모리 폴더 경로
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| M1. `~/.claude/projects/<루트를 [^A-Za-z0-9]→'-'>/memory` | 이 PC에서 실제 메모리 폴더 이름(관측값)이 `C--Users-SSUUNN-Desktop-WorkSpace-Project-transportacle`이고, 이 규칙과 같은 결과가 난다 | 공식 문서에 메모리 폴더 인코딩 규칙이 없다. scratchpad의 "letters and digits 외 문자를 `-`로" 규칙은 macOS·Linux 설명이고 Windows에는 16자 해시가 쓰인다고 같은 페이지에 적혀 있어 메모리 폴더에 적용된다고 볼 근거가 없다. 관측 한 경로로만 맞는다 | **선택 (미확인)**. 규칙 자체는 미확인이며 관측 한 경로로만 확인됨. 다른 경로에서 틀리면 `@memory` 쓰기만 막힌다 |
| M2. 현재 정규식 `[:\\/]→'-'` 유지 | 현재와 동일 | 공백, `_`, `.` 등이 있는 경로에서 메모리 규칙이 틀린다 | 일반판에서 경로가 다양해진다 |

### PROTECTED에 `~/.claude/` 설치 경로를 넣을지
| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| P1. 넣는다: `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json` | 목록 밖 담당(general-purpose 등)이 설치된 훅을 고칠 수 없다. 현재 구조에서 담당 중 `agent_rules`에 없는 것은 PROTECTED만 막는다 | 메인 스레드도 이 경로를 고칠 수 없게 된다(orchestrator 규칙에 없음). 사용자가 직접 고쳐야 한다 | **선택** |
| P2. 넣지 않는다 | 구현이 단순 | 목록 밖 담당이 훅 파일을 바꿔 감시를 끌 수 있다 | 감시 장치를 보호하지 못한다 |

### 설정 파일 기본 CODE 목록 (설계에서 정할 충돌)
| 안 | 설명 | 이 프로젝트에서 다른 판정 |
|---|---|---|
| A. 현재 목록을 기본값으로 둔다 (`collector/`, `pipeline/`, ... `.claude/`, `compose.yaml`) | 이 프로젝트와 완전히 같다 | 0건. 단 "프로젝트 전용 코드 폴더 목록을 뺀다"는 TASKS 요구를 어긴다 |
| B. 기록 경로 밖 전부를 코드로 본다 | 가장 단순하다. 목록이 없다 | 7건 (루트 `pyproject.toml`, `uv.lock`, `.gitignore`, `.python-version`, `grafana/` 파일 3개). 루트 설정 파일만 고쳐도 기록을 요구한다 |
| C. 코드 확장자 + `.claude/` (`.py .sql .yaml .yml .sh .ps1 .js .ts`, `.claude/`) **(추천)** | 프로젝트 이름이 없다. 현재 판정과 대부분 같다 | 3건 (아래 차이 D1·D2) |

### 차이 목록 (승인 대상)
| 번호 | 내용 | 선택 C일 때 | 근거 |
|---|---|---|---|
| D1 | `grafana/provisioning/datasources/postgres.yaml`, `grafana/provisioning/dashboards/dashboards.yaml`: 현재 코드 아님 → 일반판은 `.yaml` 확장자로 코드 | 코드 수정 시 기록 요구 (시험 R04) | 확장자 규칙 |
| D2 | `flink/Dockerfile`: 현재 `flink/` 폴더라 코드 → 일반판은 확장자 목록에 없어 코드 아님 | 기록 요구가 사라짐 (시험 R05) | 확장자 규칙 |
| D3 | `HANDOFF.md`: 현재 기록 경로 → 일반판 기본 기록 경로(`docs/`, `TASKS.md`, `CLAUDE.md`)에 없음 | 코드와 함께 고쳐도 기록으로 안 친다 (시험 R06) | 프로젝트 전용 파일 제거 (TASKS 범위) |
| D4 | `.claude/agent-structure.json`: 새 설정 파일이라 담당 쓰기 금지(PROTECTED) | 담당이 고칠 수 없다 (시험 T17). 이 프로젝트에는 파일이 없어 실제 영향 없음 | 설정으로 자기 규칙을 바꾸지 못하게 함 |
| D5 | `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json` 절대 경로 보호(P1) | 목록 밖 담당은 설치된 훅을 못 고침 (시험 T27). 현재 구조에서 담당(목록 안)은 이미 막힌다 | P1 선택 |
| D6 | SubagentStop 범위 판정: mtime만 바뀐 파일은 차단하지 않고 경고만 (선택 7) | 같은 시간대 다른 변경으로 막히지 않음. 시험 R31: 현재 차단, 일반판 차단 없음 | 오탐 수정 (선택 7) |

이 프로젝트에서 설정 없이 현재와 완전히 같게 하려면 A를 골라야 한다. 그러면 프로젝트 이름이 일반판 기본값에 남는다. 그래서 C를 추천하고, D1~D3은 승인을 받는다. 이 프로젝트의 `.claude/agent-structure.json`으로 목록을 복원하는 방법은 `.claude/`를 바꾸므로 이번 작업에서 하지 않는다(완료 기준 6, 하지 않을 것).

### 사용자 설정에 `agent`를 넣을지 (승인 대상, TASKS와 다름)
TASKS는 설정 스니펫에 `agent` 키를 넣으라고 적었다. 하지만 `agent`는 사용자 설정에 두면 모든 프로젝트에 적용되고(공식 문서 "Put settings here that you want in every project"), 프로젝트 설정으로 사용자 값을 끌 수 없다. 그래서 스니펫 파일에는 `agent`를 넣되, 설치 문서는 "`agent`는 사용자 `settings.json`에 옮기지 않고 프로젝트 `.claude/settings.json`에 넣는다"고 적는다(선택 6의 승인 항목 4).

### 설정 파일 깨짐 처리
| 안 | 설명 | 판단 |
|---|---|---|
| 깨짐 → 기본값으로 판정 + stderr 한 줄 | 강제가 유지된다 | **선택** |
| 깨짐 → 꺼짐 | 설정 실수로 감시가 사라진다 | 버림 |

### 명령 훅 경로 (설치 문서)
사용자 설정의 훅 명령에 절대 경로를 쓸 수 없으므로 `python "$HOME/.claude/hooks/<파일>.py"`를 쓴다. Windows에서 `$HOME`이 셸에서 풀리는지는 미확인이다. 설치 문서에 "훅 오류가 나면 절대 경로로 바꾼다"를 적는다. 프로젝트 훅은 기존처럼 `$CLAUDE_PROJECT_DIR`을 쓴다(이 프로젝트에서 동작 중).

## 선택

### 선택 1. 일반판 구조 (요약)
- 파일 13개를 `dist/claude-general/` 아래에 둔다(담당 7, 훅 3, 스니펫 1, 설정 예시 1, 설치 문서 1).
- 훅 3개는 다음만 바꾼다: 루트 계산(R1), 메모리 경로(M1), PROTECTED(P1 + `agent-structure.json`), 설정 파일 읽기, 활성화 조건(G1), 기본 CODE(C), 기본 기록 경로(HANDOFF 제거).
- 담당 `.md`에서 프로젝트 고유 표현을 뺀다.

### 선택 2. 설정 파일 `.claude/agent-structure.json` (JSON)
```
{
  "enabled": true,
  "write_rules": { "<담당 이름>": ["폴더/", "파일", "@memory"] 또는 null },
  "code_paths": [".claude/", ".py", ".sql", ".yaml", ".yml", ".sh", ".ps1", ".js", ".ts"],
  "record_paths": ["docs/", "TASKS.md", "CLAUDE.md"]
}
```
- 키가 없으면 그 키의 기본값을 쓴다. `write_rules`는 담당 이름 단위로 덮어쓴다. `code_paths`·`record_paths`는 목록 전체를 바꾼다.
- 목록 항목 규칙: `/`로 끝나면 폴더 접두, `.`으로 시작하고 `/`가 없으면 확장자, `@memory`는 메모리 폴더, 나머지는 파일 경로(루트 기준).
- `enabled: false`면 훅 3개가 출력 없이 끝난다(끄기 스위치).
- 파일이 깨졌으면 기본값으로 판정하고 stderr에 한 줄 남긴다. `enabled`는 프로젝트 설정의 `agent` 값으로 따로 정한다(G1).
- 기본 `write_rules`는 현재와 같다: `orchestrator`: `docs/user-corrections.md`, `docs/troubleshooting.md`, `@memory` / `planner`: `TASKS.md` / `designer`: `docs/design/`, `docs/decisions/` / `implementer`: 제한 없음(루트 안, PROTECTED 제외) / `reviewer`, `result-verifier`, `source-researcher`: 없음.

### 선택 3. 훅 동작 순서 (3개 공통)
1. 루트 = `CLAUDE_PROJECT_DIR`(비어 있지 않을 때) 또는 cwd.
2. 프로젝트 설정 `.claude/settings.local.json`의 `agent`, 없으면 `.claude/settings.json`의 `agent`. 값이 `"orchestrator"`가 아니면 출력 없이 exit 0.
3. `.claude/agent-structure.json` 읽기. `enabled: false`면 출력 없이 exit 0.
4. 판정. 메모리 폴더 = `~/.claude/projects/` + 루트를 `[^A-Za-z0-9]`→`-`로 바꾼 이름 + `/memory`.
5. PROTECTED 판정 전에 `~/.claude/hooks/`, `~/.claude/agents/`, `~/.claude/settings.json` 절대 경로도 막는다.

`check_records.py`의 SubagentStop 처리는 선택 7(범위 판정)만 바뀐다. `agent_type`이 비었거나 `MAIN`(`orchestrator`)이면 검사하지 않는다(현재 코드 `subagent_reasons()` 97행과 같음). `agent_transcript_path` 파일을 읽지 못하면 예외가 나고 메인 `main()`이 stderr 한 줄을 남긴 뒤 exit 0으로 통과한다(현재 동작과 같음, fail-open).

### 선택 4. 시험과 현재 코드의 차이 처리
현재 훅은 설정이 없고 `CLAUDE_PROJECT_DIR`도 없다. 시험 harness는 `CLAUDE_PROJECT_DIR=<이 프로젝트>`를 주고 두 쪽 모두 같은 입력으로 호출한다. `changed_since()`(git 상태)는 시험에서 빈 집합으로 바꾼다. 실제 git 경로는 구현 후 수동으로 한 번 확인한다.

### 선택 5. SubagentStop 입력 (완료 기준 7-(d))
공식 hooks 페이지의 SubagentStop 필드 목록에 `agent_transcript_path`가 있다(`transcript_path`는 메인 세션 기록). 다만 `agent_type` 값이 언제 비는지(내부 호출, `agent` 설정 등)는 공식 페이지에서 확인하지 못했다: **미확인**.
후기 근거(claudeissues 3건)는 **확인 불가**(열람 불가, 검색 요약만)이므로 "후기를 채택한다"는 규칙을 이 결정의 근거로 쓰지 않는다. 대신 현재 코드가 이미 가진 동작으로 처리한다: 빈 `agent_type`은 건너뛰고(`subagent_reasons()`), `agent_transcript_path` 읽기에 실패하면 예외로 빠져 stderr 한 줄 후 exit 0으로 통과한다(fail-open). 이 처리는 새 근거와 무관하게 유지한다. 실제 SubagentStop 이벤트 확인은 구현 단계에서 실행하지 않았다. 설치 후 `INSTALL.md` 6번에서 사용자가 확인한다(planner에게 범위 밖 수정 요청 → PreToolUse 거부, SubagentStop 차단 메시지). 이 확인으로 `agent_type`과 transcript 파일 존재를 함께 본다.

### 선택 7. 범위 밖 판정: transcript 편집 도구 경로 기준 (오탐 수정, 승인 항목 7)
배경: 2026-12-06 두 차례 SubagentStop이 designer의 "범위 밖"(TASKS.md, docs/findings.md, docs/run-times.md, models/compare.py)으로 차단했다. 설계 담당은 그 파일을 쓰지 않았다. 현재 `changed_since()`는 `git status`로 나온 파일 중 mtime이 담당 transcript 첫 시각 이후인 것을 모두 담당 변경으로 본다. 같은 시간대의 다른 세션·사용자·다른 담당 변경을 잡는다(사용자 기록: docs/troubleshooting.md #43, 오케스트레이터가 기록).

| 안 | 장점 | 단점 | 버린 이유 |
|---|---|---|---|
| 현행: mtime 기준 전체 변경을 담당 변경으로 판정 | 구현 없음. Bash로 고친 파일도 잡는다 | 같은 시간대 다른 변경을 담당 탓으로 잡음(이번 2회 차단) | 오탐이 실사용을 막는다 |
| 시작 시점 스냅샷: SubagentStart 훅에서 git 상태를 저장하고 SubagentStop에서 차이를 본다 | 담당이 실제로 바꾼 파일만 잡는다(Bash 포함) | 훅 1개 추가, 스냅샷 파일 관리, 설정 변경 증가. 스냅샷 시각 이후 다른 변경과 섞이는 문제는 남는다 | 단순성 우선, 바꿀 파일이 늘어남 |
| **선택**: 범위 판정은 transcript의 편집 도구(Edit·Write·NotebookEdit) 경로만 쓴다. mtime 기반 목록은 stderr 경고로만 남긴다 | 추가 파일 없음. 담당 편집 도구 변경은 정확히 잡는다. 다른 세션 변경에 막히지 않는다 | Bash로 쓴 범위 밖 파일은 차단하지 못하고 경고만 남는다(0009 남은 위험과 같은 방향으로 약해짐) | 수용. 완화: 경고 문구에 `git status` 확인을 적고, 메인 종료 시 기록 점검 유지 |

구현 규칙(`check_records.py`만):
- `subagent_reasons()`: `outside`(범위 밖)와 `record_reasons()`(기록 요구)의 입력을 `scan(entries)`의 경로로만 만든다.
- `changed_since()` 결과 중 transcript에 없는 파일은 stderr에 한 줄 경고("담당 transcript에 없는 변경: ...")로만 남기고 차단하지 않는다.
- 차단 사유는 transcript 경로 기준으로만 생긴다.

시험: 시험표 R31(mtime만 바뀐 범위 밖 파일, transcript 편집 없음 → 현재 차단, 일반판 차단 없음, 차이 D6), R32(transcript 편집이 범위 밖 → 둘 다 차단). R31·R32는 harness의 `changed_since` 대체 없이 실제 git 상태를 쓰는 샘플 git 저장소에서 실행한다.

### 선택 6. 승인 결과 (2026-12-06 사용자 승인: 1~6은 추천대로, 7은 선택 7)
| 번호 | 승인 항목 | 결과 | 이유 |
|---|---|---|---|
| 1 | 기본 CODE 목록: A·B·C 중 선택 | C 승인 | 프로젝트 이름 제거와 현재 판정 유지의 절충 |
| 2 | D1~D3 차이 수용 | 승인 | 선택 1의 C에 따른 결과 |
| 3 | 새 PROTECTED: `.claude/agent-structure.json`, 설치 경로 3개 (D4, D5) | 승인 | 감시 장치 보호 |
| 4 | `agent` 키 위치: 사용자 `settings.json`이 아닌 프로젝트 설정 (TASKS 스니펫 요구와 다름) | 승인 | 프로젝트별 끄기 |
| 5 | 활성화 조건 G1 (TASKS에 없던 규칙 추가) | 승인 | 다른 프로젝트 보호 |
| 6 | 산출물을 `dist/claude-general/`에 두고 `.gitignore`는 바꾸지 않는다 | 승인 | 커밋 금지 항목과 일치, 실수 커밋은 위험으로 남긴다 |
| 7 | 범위 판정을 transcript 편집 경로 기준으로 바꾸고 mtime 목록은 경고만 (D6) | 승인 | 선택 7 |

## 근거

| 내용 | 날짜 | URL | 원문 확인 |
|---|---|---|---|
| 설정 우선순위: 로컬 > 프로젝트 공유 > 사용자. 목록 키는 병합, 훅은 파일마다 추가 | 확인 2026-12-06 (페이지 날짜 표기 없음) | https://code.claude.com/docs/en/settings | 열람 (WebFetch, 요약 모델 경유 인용) |
| `agent`: 설정 색인 scope "Any file", 프로젝트 `.claude/settings.json`에 두면 세션 기본 담당. 메인 세션에만 적용 | 2026-12-06 | https://code.claude.com/docs/en/settings-reference , https://code.claude.com/docs/en/sub-agents | 열람. 상세 항목은 페이지가 잘려 부분 확인 |
| 동명 담당 우선순위: 1 managed, 2 `--agents`, 3 `.claude/agents/`, 4 `~/.claude/agents/`, 5 플러그인. "higher-priority location" | 2026-12-06 | https://code.claude.com/docs/en/sub-agents | 열람 (요약 모델 경유) |
| 서브에이전트 중첩 깊이: `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`를 `env`에 두며, `1`이면 중첩 끔 | 2026-12-06 | https://code.claude.com/docs/en/sub-agents | 열람 (요약 모델 경유) |
| SubagentStop 입력 필드: `stop_hook_active`, `agent_id`, `agent_type`, `agent_transcript_path`, `last_assistant_message` (공식 페이지 SubagentStop 절의 필드 목록). `agent_type`의 값(`agent` 설정 시 이름, 내부 호출 시 빈 값)은 공식 페이지에서 확인 못 함: **미확인** | 2026-12-06 | https://code.claude.com/docs/en/hooks | 열람 (요약 모델 경유). 필드 목록만 확인 |
| `decision: "block"` + `reason`이 Stop·SubagentStop에서 계속 실행을 만든다 | 2026-12-06 | https://code.claude.com/docs/en/hooks | 열람 (요약 모델 경유) |
| `CLAUDE_PROJECT_DIR` = 세션을 시작한 프로젝트 루트. 훅 프로세스에 환경 변수로 전달. 사용자 설정 훅에 대한 제한 문구는 없음 | 2026-12-06 | https://code.claude.com/docs/en/hooks | 열람 (요약 모델 경유). 사용자 훅에서 실제로 받는지는 미확인 |
| 공통 필드 `cwd`, `transcript_path` (예시 JSON에서 확인). 메인 세션에서 `agent_type`이 있는 조건(`--agent`, `agent` 설정): **미확인** (공식 페이지 원문 대조 못 함). 관측: 새 세션에서 메인 편집이 orchestrator 규칙으로 차단됨(사용자가 2026-12-06 새 세션에서 확인, 이 대화의 확인 4항목 모두 정상 보고) | 2026-12-06 | https://code.claude.com/docs/en/hooks | 열람 (요약 모델 경유). 조건 자체는 미확인 |
| 명령 훅 기본 timeout 600초. Stop 연속 차단 8회 뒤 Claude가 턴을 끝낸다(`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`로 조정) | 2026-12-06 | https://code.claude.com/docs/en/hooks | 열람 (요약 모델 경유) |
| `~/.claude/settings.json`은 "every project on this machine"에 적용. `~/.claude/agents/`도 모든 프로젝트 | 2026-12-06 | https://code.claude.com/docs/en/claude-directory | 열람 (요약 모델 경유) |
| 메모리 폴더 `~/.claude/projects/<project>/memory/`는 "keyed by the repository path". 인코딩 규칙은 없음 | 2026-12-06 | https://code.claude.com/docs/en/claude-directory | 열람. 규칙 자체는 미확인 |
| scratchpad 경로: macOS·Linux는 작업 폴더 경로의 영문·숫자 외 문자를 `-`로 바꾼 이름. Windows는 `<project>`가 16자 해시(예: `73295dabccd14c56`). OS가 지울 수 있음. Windows 메모리 폴더에는 이 규칙이 적용되는지 페이지에 없음 | 2026-12-06 | https://code.claude.com/docs/en/claude-directory | 열람 (요약 모델 경유) |
| 플러그인 설치 위치 `~/.claude/plugins`(claude-directory 페이지의 표). 플러그인 패키징 문서(plugins 페이지)는 이번에 열지 않음: **미확인** | 2026-12-06 | https://code.claude.com/docs/en/claude-directory | 열람 (요약 모델 경유). plugins 페이지 미열람 |
| 설정 파일이 잘못되면 그 파일 전체(훅 포함)가 적용되지 않을 수 있음 (`-p` 실행 예시) | 2026-12-06 | https://code.claude.com/docs/en/settings | 열람 (요약 모델 경유) |
| 데스크톱 앱도 같은 설정 파일을 읽는다. `agent`가 적용되는지는 미확인 | 2026-12-06 | https://code.claude.com/docs/en/settings | 열람 (요약 모델 경유) |
| 커뮤니티: SubagentStop의 `agent_type` 빈 값, `agent_transcript_path` 파일 미생성, 내부 호출이 SubagentStop을 냄 | 열람 불가 (확인 시각 2026-12-06). 버전·날짜 미확인 | https://claudeissues.com/issue/59719-subagentstop-hook-missing-agent-type-orphan-stop-events-without-paired-start | 열람 불가 (검색 요약만, 원문 미열람) |
| 커뮤니티: SubagentStop가 `agent_transcript_path` 기록이 끝나기 전에 실행됨 (닫힌 이슈) | 열람 불가 (확인 시각 2026-12-06). 날짜 미확인 | https://claudeissues.com/issue/25121-bug-subagentstop-hook-fires-before-agent-transcript-path-is-fully-flushed-to-dis | 열람 불가 (검색 요약만) |
| 커뮤니티: 공식 문서 SubagentStop 스키마 누락 보고 (`agent_id`, `agent_transcript_path`) | 열람 불가 (확인 시각 2026-12-06). 날짜 미확인 | https://claudeissues.com/issue/11726-docs-subagentstop-hook-reference-missing-agent-id-and-agent-transcript-path-adde | 열람 불가 (검색 요약만). 공식 페이지의 필드 목록과 대조는 위 공식 행 참고 |

## 바꿀 파일
임시 위치 파일. 이 목록 밖은 구현하지 않는다. 시험 스크립트와 샘플 프로젝트는 세션 scratchpad에 둔다(목록 밖).

| 경로 | 바꿀 내용 |
|---|---|
| `dist/claude-general/agents/orchestrator.md` | "0009 결정" 링크와 `guard_paths.py`·`settings.json` 언급을 "훅", "프로젝트 `.claude/settings.json`의 `agent`"로 바꾼다. 맨 앞에 "프로젝트 CLAUDE.md의 명령·식별자를 따른다" 한 줄 추가 |
| `dist/claude-general/agents/planner.md` | `docs/findings.md`를 "분석 결론 문서(있으면)"로 바꾼다. `docs/decisions/` 참조 유지 |
| `dist/claude-general/agents/designer.md` | "2023-12 이후 자료만"을 "프로젝트 CLAUDE.md에 정한 기준 날짜 이후(없으면 조사 시점 기준 최근 자료)"로, "uv.lock·compose.yaml"을 "프로젝트의 잠금 파일과 실행 환경 설정"으로 바꾼다 |
| `dist/claude-general/agents/implementer.md` | `.claude/skills/<이름>/SKILL.md` 예시 이름(analyze-step 등)을 빼고 "`.claude/skills/`에 있는 절차 문서가 있으면 따른다"로 바꾼다. 기록 파일 이름(`findings.md`, `run-times.md`)을 "CLAUDE.md의 기록 절"로 바꾼다 |
| `dist/claude-general/agents/reviewer.md` | 점검표의 "2023-12 이후"와 "uv.lock·compose.yaml"을 designer와 같은 일반 표현으로 바꾼다 |
| `dist/claude-general/agents/result-verifier.md` | "`staOrder`와 `sttn_seq`는 1 차이" 항목을 "정류장 순번 기준이 0부터인지 1부터인지"로 바꾼다 |
| `dist/claude-general/agents/source-researcher.md` | "대중교통 데이터 소스"를 "외부 데이터 소스"로, "2023-12 이후"를 designer와 같은 기준으로 바꾼다 |
| `dist/claude-general/hooks/agent_rules.py` | 루트 함수(`CLAUDE_PROJECT_DIR`→cwd), 활성화 조건(`agent` 값 확인), 설정 파일 읽기(깨지면 기본값 + stderr 한 줄), 메모리 경로(`[^A-Za-z0-9]`→`-`), PROTECTED에 `.claude/agent-structure.json`과 `~/.claude/` 설치 경로 3개 추가, `write_rules` 기본값과 `@memory` 토큰, 기본 `code_paths`·`record_paths`와 `is_code()`·`is_record()` 함수를 둔다 |
| `dist/claude-general/hooks/guard_paths.py` | 활성화 조건과 끄기 스위치를 확인해 출력 없이 exit 0. 나머지 판정은 `agent_rules.allowed()` 그대로 |
| `dist/claude-general/hooks/check_records.py` | `ROOT`·`CODE`·`RECORDS` 상수를 빼고 `agent_rules`의 루트, `is_code()`, `is_record()`를 쓴다. `HANDOFF.md` 제거. 활성화 조건과 끄기 스위치 추가. SubagentStop 범위 판정과 기록 요구 입력을 transcript 편집 경로로만 만들고, mtime 목록(`changed_since`)은 transcript에 없는 파일에 대해 stderr 경고만 남긴다(선택 7) |
| `dist/claude-general/settings-snippet.json` | `hooks` 3개(PreToolUse guard, SubagentStop·Stop check)를 `python "$HOME/.claude/hooks/<파일>.py"` 형태로, `env`에 `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH: "1"`, `agent`에 `"orchestrator"`. PostToolUse 로그 훅은 넣지 않는다 |
| `dist/claude-general/agent-structure.example.json` | 선택 2의 키 4개를 기본값으로 채운 예시. `enabled`는 `true`, `write_rules`는 `{}` |
| `dist/claude-general/INSTALL.md` | 아래 "설치 문서 구성"의 번호 목록(1~8)을 그대로 쓴다 |
| `TASKS.md` | 7-1 상태 한 줄만 갱신(구현 완료 시) |
| `docs/troubleshooting.md` | 구현 중 오류가 난 경우에만 한 줄 추가 |

바꿀 파일 수: 임시 위치 13개 + `TASKS.md` 1개 (+ 오류가 있을 때 `docs/troubleshooting.md`). `.claude/`는 바꾸지 않는다.

### 설치 문서 구성 (INSTALL.md 번호 목록)
1. 백업: `~/.claude/agents/`, `~/.claude/hooks/`, `~/.claude/settings.json`을 날짜 폴더에 복사한다.
2. 복사: `dist/claude-general/agents/*.md` 7개를 `~/.claude/agents/`에, `dist/claude-general/hooks/*.py` 3개를 `~/.claude/hooks/`에 복사한다.
3. settings 병합: `settings-snippet.json`의 `hooks`(이벤트별 배열에 항목 추가, 기존 항목 유지)와 `env`(키 추가)만 `~/.claude/settings.json`에 넣는다. `agent`는 옮기지 않는다.
4. 프로젝트 켜기: 적용할 프로젝트의 `.claude/settings.json`(또는 `settings.local.json`)에 `"agent": "orchestrator"`를 넣는다.
5. 설정 파일 (선택): `agent-structure.example.json`을 프로젝트 `.claude/agent-structure.json`으로 복사하고 필요한 키만 남긴다. 없으면 기본값으로 판정한다.
6. 확인: 세션을 열고 `/status`의 Setting sources에 사용자 설정과 프로젝트 설정이 보이는지 확인한다. 이어서 planner에게 범위 밖 파일 수정을 요청해 PreToolUse 거부와 SubagentStop 차단 메시지가 나오는지 본다.
7. 끄기: (a) `agent-structure.json`의 `"enabled": false`, 또는 (b) 프로젝트의 `agent` 키를 빼거나 다른 값으로 바꾼다. (b)는 사용자 설정이 아니라 프로젝트 파일에서 한다.
8. 되돌리기: `~/.claude/agents/`에서 7개, `~/.claude/hooks/`에서 3개를 지우고, `settings.json`을 1번 백업으로 되돌리고, 프로젝트의 `agent` 키를 뺀다.

주의: 이 프로젝트의 `.claude/`에도 같은 훅이 있으면 두 번 실행된다(중복 사유 출력). 이 프로젝트 쪽 정리는 별도 작업이다. `python` 명령 이름(`py` 또는 `python3`)과 `$HOME` 확장은 미확인이며 설치 문서에 대처 방법을 적는다.

## 시험 방법

시험 harness: `.tmp/7-1-test/run_tests.py`(두 훅 폴더를 각각 subprocess로 실행해 결과를 JSON으로 낸다, `changed_since`는 빈 집합으로 대체). 샘플 프로젝트: `.tmp/7-1-test/` 안의 임시 폴더(git 없음, R31·R32용 샘플 git 저장소는 별도 생성). 사용자 실행 결과: 행 58, 불일치 5(D1~D5), S1~S6 통과.

| 완료 기준 | 명령 또는 절차 | 확인 값 |
|---|---|---|
| 1. 파일 목록 | `Get-ChildItem -Recurse -File "<프로젝트>\dist\claude-general" \| Select-Object FullName` | 13개 파일, 경로가 위 목록과 같음 |
| 2. 금칙어 | `rg -n "3103\|216000107\|41007164\|uv\.lock\|compose\.yaml\|analyze-step\|check-collection\|probe-source\|run-experiment\|HANDOFF\|2023-12\|staOrder\|collector/\|pipeline/\|models/\|analysis/\|flink/\|tools/\|db/\|catalog/" "<프로젝트>\dist\claude-general"` | 출력 0줄 |
| 3. 판정 동일 | `uv run --no-project --python 3.12 python .tmp\7-1-test\run_tests.py` (harness가 `.claude\hooks`와 `dist\claude-general\hooks`를 각각 실행해 비교, `changed_since` 대체) | 행 수 58 (T01~T28, R01~R30), 불일치 수 5 (D1 R04, D2 R05, D3 R06, D4 T17, D5 T27). 그 밖 불일치 0 |
| 3-b. 범위 판정 (D6) | `.tmp/7-1-test/`의 샘플 git 저장소에서 실제 `changed_since`로 R31·R32 실행 | 행 2, 불일치 1 (R31, D6). R32 동일 |
| 4. 덮어쓰기 | 샘플 프로젝트에서 S1~S3 실행 | S1 deny, S2 allow, S3 record 없음/차단 (아래 표) |
| 5. 끄기 | 샘플 설정 `"enabled": false`에서 guard·check 실행 | stdout 없음, 종료 코드 0 (S4) |
| 6. `.claude/` 불변 | 구현 전: `Get-ChildItem -Recurse -File -Force "<프로젝트>\.claude" \| Get-FileHash -Algorithm SHA256 \| Select-Object Hash,Path > <scratchpad>\claude_before.txt`. 구현 후 같은 명령을 `claude_after.txt`로 저장하고 `Compare-Object (Get-Content before) (Get-Content after)` | 차이 0줄 |
| 7. 미확인 | 근거 표 확인 | (a)(b)(d) 확인, (c) 부분 확인 (이 설계서의 "완료 기준 7 판정") |
| 8. 설치 문서 | `INSTALL.md` 열람 | 1~8번 목록 존재 |

### 시험표 (완료 기준 3, 판정 함수 기준)
입력 형식: 담당 이름, 대상 경로 (T: `allowed()`), 기록 입력 (R: `record_reasons()`·`subagent_reasons()`·`main()`). "현재(예상)"은 현재 코드를 읽어 계산한 예상값이며 구현 후 실제 출력과 대조한다.

| 번호 | 구분 | 입력 | 현재(예상) | 일반판(기대) | 결과 |
|---|---|---|---|---|---|
| T01 | 담당 | orchestrator, `docs/user-corrections.md` | 허용 | 허용 | 동일 |
| T02 | 담당 | orchestrator, `docs/troubleshooting.md` | 허용 | 허용 | 동일 |
| T03 | 담당 | orchestrator, 메모리 폴더의 `project-purpose.md` | 허용 | 허용 | 동일 |
| T04 | 담당 | orchestrator, `TASKS.md` | 거부 | 거부 | 동일 |
| T05 | 담당 | orchestrator, `collector/collect.py` | 거부 | 거부 | 동일 |
| T06 | 담당 | orchestrator, `.claude/hooks/guard_paths.py` | 거부 | 거부 | 동일 |
| T07 | 담당 | orchestrator, `C:\Users\<사용자>\.claude\settings.json` | 거부 | 거부 | 동일 |
| T08 | 담당 | planner, `TASKS.md` | 허용 | 허용 | 동일 |
| T09 | 담당 | planner, `docs/design/0001-x.md` | 거부 | 거부 | 동일 |
| T10 | 담당 | designer, `docs/design/0001-x.md` | 허용 | 허용 | 동일 |
| T11 | 담당 | designer, `docs/decisions/0010-x.md` | 허용 | 허용 | 동일 |
| T12 | 담당 | designer, `pipeline/trip_logic.py` | 거부 | 거부 | 동일 |
| T13 | 담당 | implementer, `pipeline/trip_logic.py` | 허용 | 허용 | 동일 |
| T14 | 담당 | implementer, `.claude/settings.json` | 거부 | 거부 | 동일 |
| T15 | 담당 | implementer, `.claude/agents/planner.md` | 거부 | 거부 | 동일 |
| T16 | 담당 | implementer, `.claude/skills/x/SKILL.md` | 허용 | 허용 | 동일 |
| T17 | 담당 | implementer, `.claude/agent-structure.json` | 허용 | 거부 | 차이 D4 |
| T18 | 담당 | implementer, 프로젝트 밖 `C:\Users\<사용자>\Desktop\outside.txt` | 거부 | 거부 | 동일 |
| T19 | 담당 | implementer, 프로젝트 밖으로 나가는 상대 경로(`..\..\outside.txt` 해석 결과) | 거부 | 거부 | 동일 |
| T20 | 담당 | implementer, `dist/claude-general/agents/planner.md` | 허용 | 허용 | 동일 |
| T21 | 담당 | reviewer, `docs/findings.md` | 거부 | 거부 | 동일 |
| T22 | 담당 | result-verifier, `data/x.csv` | 거부 | 거부 | 동일 |
| T23 | 담당 | source-researcher, `TASKS.md` | 거부 | 거부 | 동일 |
| T24 | 담당 | 메인 스레드(agent_type 없음), `TASKS.md` | 거부 | 거부 | 동일 |
| T25 | 담당 | general-purpose(목록 밖), `pipeline/x.py` | 허용 | 허용 | 동일 |
| T26 | 담당 | general-purpose, `.claude/hooks/check_records.py` | 거부 | 거부 | 동일 |
| T27 | 담당 | general-purpose, `C:\Users\<사용자>\.claude\hooks\guard_paths.py` | 허용 | 거부 | 차이 D5 |
| T28 | 담당 | orchestrator, 다른 프로젝트의 메모리 폴더 파일 | 거부 | 거부 | 동일 |
| R01 | 기록 | implementer, 코드 `pipeline/x.py`, 기록 없음, 오류 0 | 기록 요구 | 기록 요구 | 동일 |
| R02 | 기록 | implementer, 코드 `pipeline/x.py` + `TASKS.md` | 없음 | 없음 | 동일 |
| R03 | 기록 | implementer, `pyproject.toml` | 없음 | 없음 | 동일 |
| R04 | 기록 | implementer, `grafana/provisioning/dashboards/dashboards.yaml` | 없음 | 기록 요구 | 차이 D1 |
| R05 | 기록 | implementer, `flink/Dockerfile` | 기록 요구 | 없음 | 차이 D2 |
| R06 | 기록 | implementer, `HANDOFF.md` + `pipeline/x.py` | 없음 | 기록 요구 | 차이 D3 |
| R07 | 기록 | implementer, 코드 `pipeline/x.py`, 오류 2, 기록 없음 | 기록 + 오류 사유 | 동일 | 동일 |
| R08 | 기록 | implementer, 변경 없음, 오류 2, `docs/troubleshooting.md` | 없음 | 없음 | 동일 |
| R09 | 기록 | implementer, `docs/findings.md`, 오류 1 | 오류 사유 | 오류 사유 | 동일 |
| R10 | 기록 | planner, 변경 없음 | 산출물 없음 | 산출물 없음 | 동일 |
| R11 | 기록 | planner, `TASKS.md` | 없음 | 없음 | 동일 |
| R12 | 기록 | planner, `pipeline/x.py` | 범위 밖 | 범위 밖 | 동일 |
| R13 | 기록 | reviewer, `docs/x.md` | 범위 밖 | 범위 밖 | 동일 |
| R14 | 기록 | implementer, `.claude/hooks/x.py` | 범위 밖 + 기록 요구 | 동일 | 동일 |
| R15 | 기록 | SubagentStop, agent_type general-purpose, `pipeline/x.py` | 없음 | 없음 | 동일 |
| R16 | 기록 | SubagentStop, implementer, `agent_transcript_path` 없음 | 없음 | 없음 | 동일 |
| R17 | 기록 | SubagentStop, agent_type 빈 값 | 없음 | 없음 | 동일 |
| R18 | 기록 | SubagentStop, agent_type orchestrator | 없음 | 없음 | 동일 |
| R19 | 기록 | Stop(메인), 코드 `collector/a.py`, 기록 없음 | 차단 | 차단 | 동일 |
| R20 | 기록 | Stop(메인), 변경 없음 | 없음 | 없음 | 동일 |
| R21 | 기록 | Stop(메인), `stop_hook_active` true, 코드 변경 | 없음 | 없음 | 동일 |
| R22 | 기록 | Stop(메인), `README.md` | 없음 | 없음 | 동일 |
| R23 | 기록 | Stop(메인), `docs/x.md`, 오류 1 | 오류 사유 | 오류 사유 | 동일 |
| R24 | 기록 | Stop(메인), `data/x.csv` | 없음 | 없음 | 동일 |
| R25 | 기록 | Stop(메인), `compose.yaml` | 차단 | 차단 | 동일 |
| R26 | 기록 | Stop(메인), `catalog/datasets.yaml` | 차단 | 차단 | 동일 |
| R27 | 기록 | Stop(메인), `collector/a.py` + `CLAUDE.md` | 없음 | 없음 | 동일 |
| R28 | 기록 | Stop(메인), `db/002_trip_event.sql` | 차단 | 차단 | 동일 |
| R29 | 기록 | Stop(메인), `tests/test_trip_logic.py` | 차단 | 차단 | 동일 |
| R30 | 기록 | Stop(메인), `analysis/x.py` + `docs/findings.md` | 없음 | 없음 | 동일 |
| R31 | 기록 | SubagentStop, implementer, transcript 편집 없음, 실제 git에서 `pipeline/x.py`만 mtime 변경 (샘플 git 저장소) | 범위 밖 차단 | 차단 없음, stderr 경고 | 차이 D6 |
| R32 | 기록 | SubagentStop, planner, transcript가 `pipeline/x.py`를 Edit (실제 git) | 범위 밖 차단 | 범위 밖 차단 | 동일 |

샘플 프로젝트(완료 기준 4, 5, 설정 파일 동작). 현재 훅에는 설정 파일이 없으므로 "현재"는 해당 없음.

| 번호 | 입력 | 기대 결과 | 확인 |
|---|---|---|---|
| S1 | 설정 없음, orchestrator가 `notes/x.md` 쓰기 (기본값) | permissionDecision deny | 기본값 판정 |
| S2 | `write_rules.orchestrator`에 `"notes/"` 추가 후 같은 쓰기 | 허용 | 덮어쓰기 쓰기 경로 (완료 기준 4) |
| S3 | `record_paths`에 `"NOTES.md"` 추가 후 Stop(메인), 코드 `pipeline/x.py` + `NOTES.md` | 차단 없음. 설정을 빼면 차단 | 덮어쓰기 기록 경로 (완료 기준 4) |
| S4 | `"enabled": false`에서 guard·check 실행 | stdout 없음, exit 0 (두 훅 모두) | 끄기 (완료 기준 5) |
| S5 | 샘플 `.claude/settings.json`에서 `agent` 키 삭제 후 guard·check 실행 | stdout 없음, exit 0 | 활성화 조건 (G1) |
| S6 | `agent-structure.json`을 깨진 JSON으로 두고 S1 실행 | S1과 같은 deny, stderr 한 줄 | 깨짐 처리 |

## 남은 위험·미확인
- 완료 기준 7 판정 (근거 표의 공식 문서 행 기준):
  - (a) 프로젝트 `agent`가 사용자 `agent`보다 우선: **확인**. 설정 우선순위(프로젝트 공유 > 사용자, 스칼라 키는 상위 값) + sub-agents 페이지의 "set `agent` in `.claude/settings.json`". 원문은 요약 모델 경유 열람.
  - (b) 같은 이름의 프로젝트 담당이 사용자 담당보다 우선: **확인**. sub-agents 페이지 우선순위 표(3 프로젝트, 4 사용자) 및 "higher-priority location". 요약 모델 경유 열람.
  - (c) 사용자 폴더 훅에 `CLAUDE_PROJECT_DIR`이 주어지는지: **부분 확인 (미확인)**. 공식 문서는 변수를 정의하고 훅 프로세스에 전달한다고 적지만, 사용자 설정 훅에서 받는지는 적지 않았다. 설계는 없을 때 cwd로 폴백한다. 세션을 하위 폴더에서 시작하면 루트가 틀려 프로젝트 `agent` 값을 못 찾고 훅이 꺼진다(fail-open, 보호 없음). 실제 시험 필요.
  - (d) SubagentStop의 `agent_transcript_path`: **확인** (공식 hooks 페이지의 SubagentStop 필드 목록과 예시 JSON). `agent_type`의 빈 값 조건은 **미확인**. 커뮤니티 보고는 **확인 불가**(열람 불가). 선택 5의 처리는 현재 코드 그대로 유지한다.
- 데스크톱 앱에서 `agent` 설정이 적용되는지: **미확인** (0009 남은 위험과 같음). 공식 문서는 같은 설정 파일을 읽는다고만 한다.
- 메모리 폴더 인코딩 규칙: **미확인**. 영문·숫자 외 문자를 `-`로 바꾸는 규칙을 가정. `_`, `.`, 공백, 한글 경로에서 틀릴 수 있다. 틀리면 orchestrator의 `@memory` 쓰기만 막힌다(실패가 안전 쪽).
- 명령 훅의 `$HOME` 확장(Windows): **미확인**.
- Bash로 쓰는 우회, `.gitignore` 대상 파일: 0009와 같다.
- Stop 차단 상한: 기록 요구를 8번 연속 무시하면 Claude가 턴을 끝낸다(공식 문서 확인). 훅은 막지 못한다.
- 중복 실행: 이 프로젝트에 사용자 훅을 설치하면 프로젝트 훅과 함께 돌아 사유가 두 번 나온다. 정리는 별도 작업.
- 사용자 `env`의 `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH`는 모든 프로젝트에 적용된다. 중첩 호출을 쓰는 다른 프로젝트에 영향이 있다.
- 사용자 폴더 담당은 모든 프로젝트에서 호출될 수 있다. 훅은 `agent` 키가 있는 프로젝트에서만 동작하므로, 키가 없는 프로젝트에서는 담당 쓰기 제한이 없다(의도된 동작).
- 완료 기준 6(`.claude/` 불변)은 구현 전 목록을 먼저 저장해야 판정된다. 구현 담당이 시작 전에 저장해야 한다.
- 로그 훅(`log_tool_use.py`)은 일반판에서 뺐다. 제안: 로그 경로를 설정 키로 받는 일반판 훅은 별도 작업으로 한다.
- 커뮤니티 보고(claudeissues, 검색 요약만): SubagentStop 페이로드가 실제로 어떤지 원문을 열지 못했다. 시험에서 실제 SubagentStop 이벤트 1건을 기록해 확인하는 것이 좋다(구현 담당 수동 시험, 이 설계 범위 안).
- SubagentHandback 도구(공식 문서: v2.1.271 이상)로 담당이 보고하면 `last_assistant_message`가 최종 보고가 아닐 수 있다. 현재 훅은 transcript만 보므로 영향은 없어 보이나 미확인.
