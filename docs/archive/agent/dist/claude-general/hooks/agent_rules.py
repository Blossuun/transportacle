"""에이전트 구조 훅 공통 판정(일반판). guard_paths.py(PreToolUse)와 check_records.py(Stop·SubagentStop)가 함께 쓴다.

프로젝트 루트는 CLAUDE_PROJECT_DIR(없으면 현재 작업 폴더). 프로젝트별 설정은 .claude/agent-structure.json.
이 훅은 프로젝트 설정의 agent 값이 "orchestrator"일 때만 동작한다.
"""
import copy
import json
import os
import re
import sys
from pathlib import Path

MAIN = "orchestrator"  # 훅 입력에 agent_type이 없으면 메인 스레드
ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()).resolve()
HOME_CLAUDE = Path.home() / ".claude"
MEMORY = HOME_CLAUDE / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(ROOT)) / "memory"

# 어느 담당도 고칠 수 없다(감시 장치 자체). 사용자가 직접 고친다.
PROTECTED = (".claude/hooks/", ".claude/agents/", ".claude/settings.json", ".claude/settings.local.json",
             ".claude/agent-structure.json")
PROTECTED_ABS = (HOME_CLAUDE / "hooks", HOME_CLAUDE / "agents", HOME_CLAUDE / "settings.json")

DEFAULT_CONFIG = {
    "enabled": True,
    # None은 프로젝트 안 어디든(PROTECTED 제외). 목록에 없는 담당은 이 구조 밖이라 PROTECTED만 막는다.
    "write_rules": {
        "orchestrator": ["docs/user-corrections.md", "docs/troubleshooting.md", "@memory"],
        "planner": ["TASKS.md"],
        "designer": ["docs/design/", "docs/decisions/"],
        "implementer": None,
        "reviewer": [],
        "result-verifier": [],
        "source-researcher": [],
    },
    "code_paths": [".claude/", ".py", ".sql", ".yaml", ".yml", ".sh", ".ps1", ".js", ".ts"],
    "record_paths": ["docs/", "TASKS.md", "CLAUDE.md"],
}

_config = None


def _warn(msg):
    print(f"agent_rules: {msg}", file=sys.stderr)


def config():
    """설정 파일을 한 번 읽어 캐시한다. 없으면 기본값, 깨졌으면 기본값과 stderr 한 줄."""
    global _config
    if _config is not None:
        return _config
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    path = ROOT / ".claude" / "agent-structure.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("최상위가 객체가 아님")
            if "enabled" in data:
                if not isinstance(data["enabled"], bool):
                    raise ValueError("enabled가 true/false가 아님")
                cfg["enabled"] = data["enabled"]
            for key in ("code_paths", "record_paths"):
                if key in data:
                    if not (isinstance(data[key], list) and all(isinstance(x, str) for x in data[key])):
                        raise ValueError(f"{key}가 문자열 목록이 아님")
                    cfg[key] = data[key]
            if "write_rules" in data:
                rules = data["write_rules"]
                if not isinstance(rules, dict):
                    raise ValueError("write_rules가 객체가 아님")
                for name, value in rules.items():
                    if value is not None and not (isinstance(value, list) and all(isinstance(x, str) for x in value)):
                        raise ValueError(f"write_rules.{name}가 목록 또는 null이 아님")
                    cfg["write_rules"][name] = value  # 담당 이름 단위로 덮어쓴다
        except (OSError, ValueError) as e:
            _warn(f"agent-structure.json을 읽지 못해 기본값으로 판정 ({type(e).__name__}: {e})")
            cfg = copy.deepcopy(DEFAULT_CONFIG)
    _config = cfg
    return cfg


def agent_setting():
    """프로젝트 설정의 agent 값. settings.local.json에 있으면 그 값, 없으면 settings.json."""
    for name in ("settings.local.json", "settings.json"):
        path = ROOT / ".claude" / name
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            _warn(f"{name}을 읽지 못해 훅을 끈다 ({type(e).__name__})")
            return None
        if isinstance(data, dict) and "agent" in data:
            return data["agent"]
    return None


def active():
    """훅이 판정하는지. agent가 orchestrator이고 끄기 스위치(enabled)가 켜져 있을 때만."""
    if agent_setting() != MAIN:
        return False
    return config()["enabled"]


def relative(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return None


def _under(path, base):
    """path가 base 자신이거나 base 아래이면 True."""
    try:
        Path(path).resolve().relative_to(Path(base).resolve())
        return True
    except (ValueError, OSError):
        return False


def _matches(path, rel, item):
    """목록 항목 규칙: @memory는 메모리 폴더, /로 끝나면 폴더 접두, .으로 시작하고 /가 없으면 확장자, 나머지는 루트 기준 파일 경로."""
    if item == "@memory":
        return _under(path, MEMORY)
    if rel is None:
        return False
    if item.endswith("/"):
        return rel.startswith(item)
    if item.startswith(".") and "/" not in item:
        return rel.endswith(item)
    return rel == item


def _any_match(rel, items):
    return any(_matches(ROOT / rel, rel, item) for item in items)


def is_code(rel):
    return _any_match(rel, config()["code_paths"])


def is_record(rel):
    return _any_match(rel, config()["record_paths"])


def is_protected(path, rel):
    if rel is not None and rel.startswith(PROTECTED):
        return True
    return any(_under(path, p) for p in PROTECTED_ABS)


def allowed(agent, path):
    rel = relative(path)
    if is_protected(path, rel):
        return False
    rules_map = config()["write_rules"]
    if agent not in rules_map:
        return True
    rules = rules_map[agent]
    if rules is None:
        return rel is not None
    return any(_matches(path, rel, rule) for rule in rules)


def describe(agent):
    write_rules = config()["write_rules"]
    if agent not in write_rules or write_rules[agent] is None:
        return "프로젝트 안(.claude/hooks·agents·settings 제외)"
    rules = write_rules[agent]
    if not rules:
        return "없음(읽기 전용)"
    return ", ".join("메모리 폴더" if r == "@memory" else r for r in rules)
