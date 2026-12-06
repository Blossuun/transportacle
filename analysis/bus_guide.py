"""3103번 판교→안산 첫 사용판: 편별 도착 시각과 탈 수 있었던 비율을 docs/3103-guide.md로 만든다."""
import csv
import json
import statistics
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY = ROOT / "data" / "gg_seat_history"
GUIDE = ROOT / "docs" / "3103-guide.md"
STATIONS = {"204000199": 30, "204000060": 31, "206000542": 32, "206000543": 33, "206000544": 34}
NAMES = {31: "제2테크노밸리", 32: "삼평교", 33: "금토천교", 34: "화랑공원남편"}
MIN_SEATS = 2
SLOT_WINDOW = 15 * 60
TRAIN_END = "20260831"


def seconds(text):
    parts = text.strip().split(":")
    if len(parts) != 3 or not parts[0].isdigit():
        return None
    return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2])


def clock(value):
    minutes = round(value / 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def percentile(values, ratio):
    values = sorted(values)
    return values[min(int(len(values) * ratio), len(values) - 1)]


def load_workdays():
    rows = json.loads((ROOT / "data" / "calendar" / "holidays.json").read_text(encoding="utf-8"))
    holidays = {str(r["locdate"]) for r in rows if r["isHoliday"] == "Y"}
    return lambda day: datetime.strptime(day, "%Y%m%d").weekday() < 5 and day not in holidays


def load_trips(is_workday):
    """날짜별로 종점 출발 순서대로 정렬한 편. 차량번호와 사원ID는 읽지 않는다."""
    days = defaultdict(list)
    for path in sorted((HISTORY / "operation_3103").glob("*.csv")):
        day = path.stem.split("_")[-2]
        if not is_workday(day):
            continue
        with open(path, encoding="cp949", newline="") as f:
            rows = list(csv.reader(f))
        trips = [defaultdict(dict) for _ in range(len(rows[0]) - 4)]
        for row in rows[10:]:
            if len(row) < 5 or row[1] not in STATIONS:
                continue
            for trip, text in zip(trips, row[4:], strict=False):
                value = seconds(text)
                if value is not None:
                    trip[STATIONS[row[1]]].setdefault(row[2], value)
        days[day] = trips
    return estimate_departures(days)


def estimate_departures(days):
    """회차점 출발 칸이 비어도 편을 버리지 않고, 다음 정류장 도착 시각으로 출발을 추정한다."""
    gaps = {s: [] for s in NAMES}
    for trips in days.values():
        for trip in trips:
            if "출발" in trip.get(30, {}):
                for s in NAMES:
                    if "도착" in trip.get(s, {}):
                        gaps[s].append(trip[s]["도착"] - trip[30]["출발"])
    usual_gap = {s: statistics.median(v) for s, v in gaps.items()}
    result = defaultdict(list)
    for day, trips in days.items():
        for trip in trips:
            departure, known = trip.get(30, {}).get("출발"), True
            if departure is None:
                known = False
                nearest = next((s for s in NAMES if "도착" in trip.get(s, {})), None)
                if nearest is None:
                    continue
                departure = trip[nearest]["도착"] - usual_gap[nearest]
            result[day].append({"stops": trip, "departure": departure, "known": known})
        result[day].sort(key=lambda t: t["departure"])
    return result


def load_seats():
    seats = defaultdict(list)
    with open(HISTORY / "3103.csv", encoding="utf-8") as f:
        next(f)
        for line in f:
            day, _, _, order, vehicle, tag, left = line.strip().split("|")
            if 30 <= int(order) <= 34:
                at = int(tag[:2]) * 3600 + int(tag[2:4]) * 60 + int(tag[4:6])
                seats[day].append((int(order), at, vehicle, int(left)))
    return seats


def seats_by_stop(trip, records):
    """카드태그 기록을 시각으로 맞춰 정류장별 '탄 뒤 빈자리'를 찾는다."""
    found = defaultdict(list)
    for order, at, vehicle, left in records:
        passed = trip.get(order, {}).get("도착", trip.get(order, {}).get("출발"))
        if passed is not None and -120 <= at - passed <= 300:
            found[vehicle].append((order, left))
    if not found:
        return None
    best = max(found.values(), key=len)
    return dict(best)


def boardable(left_by_stop, stop, minimum=MIN_SEATS):
    """직전 정류장까지의 마지막 빈자리가 기준 이상이면 탈 수 있었다고 본다."""
    before = [order for order in left_by_stop if order < stop]
    if not before:
        return True
    return left_by_stop[max(before)] >= minimum


def assign_slots(days):
    """출발 시각이 모두 있는 날로 편별 평소 출발 시각을 정하고, 모든 날을 가장 가까운 편에 배정한다."""
    usual = Counter(len(v) for v in days.values()).most_common(1)[0][0]
    complete = [v for v in days.values() if len(v) == usual and all(t["known"] for t in v)]
    centers = [statistics.median(v[i]["departure"] for v in complete) for i in range(usual)]
    for trips in days.values():
        pairs = sorted(
            (abs(t["departure"] - c), i, j) for i, c in enumerate(centers) for j, t in enumerate(trips)
        )
        used_slots, used_trips = set(), set()
        for distance, i, j in pairs:
            if distance <= SLOT_WINDOW and i not in used_slots and j not in used_trips:
                trips[j]["slot"] = i
                used_slots.add(i)
                used_trips.add(j)
    return usual


def collect():
    is_workday = load_workdays()
    days, seats = load_trips(is_workday), load_seats()
    usual = assign_slots(days)
    slots = defaultdict(list)
    unmatched = unassigned = 0
    for day, trips in days.items():
        for trip in trips:
            if "slot" not in trip:
                unassigned += 1
                continue
            stops = trip["stops"]
            left = seats_by_stop(stops, seats[day])
            unmatched += left is None
            slots[trip["slot"]].append({
                "day": day,
                "departure": trip["departure"],
                "arrivals": {s: stops[s]["도착"] for s in NAMES if "도착" in stops.get(s, {})},
                "left": left,
                "ok": None if left is None else {s: boardable(left, s) for s in NAMES},
            })
    return days, usual, slots, unmatched, unassigned


def rate(rows, stop):
    values = [r["ok"][stop] for r in rows if r["ok"] is not None]
    return (sum(values) / len(values), len(values)) if values else (None, 0)


def percent(value):
    if value is None:
        return "-"
    return "99%" if 0.99 <= value < 1 else f"{value:.0%}"


def main():
    days, usual, slots, unmatched, unassigned = collect()
    total = sum(len(rows) for rows in slots.values())
    print(f"평일 {len(days)}일, 하루 {usual}편 기준, 배정한 편 {total}, 배정 못 한 편 {unassigned}, "
          f"빈자리와 연결 못 한 편 {unmatched}")

    print("\n검증: 1~8월 비율 → 9~10월 실제 (화랑공원남편)")
    errors = []
    for index in sorted(slots):
        train = rate([r for r in slots[index] if r["day"] <= TRAIN_END], 34)
        test = rate([r for r in slots[index] if r["day"] > TRAIN_END], 34)
        errors.append(abs(train[0] - test[0]))
        if train[0] < 0.99 or test[0] < 0.99:
            print(f"  {clock(statistics.median(r['departure'] for r in slots[index]))} "
                  f"{percent(train[0])} (n={train[1]}) → {percent(test[0])} (n={test[1]})")
    print(f"  전체 편 평균 차이 {statistics.mean(errors):.1%}, 최대 {max(errors):.1%}")

    lines = [
        "# 3103번 판교→안산 안내 (첫 사용판)",
        "",
        f"2026년 1~10월 평일(공휴일 제외) {len(days)}일의 기록입니다. 하루 {usual}편을 기준으로 묶었습니다. "
        "`analysis/bus_guide.py`로 다시 만듭니다.",
        "",
        "> **11월 말부터 평일 20회로 늘어난 것으로 보여 지금 시각표와 다를 수 있습니다.** "
        "준법투쟁·파업·날씨는 반영하지 않았습니다.",
        "",
        "- **도착**: 평소 도착 시각(중앙값)과, 열 번 중 여덟 번이 들어오는 범위",
        f"- **탈 수 있었던 비율**: 직전 정류장을 지난 뒤 빈자리가 {MIN_SEATS}석 이상이던 비율. "
        "실제 탑승 성공률이 아니며 줄 길이는 모릅니다.",
        f"- **{MIN_SEATS}석 기준**: 금토천교 뒤 1석 이하인 편은 화랑공원남편에서 탄 기록이 거의 없어 정한 값입니다. "
        "다른 정류장에는 추정으로 적용했습니다.",
        "",
        "## 정류장별 탈 수 있었던 비율",
        "",
        "| 종점 출발 | " + " | ".join(NAMES.values()) + " |",
        "|---|" + "---|" * len(NAMES),
    ]
    for index in sorted(slots):
        rows = slots[index]
        cells = [percent(rate(rows, s)[0]) for s in NAMES]
        cells = [f"**{c}**" if c != "-" and int(c[:-1]) < 95 else c for c in cells]
        lines.append(f"| {clock(statistics.median(r['departure'] for r in rows))} | " + " | ".join(cells) + " |")

    lines += ["", "## 도착 시각", "", "| 종점 출발 | " + " | ".join(NAMES.values()) + " |",
              "|---|" + "---|" * len(NAMES)]
    for index in sorted(slots):
        rows, cells = slots[index], []
        for s in NAMES:
            values = [r["arrivals"][s] for r in rows if s in r["arrivals"]]
            cells.append(f"{clock(statistics.median(values))} "
                         f"({clock(percentile(values, 0.1))}~{clock(percentile(values, 0.9))})")
        lines.append(f"| {clock(statistics.median(r['departure'] for r in rows))} | " + " | ".join(cells) + " |")

    lines += ["", "## 화랑공원남편 요일별 탈 수 있었던 비율 (95% 미만이 있는 편)", "",
              "| 종점 출발 | 월 | 화 | 수 | 목 | 금 |", "|---|---|---|---|---|---|"]
    for index in sorted(slots):
        rows = slots[index]
        by_day = [rate([r for r in rows if datetime.strptime(r["day"], "%Y%m%d").weekday() == w], 34)
                  for w in range(5)]
        if any(v is not None and v < 0.95 for v, _ in by_day):
            cells = [f"{percent(v)} ({n}일)" for v, n in by_day]
            lines.append(f"| {clock(statistics.median(r['departure'] for r in rows))} | " + " | ".join(cells) + " |")
    worst = min(slots, key=lambda i: rate(slots[i], 34)[0])
    rows = [r for r in slots[worst] if r["left"] is not None]
    name = clock(statistics.median(r["departure"] for r in slots[worst]))
    levels = [(m, sum(boardable(r["left"], 34, m) for r in rows) / len(rows)) for m in (1, 2, 3)]
    months = {}
    for month in sorted({r["day"][4:6] for r in rows}):
        months[int(month)] = rate([r for r in rows if r["day"][4:6] == month], 34)
    lines += [
        "", f"## {name}편은 얼마나 믿을 수 있나 (화랑공원남편)", "",
        "- **기준에 따라 크게 달라집니다**: " + ", ".join(f"{m}석 이상 {percent(v)}" for m, v in levels),
        "- **달마다 출렁입니다**: " + ", ".join(f"{m}월 {percent(v)}({n}일)" for m, (v, n) in months.items()),
        "- **요일 차이는 참고만 하세요**: 요일마다 약 40일뿐이고, 가장 낮은 요일을 나중에 골라 본 것입니다.",
    ]
    lines += ["", "출처: 경기도, 경기데이터드림 「경기도 좌석형 시내버스의 정류소별 운행 시간 및 잔여 좌석 이력」", ""]
    GUIDE.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"\n저장: {GUIDE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
