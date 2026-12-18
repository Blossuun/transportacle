"""화면용 도착 시각: 최근 실시간 실측 소요(L, 결정 0036, troubleshooting #144).

- 재료: 배치 live_label이 날마다 쓰는 gold/live_label/service_date=D/eta_obs.parquet
  (편마다 목표 순번 앞 관측 하나당 한 행: 노선, stationSeq, 관측 시각(KST 분), 목표를 처음 본 시각까지 걸린 분).
- 조회: 오늘 전 DAYS일 중 같은 요일 종류(평일/쉬는 날)·같은 노선·같은 stationSeq·관측 시각 ±WINDOW분 행의 분 중앙값.
  12-10~16 실시간 대조에서 평균 오차 4.8분(현재 ETA 표 6.6분), 기점 대기 차량 3.2분(10.6분). 근거 docs/findings.md 12-16.
- 확률 모델의 lead_min에는 쓰지 않는다(학습·서빙 특징 일치, 결정 0036). 화면의 도착 시각만 바꾼다.
"""
import io
import logging
from bisect import bisect_left, bisect_right
from datetime import timedelta

import numpy as np

DAYS = 14
WINDOW = 10  # 분
COLUMNS = ["route_id", "veh", "trip_no", "station_seq", "tod_min", "minutes"]
log = logging.getLogger("eta-recent")


def obs_rows(route, veh, trip_no, obs, first, key_seq, gaps_ms):
    """편 하나의 관측(Obs 목록)과 목표 첫 관측 -> eta_obs 행. 목표 앞 순번·목표보다 이른 관측만.
    관측과 목표 사이에 수집 공백(gaps_ms: (앞, 뒤) 폴링 ms)이 있으면 그 관측은 뺀다(도착 시각이 늦게 잡힌다)."""
    if first is None:
        return []
    f_ms = int(first.t.timestamp() * 1000)
    out = []
    for o in obs:
        if o.seq >= key_seq or o.t >= first.t:
            continue
        o_ms = int(o.t.timestamp() * 1000)
        if any(a >= o_ms and b <= f_ms for a, b in gaps_ms):
            continue
        out.append({"route_id": route, "veh": veh, "trip_no": trip_no, "station_seq": o.seq,
                    "tod_min": o.t.hour * 60 + o.t.minute, "minutes": (first.t - o.t).total_seconds() / 60})
    return out


class RecentEta:
    """(노선, stationSeq, 요일 종류) -> 시각순 (tod, 분) 배열. offday(date) -> bool."""

    def __init__(self, frames, offday):
        self.days = []
        groups = {}
        for d, df in frames:
            self.days.append(d.isoformat())
            typ = "off" if offday(d) else "wk"
            for r, s, t, m in zip(df.route_id, df.station_seq, df.tod_min, df.minutes, strict=True):
                groups.setdefault((int(r), int(s), typ), []).append((int(t), float(m)))
        self.tab = {}
        for k, v in groups.items():
            v.sort()
            self.tab[k] = (np.array([t for t, _ in v]), np.array([m for _, m in v]))
        self.offday = offday

    def lookup(self, route, seq, when):
        """when: KST datetime. 없으면 None."""
        if route is None or seq is None:
            return None
        k = (int(route), int(seq), "off" if self.offday(when.date()) else "wk")
        if k not in self.tab:
            return None
        tod, mins = self.tab[k]
        m = when.hour * 60 + when.minute
        lo, hi = bisect_left(tod, m - WINDOW), bisect_right(tod, m + WINDOW)
        return float(np.median(mins[lo:hi])) if hi > lo else None


def load(fetch, today, offday, routes=None, days=DAYS):
    """fetch(경로) -> 바이트 또는 None(gold 아래 경로). 오늘 전 days일. routes: 남길 노선(서빙 VM 메모리, 기본 전부).
    오류면 None(화면은 ETA 표로 돌아간다)."""
    import pyarrow.parquet as pq
    frames = []
    try:
        for k in range(days, 0, -1):
            d = today - timedelta(days=k)
            raw = fetch(f"live_label/service_date={d.isoformat()}/eta_obs.parquet")
            if raw is not None:
                df = pq.read_table(io.BytesIO(raw), columns=COLUMNS).to_pandas()
                frames.append((d, df if routes is None else df[df.route_id.isin(routes)]))
    except Exception as e:  # noqa: BLE001 — 화면용 보조값 때문에 실시간을 멈추지 않는다
        log.warning("eta_recent load failed: %s", e)
        return None
    return RecentEta(frames, offday)
