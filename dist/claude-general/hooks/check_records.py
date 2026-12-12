"""Claude Code Stop·SubagentStop 훅(일반판).

Stop(메인): 이번 턴에 편집 도구로 코드를 고쳤거나 도구 오류가 났는데 기록 문서를 고치지 않았으면 기록을 요구한다.
SubagentStop(담당): 범위 밖 변경, planner·designer 산출물 유무, implementer 기록을 검사한다.
범위 판정은 담당 transcript의 편집 도구 경로만 쓴다. git 상태에만 있는 파일은 경고만 남긴다.
프로젝트 설정의 agent가 orchestrator가 아니거나 agent-structure.json의 enabled가 false면 아무것도 출력하지 않는다.
"""
import hashlib
import json
import re
import shlex
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_rules import HOME_CLAUDE, MAIN, ROOT, active, allowed, config, is_code, is_record, relative  # noqa: E402

EDIT_TOOLS = {"Edit", "Write", "NotebookEdit"}
SHELL_TOOLS = ("Bash", "PowerShell")
KST = timezone(timedelta(hours=9))
SKILL_LINE = re.compile(r"(?m)^\s*스킬:\s*(.+)$")
JUDGE = re.compile(r"(?m)^\s*판정:\s*(통과|반려)")
TASK_NO = re.compile(r"(?<![\d-])\d{1,2}-\d{1,2}[a-z]?(?!\d)")
AGENT_ID = re.compile(r"agentId: ([0-9a-f]+)")
AGENT_MSG = re.compile(r'<agent-message from="([0-9a-f]+)">(.*?)(?:</agent-message>|\Z)', re.S)
READ_CMDS = {"cat", "more", "less", "nl", "get-content", "gc"}
SEARCH_CMDS = {"grep", "egrep", "fgrep", "rg", "findstr", "select-string", "sls"}
LIST_CMDS = {"find", "ls", "dir", "tree", "get-childitem", "gci"}
CAND_HEAD = "| 날짜(KST) | 사유 | 서명 | 근거 | 제안 이름 | 상태 |\n|---|---|---|---|---|---|\n"


def is_prompt(entry):
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return True
    return isinstance(content, list) and not any(c.get("type") == "tool_result" for c in content if isinstance(c, dict))


def _all_entries(transcript):
    entries = []
    for line in Path(transcript).read_text(encoding="utf-8").splitlines():
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def this_turn(transcript):
    entries = _all_entries(transcript)
    start = max((i for i, e in enumerate(entries) if is_prompt(e)), default=-1)
    return entries[start + 1:]


def changed_since(start):
    """git 상태에서 start 이후 수정된 파일. 범위 판정에는 쓰지 않고 경고 문구에만 쓴다. git이 없으면 빈 집합."""
    try:
        out = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=ROOT, capture_output=True,
                             text=True, encoding="utf-8", timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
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
    """편집 도구로 고친 경로(루트 기준)와 도구 오류 수."""
    paths, errors = set(), 0
    for entry in turn:
        for item in (entry.get("message") or {}).get("content") or []:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_result" and item.get("is_error"):
                errors += 1
            if item.get("type") == "tool_use" and item.get("name") in EDIT_TOOLS:
                tool_input = item.get("input") or {}
                path = relative(tool_input.get("file_path") or tool_input.get("notebook_path") or "")
                if path:
                    paths.add(path)
    return paths, errors


def record_reasons(paths, errors):
    code = {p for p in paths if not is_record(p) and is_code(p)}
    records = {p for p in paths if is_record(p)}
    reasons = []
    if code and not records:
        reasons.append(f"코드·설정을 고쳤다({', '.join(sorted(code)[:5])}). 상태가 바뀐 작업은 TASKS.md, 설계 결정은 docs/decisions/에 적는다")
    if errors and "docs/troubleshooting.md" not in records:
        reasons.append(f"도구 오류가 {errors}건 있었다. 잘못된 가정이나 새로 배운 점이면 docs/troubleshooting.md에 한 줄 적는다")
    return reasons


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    return ""


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _blocks(entries):
    """모든 항목의 message.content 블록(dict)을 순서대로."""
    for e in entries:
        content = (e.get("message") or {}).get("content")
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    yield item


