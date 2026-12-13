"""Claude Code PreToolUse 훅(일반판): 담당이 허용 경로 밖 파일을 Edit·Write·NotebookEdit로 고치면 막는다.

프로젝트 설정의 agent가 orchestrator가 아니거나 agent-structure.json의 enabled가 false면 아무것도 출력하지 않는다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_rules import MAIN, active, allowed, describe, relative  # noqa: E402


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    if not active():
        return
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not path:
        return
    path = Path(path)
    if not path.is_absolute():
        path = Path(event.get("cwd") or ".") / path
    agent = event.get("agent_type") or MAIN
    if allowed(agent, path):
        return
    reason = f"{agent}는 {relative(path) or path}를 고칠 수 없다. 쓸 수 있는 곳: {describe(agent)}. 다른 담당에게 맡기거나 사용자에게 알린다"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"guard_paths: {type(e).__name__}", file=sys.stderr)
    sys.exit(0)
