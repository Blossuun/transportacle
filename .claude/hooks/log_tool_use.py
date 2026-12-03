"""Claude Code 훅: 도구 실행을 logs/claude/날짜.jsonl에 남긴다. 출력 내용은 저장하지 않는다."""
import json
import re
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KST = timezone(timedelta(hours=9))
FIELDS = (
    "description", "command", "file_path", "pattern", "path", "url", "query",
    "skill", "args", "subagent_type", "action", "run_in_background",
)
MAX_LENGTH = 2000


def load_secrets():
    secrets = set()
    try:
        lines = (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return secrets
    for line in lines:
        name, _, value = line.partition("=")
        value = value.strip().strip("\"'")
        if name.strip().startswith("#") or len(value) < 8:
            continue
        plain = urllib.parse.unquote(value)
        secrets |= {value, plain, urllib.parse.quote(plain, safe=""), urllib.parse.quote_plus(plain)}
    return secrets


def clean(value, secrets):
    if not isinstance(value, str):
        return value
    for secret in sorted(secrets, key=len, reverse=True):
        value = value.replace(secret, "[KEY]")
    value = re.sub(r"(?i)((?:service_?key|api_?key|token|password)\s*[=:]\s*)[^\s&\"']+", r"\1[KEY]", value)
    return value if len(value) <= MAX_LENGTH else value[:MAX_LENGTH] + "...(잘림)"


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    secrets = load_secrets()
    tool_input = event.get("tool_input") or {}
    now = datetime.now(KST)
    entry = {
        "at": now.isoformat(timespec="milliseconds"),
        "session": event.get("session_id"),
        "event": event.get("hook_event_name"),
        "tool": event.get("tool_name"),
        "input": {k: clean(tool_input[k], secrets) for k in FIELDS if k in tool_input},
    }
    if event.get("error"):
        entry["error"] = clean(str(event["error"]), secrets)
    folder = ROOT / "logs" / "claude"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"log_tool_use: {type(e).__name__}", file=sys.stderr)
    sys.exit(0)
