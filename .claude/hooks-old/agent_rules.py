"""에이전트별로 쓸 수 있는 경로. guard_paths.py(PreToolUse)와 check_records.py(SubagentStop)가 함께 쓴다."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MEMORY = Path.home() / ".claude" / "projects" / re.sub(r"[:\\/]", "-", str(ROOT)) / "memory"

# 어느 에이전트도 고칠 수 없다(감시 장치 자체). 사용자가 직접 고친다.
PROTECTED = (".claude/hooks/", ".claude/agents/", ".claude/settings.json", ".claude/settings.local.json")

# None은 프로젝트 안 어디든(PROTECTED 제외). 목록에 없는 에이전트는 이 구조 밖이라 PROTECTED만 막는다.
WRITE_RULES = {
    "orchestrator": ("docs/user-corrections.md", "docs/troubleshooting.md", MEMORY),
    "planner": ("TASKS.md",),
    "designer": ("docs/design/", "docs/decisions/"),
    "implementer": None,
    "reviewer": (),
    "result-verifier": (),
    "source-researcher": (),
}
MAIN = "orchestrator"  # 훅 입력에 agent_type이 없으면 메인 스레드


def relative(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return None


def allowed(agent, path):
    rel = relative(path)
    if rel and rel.startswith(PROTECTED):
        return False
    if agent not in WRITE_RULES:
        return True
    rules = WRITE_RULES[agent]
    if rules is None:
        return rel is not None
    for rule in rules:
        if isinstance(rule, Path):
            try:
                Path(path).resolve().relative_to(rule.resolve())
                return True
            except (ValueError, OSError):
                continue
        elif rel and (rel == rule or (rule.endswith("/") and rel.startswith(rule))):
            return True
    return False


def describe(agent):
    rules = WRITE_RULES.get(agent)
    if rules is None:
        return "프로젝트 안(.claude/hooks·agents·settings 제외)"
    if not rules:
        return "없음(읽기 전용)"
    return ", ".join("메모리 폴더" if isinstance(r, Path) else r for r in rules)
