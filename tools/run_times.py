"""logs/runs/*.jsonl(pipeline/runlog.py)로 docs/run-times.md의 자동 표를 다시 만든다.

    uv run tools/run_times.py

표는 문서의 <!-- auto:start --> ~ <!-- auto:end --> 사이만 바꾼다. 그 밖의 손으로 적은 기록은 그대로 둔다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs/run-times.md"
START, END = "<!-- auto:start -->", "<!-- auto:end -->"


def runs():
    started = {}
    for f in sorted((ROOT / "logs/runs").glob("*.jsonl")):
        for line in f.open(encoding="utf-8"):
            r = json.loads(line)
            key = (r["pid"], r["job"])
            if r["event"] == "started":
                started[key] = r
            elif key in started:
                yield started.pop(key), r
    for s in started.values():  # 끝 줄이 없으면 실행 중이거나 강제 종료
        yield s, None


def fmt_seconds(s):
    return f"{s}초" if s < 120 else f"{s // 60}분 {s % 60}초"


def table():
    rows = ["| 시작 | 작업 | 인자 | 결과 | 시간 | 최대 메모리 | 커밋 |", "|---|---|---|---|---|---|---|"]
    for s, e in sorted(runs(), key=lambda x: x[0]["at"], reverse=True):
        result = e["event"] if e else "끝 기록 없음"
        if e and e.get("error"):
            result += f" ({e['error'][:60]})"
        seconds = fmt_seconds(e["seconds"]) if e else "-"
        mem = f"{e['peak_mb'] / 1024:.1f}GB" if e and e.get("peak_mb") else "-"
        rows.append(f"| {s['at'][5:16].replace('T', ' ')} | {s['job']} | `{' '.join(s.get('argv') or []) or '-'}` | {result} | {seconds} | {mem} | {s.get('commit') or '-'} |")
    return "\n".join(rows)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    text = DOC.read_text(encoding="utf-8")
    block = f"{START}\n{table()}\n{END}"
    if START in text:
        head, rest = text.split(START, 1)
        text = head + block + rest.split(END, 1)[1]
    else:
        marker = "\n| 날짜 | 작업 |"
        text = text.replace(marker, f"\n## 자동 기록 (`logs/runs`)\n\n{block}\n\n## 손으로 적은 기록 (12-05 19:27 이전)\n{marker}", 1)
    DOC.write_text(text, encoding="utf-8")
    print("갱신:", DOC.relative_to(ROOT))


if __name__ == "__main__":
    main()