def _rel(path):
    return (relative(path) or path) if path else ""


def _skill_exists(name):
    return any((base / "skills" / name / "SKILL.md").is_file() for base in (ROOT / ".claude", HOME_CLAUDE))


def skill_reasons(agent, entries):
    """K1: 첫 프롬프트의 `스킬:` 줄에 적힌 스킬(폴더에 SKILL.md가 있는 것)을 Skill 도구로 호출했는가."""
    first = next((e for e in entries if is_prompt(e)), None)
    if first is None:
        return []
    m = SKILL_LINE.search(_text((first.get("message") or {}).get("content")))
    if not m:
        return []
    names = [n.strip("`") for n in re.split(r"[,\s]+", m.group(1))]
    names = [n for n in names if re.fullmatch(r"[\w.-]+", n) and _skill_exists(n)]
    used = {str((b.get("input") or {}).get("skill", "")).lstrip("/") for b in _blocks(entries)
            if b.get("type") == "tool_use" and b.get("name") == "Skill"}
    missing = [n for n in names if n not in used]
    if not missing:
        return []
    return [f"{agent}가 지정 스킬을 호출하지 않았다({', '.join(missing)}). "
            "Skill 도구로 호출해 절차를 따르거나, 쓰지 않은 이유를 보고에 한 줄 적는다"]


def _shell_steps(command):
    """구간(&&·||·;·줄바꿈)마다 첫 단계(파이프 앞)의 낱말 목록. 파이프 뒤 단계는 면제(E1)."""
    for seg in re.split(r"&&|\|\||;|\n", command):
        step = seg.split("|")[0]
        try:
            words = shlex.split(step)
        except ValueError:
            words = step.split()
        while words and re.match(r"[A-Za-z_]\w*=", words[0]):
            words = words[1:]
        if words:
            yield words


def _read_tool(tool, words):
    """P1~P4: 전용 도구로 바꿔야 하는 Bash 명령이면 그 도구 이름, 아니면 None."""
    name = words[0].replace("\\", "/").split("/")[-1].lower()
    if name.endswith(".exe"):
        name = name[:-4]
    args = words[1:]
    positional = [a for a in args if not a.startswith("-")]
    if name in READ_CMDS or (tool == "PowerShell" and name == "type"):
        return "Read" if positional else None
    if name in ("head", "tail"):
        return "Read" if positional else None
    if name == "sed":
        return "Read" if "-n" in args and len(positional) >= 2 else None
    if name in SEARCH_CMDS:
        return "Grep"
    if name in LIST_CMDS:
        if name == "ls" and any(a.startswith("-") and "l" in a for a in args):
            return None  # E: ls -l 계열은 크기·시각 확인
        return "Glob"
    return None


