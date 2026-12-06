"""Claude Code Stop·SubagentStop 훅.

Stop(메인): 이번 턴에 편집 도구로 코드를 고쳤거나 도구 오류가 났는데 기록 문서를 고치지 않았으면 기록을 요구한다.
SubagentStop(담당): 범위 밖 변경, planner·designer 산출물 유무, implementer 기록을 검사한다.
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_rules import MAIN, WRITE_RULES, allowed  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CODE = ("collector/", "pipeline/", "models/", "analysis/", "flink/", "tools/", "db/", "tests/", "catalog/", ".claude/", "compose.yaml")
RECORDS = ("docs/", "TASKS.md", "CLAUDE.md", "HANDOFF.md")
EDIT_TOOLS = {"Edit", "Write", "NotebookEdit"}


def relative(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return None


def is_prompt(entry):
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return isinstance(content, list) and not any(c.get("type") == "tool_result" for c in content if isinstance(c, dict))


def this_turn(transcript):
    entries = []
    for line in Path(transcript).read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    start = max((i for i, e in enumerate(entries) if is_prompt(e)), default=-1)
    return entries[start + 1:]


def changed_since(start):
    """이번 턴 시작 뒤 수정된 작업 트리 파일. Bash·스크립트로 고친 파일도 잡는다(Edit 도구만 보면 놓친다)."""
    out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=ROOT, capture_output=True,
                         text=True, encoding="utf-8", timeout=5).stdout
    paths = set()
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip().strip('"')
        try:
            if (ROOT / path).stat().st_mtime >= start:
                paths.add(path)
        except OSError:
            continue
    return paths


def scan(turn):
    """편집 도구로 고친 경로와 도구 오류 수."""
    paths, errors = set(), 0
    for entry in turn:
        for item in (entry.get("message") or {}).get("content") or []:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_result" and item.get("is_error"):
                errors += 1
            if item.get("type") == "tool_use" and item.get("name") in EDIT_TOOLS:
                path = relative((item.get("input") or {}).get("file_path") or (item.get("input") or {}).get("notebook_path") or "")
                if path:
                    paths.add(path)
    return paths, errors


def record_reasons(paths, errors):
    code, records = set(), set()
    for path in paths:
        if path.startswith(RECORDS):
            records.add(path)
        elif path.startswith(CODE):
            code.add(path)
    reasons = []
    if code and not records:
        reasons.append(f"코드·설정을 고쳤다({', '.join(sorted(code)[:5])}). 상태가 바뀐 작업은 TASKS.md, 설계 결정은 docs/decisions/에 적는다")
    if errors and "docs/troubleshooting.md" not in records:
        reasons.append(f"도구 오류가 {errors}건 있었다. 잘못된 가정이나 새로 배운 점이면 docs/troubleshooting.md에 한 줄 적는다")
    return reasons


def subagent_reasons(event):
    """담당 에이전트가 끝날 때: 범위 밖 변경, 산출물 유무, (구현이면) 기록."""
    agent = event.get("agent_type")
    if agent not in WRITE_RULES or agent == MAIN or not event.get("agent_transcript_path"):
        return []
    entries = _all_entries(event["agent_transcript_path"])
    paths, errors = scan(entries)
    stamps = [e.get("timestamp") for e in entries if e.get("timestamp")]
    if stamps:
        paths |= changed_since(datetime.fromisoformat(min(stamps).replace("Z", "+00:00")).timestamp())
    reasons = []
    outside = sorted(p for p in paths if not allowed(agent, ROOT / p))
    if outside:
        reasons.append(f"{agent}가 범위 밖 파일을 바꿨다({', '.join(outside[:5])}). 되돌리고, 필요했던 이유를 보고에 적는다")
    if agent in ("planner", "designer") and not paths:
        reasons.append(f"{agent} 산출물 파일이 없다. 쓰지 않아도 되는 이유가 있으면 보고에 한 줄 적는다")
    if agent == "implementer":
        reasons += record_reasons(paths, errors)
    return reasons


def _all_entries(transcript):
    entries = []
    for line in Path(transcript).read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    if event.get("stop_hook_active"):
        return
    if event.get("hook_event_name") == "SubagentStop":
        reasons = subagent_reasons(event)
    elif event.get("transcript_path"):
        # 메인: 담당이 바꾼 파일은 각 담당의 SubagentStop에서 검사하므로 메인이 편집 도구로 고친 것만 본다.
        reasons = record_reasons(*scan(this_turn(event["transcript_path"])))
    else:
        return
    if reasons:
        reasons.append("기록할 내용이 없으면 이유를 한 줄로 말하고 끝낸다")
        print(json.dumps({"decision": "block", "reason": " / ".join(reasons)}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"check_records: {type(e).__name__}", file=sys.stderr)
    sys.exit(0)
