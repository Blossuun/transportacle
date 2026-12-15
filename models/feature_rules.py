"""학습(features.py)과 실시간 서빙(serve_predict.py)이 같이 쓰는 특징 규칙 (결정 0005, 설계 0002 5-3a-2).

- SQL 식(문자열)은 학습 window 표 계산에 쓴다. 같은 규칙의 파이썬 함수는 서빙에서 쓴다.
- 값을 바꾸면 학습 표와 서빙 특징이 함께 바뀐다. 바꾼 뒤에는 features.py 재생성과 serving_parity 비교를 다시 한다.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEATHER = ROOT / "data/lake/raw/kma/asos_hourly/stn=119"  # 수원 폴더(연도별 파일 2023~2027), 학습과 서빙이 같은 파일
SILVER_VISITS = (ROOT / "data/lake/silver/stop_visit/*/*.parquet").as_posix()
ROUTE_ID = 216000107  # 3103
TARGET_STOP_ID = 206000544  # 화랑공원남편
TARGET_STOP_INDEX = 25  # silver에서 확인(stop_id당 stop_index 하나, 5-3a-2)
KST = timezone(timedelta(hours=9))
SMOOTH = 10  # 기준선 검증에서 고른 축소 강도(결정 0006)
CANDIDATE = 0.005
TE_KEYS = {"te_l0": "route_id, stop_id", "te_b0": "route_id, stop_id, slot",
           "te_b1": "route_id, stop_id, slot, dtype", "te_stop": "stop_id, slot"}

# ---- SQL 식 (features.py build_base에서 쓴다). 별칭은 호출하는 쪽이 정한다 ----
def slot_sql(ts):
    """10분 칸 'HH:MM' (KST). ts는 UTC 시각 식."""
    return f"strftime(time_bucket(INTERVAL 10 MINUTE, {ts} + INTERVAL 9 HOUR), '%H:%M')"


def start_min_sql(ts):
    """편 출발의 KST 분(0~1439)."""
    return f"hour({ts} + INTERVAL 9 HOUR) * 60 + minute({ts} + INTERVAL 9 HOUR)"


def weather_key_sql(ts):
    """날씨 조회 키: 시각의 정시 KST 문자열 'YYYY-MM-DD HH:MM'."""
    return f"strftime(time_bucket(INTERVAL 1 HOUR, {ts} + INTERVAL 9 HOUR), '%Y-%m-%d %H:%M')"


DTYPE_SQL = ("CASE WHEN c.is_offday AND c.dow = 6 AND NOT c.is_holiday THEN 'sat' WHEN c.is_offday THEN 'sun_holiday' "
             "WHEN c.dow = 1 THEN 'mon' WHEN c.dow = 5 THEN 'fri' ELSE 'tue_thu' END")
EV_TRANSIT_SQL = "c.ev_bus_strike OR c.ev_subway_disruption OR c.ev_rail_disruption"
RAIN_SQL = "coalesce(wx.rn, 0)"  # 행이 없으면 0
TEMP_SQL = "wx.ta"  # 행이 없거나 결측이면 NULL
SNOW_SQL = "coalesce(wx.snow, 0)"
BREAK_DEFAULT = 99  # days_before/after_break 결측


def te_sql(pos, n, g):
    """(양성 + SMOOTH·g) / (관측 + SMOOTH). 키가 없으면 pos, n을 0으로 넣으면 g가 된다."""
    return f"({pos} + {SMOOTH} * {g}) / ({n} + {SMOOTH})"


# ---- 파이썬 함수 (서빙에서 쓴다) ----
def slot_of(dt_kst):
    """KST aware datetime -> 10분 칸 'HH:MM'."""
    return dt_kst.replace(minute=dt_kst.minute // 10 * 10, second=0, microsecond=0).strftime("%H:%M")


def start_min_of(dt_kst):
    return dt_kst.hour * 60 + dt_kst.minute


def dtype_of(is_offday, dow, is_holiday):
    """dow: calendar_day.dow(ISO 요일, 1=월 … 6=토, 7=일). 서빙은 datetime.isoweekday()를 넣는다."""
    if is_offday and dow == 6 and not is_holiday:
        return "sat"
    if is_offday:
        return "sun_holiday"
    if dow == 1:
        return "mon"
    if dow == 5:
        return "fri"
    return "tue_thu"


def weather_hour_key(dt_kst):
    return dt_kst.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M")


def load_weather():
    """날씨 행 목록 (tm, rn, ta, dsnw). 학습 build_base와 서빙이 같은 변환을 쓴다(rn·dsnw 결측은 0, ta 결측은 None)."""
    rows = [r for f in sorted(WEATHER.glob("*.json")) for r in json.loads(f.read_text(encoding="utf-8"))["rows"]]
    return [(r["tm"], float(r["rn"] or 0), float(r["ta"]) if r["ta"] else None, float(r["dsnw"] or 0)) for r in rows]


def parse_kma(body):
    """기상청 API허브 kma_sfctm3 고정폭 응답 -> 날씨 행 (tm, rn, ta, dsnw). load_weather와 같은 변환(F011, 결정 0033).
    열: TA 11, RN 15, SD_TOT 21(학습 ASOS rn·ta·dsnw와 같은 값, findings 12-13). 결측 -9.0·-99.0: 강수·적설은 0, 기온은 None
    (실제 -9.0℃도 결측으로 본다, 드묾)."""
    rows = []
    for line in (body or "").splitlines():
        f = line.split()
        if not f or line.startswith("#") or len(f) < 22 or not f[0].isdigit():
            continue
        tm, rn, ta, sd = f[0], float(f[15]), float(f[11]), float(f[21])
        key = f"{tm[:4]}-{tm[4:6]}-{tm[6:8]} {tm[8:10]}:{tm[10:12]}"
        rows.append((key, 0.0 if rn < 0 else rn, None if ta in (-9.0, -99.0) else ta, 0.0 if sd < 0 else sd))
    return rows


def live_weather(lines):
    """원본 줄 중 api=kma_asos(200) -> {시각 키: [(받은 시각, (rn, ta, dsnw)), ...] 받은 순}. 서빙·배치가 같은 함수로
    '그 시각까지 받은 날씨'만 쓴다(결정 0033)."""
    seen = {}
    for line in lines:
        if '"kma_asos"' not in line:
            continue
        try:
            r = json.loads(line)
            got = datetime.fromisoformat(r["requested_at"])
        except (ValueError, KeyError, TypeError):
            continue
        if r.get("api") != "kma_asos" or r.get("status") != 200:
            continue
        for tm, rn, ta, sd in parse_kma(r.get("body")):
            seen.setdefault(tm, []).append((got, (rn, ta, sd)))
    for v in seen.values():
        v.sort(key=lambda x: x[0])
    return seen


def weather_as_of(seen, t):
    """수신 시각 t에 쓸 날씨: t의 정시 관측, 아직 안 올라왔으면 한 시간 전 관측(공개 지연 1~34분, 결정 0033).
    둘 다 t까지 받은 적 없으면 None(결측 규칙). 반환: (시각 키, (rn, ta, dsnw)) 또는 None."""
    hour = t.replace(minute=0, second=0, microsecond=0)
    for h in (hour, hour - timedelta(hours=1)):
        key = h.strftime("%Y-%m-%d %H:%M")
        got = [v for at, v in seen.get(key, []) if at <= t]
        if got:
            return key, got[-1]
    return None


def te_value(pos, n, g):
    """키가 없으면 pos = n = 0이므로 g."""
    return (pos + SMOOTH * g) / (n + SMOOTH)


def stop_index_of(con):
    """(노선, stop_id) -> stop_index 표. stop_id마다 값이 하나여야 한다(아니면 예외)."""
    rows = con.execute(f"""SELECT route_id, stop_id, min(stop_index), max(stop_index)
                           FROM read_parquet('{SILVER_VISITS}') WHERE route_id = {ROUTE_ID} GROUP BY ALL""").fetchall()
    bad = [r for r in rows if r[2] != r[3]]
    if bad:
        raise ValueError(f"stop_id마다 stop_index가 하나가 아님: {bad[:5]}")
    table = {(r[0], r[1]): r[2] for r in rows}
    if table.get((ROUTE_ID, TARGET_STOP_ID)) != TARGET_STOP_INDEX:
        raise ValueError("목표 정류장 stop_index가 25가 아님")
    return table