def tool_reasons(agent, entries):
    """P1~P5·E: Bash로 읽기 대체, 같은 범위 재독. 오탐 예외(E)는 여기서 거른다."""
    results = {}
    for b in _blocks(entries):
        if b.get("type") == "tool_result":
            results[b.get("tool_use_id")] = bool(b.get("is_error"))
    calls, seen = [], set()
    for b in _blocks(entries):
        if b.get("type") != "tool_use":
            continue
        if b.get("id"):
            if b["id"] in seen:
                continue
            seen.add(b["id"])
        calls.append(b)
    bad, reread, last = [], [], {}
    for i, call in enumerate(calls):
        name = call.get("name")
        inp = call.get("input") or {}
        err = results.get(call.get("id"), False)
        prev = calls[i - 1] if i else {}
        prev_shell_err = prev.get("name") in SHELL_TOOLS and results.get(prev.get("id"), False)
        if name in SHELL_TOOLS:
            command = inp.get("command") or ""
            desc = inp.get("description") or ""
            if err or prev_shell_err or "대체:" in desc or re.search(r"#[^\n]*대체:", command):
                continue  # E(2), E(3)
            for words in _shell_steps(command):
                tool = _read_tool(name, words)
                if tool:
                    bad.append(f"`{command[:60]}` → {tool}".replace("\n", " "))
                    break
        if name == "Read" and not err and inp.get("file_path"):
            path = _rel(inp["file_path"])
            key = (path, inp.get("offset"), inp.get("limit"), inp.get("pages"))
            if key in last:
                between = calls[last[key] + 1:i]
                blocked = any(c.get("name") in SHELL_TOOLS or
                              (c.get("name") in EDIT_TOOLS and _rel((c.get("input") or {}).get("file_path")) == path)
                              for c in between)
                if not blocked:
                    reread.append(path)
            last[key] = i
    reasons = []
    if bad:
        reasons.append(f"{agent}가 전용 도구 대신 Bash로 읽었다({'; '.join(bad[:3])}). "
                       "다음부터 Read·Grep·Glob을 쓰고, 불가피하면 description에 `대체: 사유`를 적는다. "
                       "이번 것은 보고에 사유 한 줄을 적고 끝낸다")
    if reread:
        reasons.append(f"{agent}가 같은 파일을 같은 범위로 다시 읽었다({', '.join(sorted(set(reread))[:3])}). "
                       "읽은 내용을 재사용한다")
    return reasons


def _agent_calls(entries):
    """Agent 호출을 id 중복 없이 순서대로 모으고, 각 호출의 결과(비동기는 agent-message들, 동기는 본문)와 판정을 붙인다."""
    bodies = {}
    for b in _blocks(entries):
        if b.get("type") == "tool_result":
            bodies[b.get("tool_use_id")] = _text(b.get("content"))
    msgs = {}
    for e in entries:
        for s in _strings(e):
            for aid, body in AGENT_MSG.findall(s):
                msgs.setdefault(aid, {}).setdefault(hashlib.sha1(body.encode("utf-8")).hexdigest(), body)
    calls, seen = [], set()
    for b in _blocks(entries):
        if b.get("type") != "tool_use" or b.get("name") != "Agent" or b.get("id") in seen:
            continue
        seen.add(b.get("id"))
        inp = b.get("input") or {}
        body = bodies.get(b.get("id"), "")
        found = AGENT_ID.search(body)
        if found:
            aid = found.group(1)
            results = [((aid, sha), text) for sha, text in msgs.get(aid, {}).items()]
        else:
            results = [((b.get("id"), hashlib.sha1(body.encode("utf-8")).hexdigest()), body)] if body else []
        judged = []
        for key, text in results:
            m = JUDGE.search(text)
            judged.append((key, m.group(1) if m else None))
        task = TASK_NO.search(str(inp.get("description") or ""))
        calls.append({"type": str(inp.get("subagent_type") or ""), "prompt": str(inp.get("prompt") or ""),
                      "task": task.group(0) if task else None, "results": judged})
    return calls


def _groups(calls):
    order, groups = [], {}
    for c in calls:
        if not c["task"]:
            continue
        if c["task"] not in groups:
            order.append(c["task"])
            groups[c["task"]] = []
        groups[c["task"]].append(c)
    return order, groups


def _rework_loop(group):
    """R1: 반려가 있는 reviewer → reviewer가 아닌 호출 → reviewer 호출, 이 순서가 있는가."""
    state = 0
    for c in group:
        is_rev = c["type"] == "reviewer"
        if state == 0 and is_rev and any(v == "반려" for _, v in c["results"]):
            state = 1
        elif state == 1 and not is_rev:
            state = 2
        elif state == 2 and is_rev:
            return True
    return False


