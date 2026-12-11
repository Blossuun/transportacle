"""날짜 참조 표 silver `calendar_day`를 만든다 (docs/decisions/0005-data-model.md의 참조 표).

    uv run pipeline/calendar_day.py

입력(없으면 해당 열은 비운다):
- data/lake/raw/kasi/holidays/*.json: 공휴일
- data/lake/raw/web/university_calendar.jsonl: 대학 학사일정. 열에는 기준 대학(아주대)만 쓴다
- data/lake/raw/web/event_calendar.jsonl: 교통 사건
출력: data/lake/silver/calendar_day/data.parquet (날짜 1행)

열을 고른 근거는 docs/findings.md "경험담·사건이 데이터와 맞나", "지금 변수로 3103 만석을 설명할 수 있나".
"""
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "lake" / "raw"
OUT = ROOT / "data" / "lake" / "silver" / "calendar_day" / "data.parquet"
START, END = date(2023, 12, 1), date(2027, 12, 31)
UNIV_REF = "아주"  # 수원. 2023~2026 학사일정을 공식 페이지에서 모두 확인한 학교
LONG_BREAK = 3  # 쉬는 날이 이만큼 이어지면 '연휴'로 본다

# 사건 종류 → 열 이름. 철회·보류·예고는 운행에 영향이 없었으므로 넣지 않고 따로 표시한다.
EVENT_GROUPS = {
    "bus_strike": "ev_bus_strike", "rail_strike": "ev_rail_disruption", "rail_work_to_rule": "ev_rail_disruption",
    "subway_strike": "ev_subway_disruption", "subway_work_to_rule": "ev_subway_disruption",
    "protest_subway": "ev_subway_disruption", "snow": "ev_snow", "csat": "ev_csat",
    "highway_accident": "ev_highway", "event_traffic_control": "ev_traffic_control",
}
NOT_IN_EFFECT = ("철회", "보류", "유보", "예고")


def days(a, b):
    d = a
    while d <= b:
        yield d
        d += timedelta(days=1)


def parse(text):
    """'2026-01-13'만 날짜로 본다. '2026-06'처럼 날짜가 불분명하면 None."""
    try:
        return date.fromisoformat(text) if text and len(text) == 10 else None
    except ValueError:
        return None


def load_holidays():
    names = {}
    for path in sorted((RAW / "kasi" / "holidays").glob("*.json")):
        for item in json.loads(path.read_text(encoding="utf-8")):
            if item.get("isHoliday") == "Y":
                d = date.fromisoformat(str(item["locdate"])[:4] + "-" + str(item["locdate"])[4:6] + "-" + str(item["locdate"])[6:])
                names[d] = "/".join(filter(None, [names.get(d), item["dateName"]]))
    return names


def load_jsonl(path):
    return [json.loads(line) for line in path.open(encoding="utf-8")] if path.exists() else []


def university_columns(rows):
    """기준 대학(UNIV_REF)의 학사일정으로 날짜마다 학기 상태와 개강 후 주차를 정한다.

    기준 대학만 2023~2026 전 학기를 공식 페이지에서 확인했다. 다른 대학은 일부 학기만 확인돼 비율을 내면
    빠진 학기 때문에 값이 왜곡된다. 확인된 범위에서 개강은 대학 간 0~1일, 종강은 최대 8일 차이(findings).
    """
    status, week = {}, {}
    items = [(r["item"], parse(r["start"]), parse(r["end"]) or parse(r["start"])) for r in rows if r["univ"] == UNIV_REF]
    starts = sorted(s for item, s, _ in items if item == "개강")
    ends = sorted(e for item, _, e in items if item == "종강")
    for s in starts:
        e = next((x for x in ends if x >= s), None)
        if e and (e - s).days < 200:
            for d in days(s, e):
                status[d], week[d] = "학기", (d - s).days // 7 + 1
    for item, s, e in items:
        if item in ("중간고사", "기말고사", "계절학기"):
            for d in days(s, e):
                status[d] = item
    return status, week


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    holidays = load_holidays()
    events = load_jsonl(RAW / "web" / "event_calendar.jsonl")
    univ, univ_week = university_columns(load_jsonl(RAW / "web" / "university_calendar.jsonl"))

    all_days = list(days(START - timedelta(days=15), END + timedelta(days=15)))
    # 근로자의날은 법정공휴일이 아닌 해에도 2025년 아침 승차가 53% 줄었다(findings). 쉬는 날 묶음 계산에는 쉬는 날로 본다.
    off = {d: d.weekday() >= 5 or d in holidays or (d.month == 5 and d.day == 1) for d in all_days}
    # 쉬는 날 묶음의 길이
    run_len, i = {}, 0
    while i < len(all_days):
        j = i
        while j < len(all_days) and off[all_days[j]]:
            j += 1
        for d in all_days[i:j]:
            run_len[d] = j - i
        i = max(j, i + 1)
    long_break_days = [d for d in all_days if off[d] and run_len[d] >= LONG_BREAK]

    ev_cols = sorted(set(EVENT_GROUPS.values()))
    ev_by_day = defaultdict(set)
    ev_cancelled = defaultdict(set)
    for e in events:
        s = parse(e["start"])
        if not s:
            continue
        t = parse(e["end"]) or s
        col = EVENT_GROUPS.get(e["kind"])
        if any(w in e["status"] for w in NOT_IN_EFFECT):
            for d in days(s, t):
                ev_cancelled[d].add(e["kind"])
        elif col:
            for d in days(s, t):
                ev_by_day[d].add(col)
        else:  # 정책·노선·요금·증편은 시행일 하루만 표시
            ev_by_day[s].add("ev_policy_change")
    ev_cols.append("ev_policy_change")

    rows = []
    for d in days(START, END):
        prev_off = off[d - timedelta(days=1)]
        next_off = off[d + timedelta(days=1)]
        after = [(d - x).days for x in long_break_days if x < d and not off[d] and (d - x).days <= 7]
        before = [(x - d).days for x in long_break_days if x > d and not off[d] and (x - d).days <= 7]
        row = {
            "date": d, "dow": d.isoweekday(), "is_weekend": d.weekday() >= 5,
            "is_holiday": d in holidays, "holiday_name": holidays.get(d), "is_offday": d.weekday() >= 5 or d in holidays,
            "offday_run_len": run_len[d] if off[d] else 0,
            "is_bridge": not off[d] and prev_off and next_off,
            "days_after_long_break": min(after) if after else None,
            "days_before_long_break": min(before) if before else None,
            "is_labor_day": d.month == 5 and d.day == 1,
            "is_year_end": d.month == 12 and d.day >= 24,
            "univ_state": univ.get(d, "방학") if univ else None,
            "univ_week": univ_week.get(d),
            "events_cancelled": ",".join(sorted(ev_cancelled[d])) or None,
        }
        for c in ev_cols:
            row[c] = c in ev_by_day[d]
        rows.append(row)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), OUT)
    print(f"저장: {OUT.relative_to(ROOT)} ({len(rows)}일, 학사 {len(univ)}일, 사건 {len(events)}건)")


if __name__ == "__main__":
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("calendar_day"):
        main()