def _complex_hits(group):
    """C1~C4 중 충족한 것."""
    rejects = {k for c in group if c["type"] == "reviewer" for k, v in c["results"] if v == "반려"}
    types = {c["type"] for c in group if c["type"] and c["type"] != "reviewer"}
    hits = []
    if len(rejects) >= 2:
        hits.append("C1")
    if len(types) >= 3:
        hits.append("C2")
    if any("사용자 적용" in c["prompt"] or "사용자가 적용" in c["prompt"] for c in group):
        hits.append("C3")
    if len(group) >= 8:
        hits.append("C4")
    return hits


def skill_candidates(transcript):
    """메인 Stop: 반복(R1)·복잡(C) 후보를 docs/skill-candidates.md에 한 줄씩 덧붙인다. 차단하지 않고, 같은 서명은 한 번만 쓴다."""
    doc = ROOT / "docs" / "skill-candidates.md"
    if not doc.parent.is_dir():
        return
    order, groups = _groups(_agent_calls(_all_entries(transcript)))
    session = Path(transcript).stem[:8]
    loops = [t for t in order if _rework_loop(groups[t])]
    rows = []
    if len(loops) >= 2:
        rows.append(("반복", "반복:재작업순환", f"R1: {len(loops)}건: {', '.join(loops[:5])}"))
    for t in order:
        hits = _complex_hits(groups[t])
        if len(hits) >= 2:
            rows.append(("복잡", f"복잡:{session}:{t}", f"C: {t} {'·'.join(hits)}"))
    text = doc.read_text(encoding="utf-8") if doc.exists() else CAND_HEAD
    today = datetime.now(KST).strftime("%Y-%m-%d")
    new = [f"| {today} | {reason} | {sig} | {basis} | 미정 | 제안 |\n"
           for reason, sig, basis in rows if f"| {sig} |" not in text]
    if new:
        if not text.endswith("\n"):
            text += "\n"
        doc.write_text(text + "".join(new), encoding="utf-8")


def subagent_reasons(event):
    """담당 에이전트가 끝날 때: 범위 밖 변경, 산출물 유무, (구현이면) 기록."""
    agent = event.get("agent_type")
    if agent not in config()["write_rules"] or agent == MAIN or not event.get("agent_transcript_path"):
        return []
    entries = _all_entries(event["agent_transcript_path"])
    paths, errors = scan(entries)
    stamps = [e.get("timestamp") for e in entries if e.get("timestamp")]
    if stamps:
        start = datetime.fromisoformat(min(stamps).replace("Z", "+00:00")).timestamp()
        extra = changed_since(start) - paths
        if extra:
            print(f"check_records: 담당 transcript에 없는 변경: {', '.join(sorted(extra)[:5])}. "
                  "담당이 바꾼 것인지 git status로 확인한다", file=sys.stderr)
    reasons = []
    outside = sorted(p for p in paths if not allowed(agent, ROOT / p))
    if outside:
        reasons.append(f"{agent}가 범위 밖 파일을 바꿨다({', '.join(outside[:5])}). 되돌리고, 필요했던 이유를 보고에 적는다")
    if agent in ("planner", "designer") and not paths:
        reasons.append(f"{agent} 산출물 파일이 없다. 쓰지 않아도 되는 이유가 있으면 보고에 한 줄 적는다")
    reasons += skill_reasons(agent, entries) + tool_reasons(agent, entries)
    if agent == "implementer":
        reasons += record_reasons(paths, errors)
    return reasons


def main():
    event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    if not active():
        return
    if event.get("hook_event_name") != "SubagentStop" and event.get("transcript_path"):
        try:
            skill_candidates(event["transcript_path"])  # 차단하지 않는다. stop_hook_active와 관계없이 기록한다
        except Exception as e:
            print(f"check_records: 후보 기록 {type(e).__name__}", file=sys.stderr)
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
