"""차량별 위치 관측으로 편 시작, 정류장 통과, 사라짐·재등장 이벤트를 만든다.

Flink 잡(flink/jobs/trip_events.py)과 오프라인 재생(replay)이 같은 규칙을 쓰도록 Flink에 의존하지 않는다.
상태는 JSON으로 저장할 수 있는 dict다. 시각은 수집기의 요청 시각(밀리초)을 이벤트 시간으로 쓴다.
"""
import json
from datetime import datetime

ROUTE_ID = 216000107
LOST_AFTER_MS = 5 * 60 * 1000
MAX_POLL_GAP_MS = 2 * 60 * 1000  # 수집 간격 60초. 이보다 길면 수집 공백
MIN_POLL_GAP_MS = 30 * 1000  # 이보다 짧으면 간격 이상(중복 제거 뒤에도 남는 경우)
WATERMARK_DELAY_MS = 30 * 1000
NEW_TRIP_DROP = 2
FRONT_MAX_SEQ = 9  # 기본값(12-13 F006). 노선별 값은 stop_map.json routes[노선].front_max_seq(F027a, findings "다노선 편 시작 기준")
TICK = "__tick__"


def to_ms(iso):
    return int(datetime.fromisoformat(iso).timestamp() * 1000)


def _as_list(value):
    if not value:
        return []
    return value if isinstance(value, list) else [value]


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def target_of(record):
    """응답 줄의 대상: 위치는 routeId, 도착은 stationId(문자열). 다노선 수집(F026)에서 줄을 나누는 키."""
    params = record.get("params") or {}
    value = params.get("routeId") or params.get("stationId")
    return None if value is None else str(value)


def is_route_location(record, route_id=ROUTE_ID):
    """3103(또는 route_id) 노선의 위치 응답 줄인가. 다노선 원본에서 3103만 쓰는 곳은 이 함수로 거른다."""
    return isinstance(record, dict) and record.get("api") == "location" and target_of(record) == str(route_id)


def observations(record):
    """위치 API 원본 레코드 하나에서 차량별 관측을 뽑는다. 버스가 없어도 시간 진행용 tick을 하나 낸다."""
    if not is_route_location(record):
        return []
    event_ms = to_ms(record["requested_at"])
    result = [{"veh_id": TICK, "event_ms": event_ms}]
    try:
        body = json.loads(record["body"]) if record.get("body") else {}
    except ValueError:
        return result
    message = (body.get("response") or {}).get("msgBody") or {}
    for bus in _as_list(message.get("busLocationList")):
        veh_id, seq = _int(bus.get("vehId")), _int(bus.get("stationSeq"))
        if _int(bus.get("routeId")) != ROUTE_ID or veh_id is None or seq is None:
            continue
        result.append({
            "veh_id": str(veh_id),
            "event_ms": event_ms,
            "station_seq": seq,
            "station_id": _int(bus.get("stationId")),
            "remain_seat": _int(bus.get("remainSeatCnt")),
            "state_cd": _int(bus.get("stateCd")),
        })
    return result


def drop_duplicate_polls(lines):
    """원본 줄에서 같은 api·같은 대상(노선·정류장)·같은 요청 분(requested_at 앞 16자)의 두 번째 이후 줄을 뺀다(파생 표 전용, 원본 파일은 그대로).

    12-10 21:59 수집기 종료 직전 반복 호출(troubleshooting #73)처럼 본문이 달라도 분이 같으면 중복으로 본다.
    해석할 수 없는 줄은 그대로 남긴다(뒤 단계가 센다). 반환: (남긴 줄, {"중복 제거": api별 수, "간격 이상": api별 수}).
    간격 이상은 남긴 줄에서 같은 api·대상 연속 요청 간격이 MIN_POLL_GAP_MS 미만 또는 MAX_POLL_GAP_MS 초과인 수다.
    """
    kept, seen, dup, last, odd = [], set(), {}, {}, {}
    for line in lines:
        try:
            r = json.loads(line)
            api, at = r["api"], r["requested_at"]
            target = target_of(r)
        except (ValueError, TypeError, KeyError, AttributeError):
            kept.append(line)
            continue
        key = (api, target, at[:16])
        if key in seen:
            dup[api] = dup.get(api, 0) + 1
            continue
        seen.add(key)
        kept.append(line)
        ms = to_ms(at)
        if (api, target) in last and not MIN_POLL_GAP_MS <= ms - last[(api, target)] <= MAX_POLL_GAP_MS:
            odd[api] = odd.get(api, 0) + 1
        last[(api, target)] = ms
    return kept, {"중복 제거": dup, "간격 이상": odd}


def is_new_trip(prev_seq, seq):
    """같은 차량의 정류장 순번이 NEW_TRIP_DROP 이상 줄면 새 편이다. 편 분할 규칙은 이 함수 하나다."""
    return seq <= prev_seq - NEW_TRIP_DROP


def is_front_start(first_seq, front_max_seq=FRONT_MAX_SEQ):
    """편의 처음 관측 순번이 노선 앞부분(front_max_seq 이하)이면 편 시작을 인정한다. 회차점부터 보인 편은 시작 미확인이다."""
    return first_seq <= front_max_seq


def _event(kind, veh_id, event_ms, trip_no, seq, **extra):
    return {
        "event_id": f"{veh_id}:{kind}:{event_ms}:{seq}",
        "event_type": kind,
        "veh_id": veh_id,
        "event_ms": event_ms,
        "trip_no": trip_no,
        "station_seq": seq,
        **extra,
    }


def step(state, obs):
    """관측 하나를 반영한다. (새 상태, 이벤트 목록, 사라짐 확인 타이머 시각)을 돌려준다."""
    veh, now, seq = obs["veh_id"], obs["event_ms"], obs["station_seq"]
    events = []
    if state is None:
        state = {"trip_no": 1, "seq": seq}
        events.append(_event("trip_start", veh, now, 1, seq, station_id=obs["station_id"],
                             remain_seat=obs["remain_seat"], partial=seq > 1))
    else:
        gap = now - state["ms"]
        # 타이머보다 다음 관측이 먼저 처리돼도(기록 재생 등) 결과가 같도록 공백으로도 사라짐을 판정한다.
        if not state.get("lost") and gap >= LOST_AFTER_MS:
            state, lost = on_timer(state, veh, state["ms"] + LOST_AFTER_MS)
            events += lost
        if state.get("lost"):
            events.append(_event("reappeared", veh, now, state["trip_no"], seq,
                                 gap_ms=gap, previous_seq=state["seq"]))
        if is_new_trip(state["seq"], seq):
            events.append(_event("trip_end", veh, state["ms"], state["trip_no"], state["seq"]))
            state["trip_no"] += 1
            events.append(_event("trip_start", veh, now, state["trip_no"], seq, station_id=obs["station_id"],
                                 remain_seat=obs["remain_seat"], partial=seq > 1))
            state["seq"] = seq
        elif seq > state["seq"]:
            span = seq - state["seq"]
            for i, passed in enumerate(range(state["seq"] + 1, seq + 1), start=1):
                observed = passed == seq
                at = now if observed else state["ms"] + gap * i // span
                events.append(_event("stop_passed", veh, at, state["trip_no"], passed,
                                     station_id=obs["station_id"] if observed else None,
                                     remain_seat=obs["remain_seat"] if observed else None,
                                     estimated=not observed))
            state["seq"] = seq
        # 순번이 1만 줄면 위치 오차로 보고 이전 순번을 유지한다.
    state["ms"], state["lost"] = now, False
    return state, events, now + LOST_AFTER_MS


def on_timer(state, veh_id, timer_ms):
    """타이머가 울렸을 때 그 뒤로 관측이 없었으면 사라짐 이벤트를 낸다. 이벤트 시각은 마지막 관측 시각이다."""
    if not state or state.get("lost") or state["ms"] + LOST_AFTER_MS > timer_ms:
        return state, []
    state["lost"] = True
    return state, [_event("lost", veh_id, state["ms"], state["trip_no"], state["seq"])]


def mark_collector_gaps(events, poll_ms, max_poll_gap_ms=MAX_POLL_GAP_MS):
    """사라짐·재등장 이벤트에 collector_gap을 붙인다.

    차량별 처리에서는 수집기가 멈춘 것과 버스가 사라진 것을 구분할 수 없다. 그래서 위치 API 요청 시각 목록으로
    판정 구간에 요청 간격이 max_poll_gap_ms를 넘는 곳이 있으면 수집 공백으로 표시한다.
    - 사라짐: 마지막 관측 ~ +LOST_AFTER_MS (이 동안 계속 요청했는데 안 보였어야 진짜 사라짐)
    - 재등장: 마지막 관측 ~ 재등장 (공백이 끼면 언제 돌아왔는지 모른다)
    """
    polls = sorted(poll_ms)
    gaps = [(a, b) for a, b in zip(polls, polls[1:], strict=False) if b - a > max_poll_gap_ms]
    if polls:  # 마지막 요청 뒤는 아직 모른다
        gaps.append((polls[-1], float("inf")))
    overlaps = lambda start, end: any(a < end and b > start for a, b in gaps)
    result = []
    for e in events:
        if e["event_type"] == "lost":
            e = {**e, "collector_gap": overlaps(e["event_ms"], e["event_ms"] + LOST_AFTER_MS)}
        elif e["event_type"] == "reappeared":
            e = {**e, "collector_gap": overlaps(e["event_ms"] - e["gap_ms"], e["event_ms"])}
        result.append(e)
    return result


def replay(records):
    """Flink와 같은 이벤트 시간 규칙으로 원본 레코드를 처리한다. 검증과 시험용이다."""
    states, timers, events = {}, {}, []
    max_ms = None
    for record in sorted(records, key=lambda r: r["requested_at"]):
        for obs in observations(record):
            max_ms = obs["event_ms"] if max_ms is None else max(max_ms, obs["event_ms"])
            if obs["veh_id"] != TICK:
                states[obs["veh_id"]], new, timer = step(states.get(obs["veh_id"]), obs)
                events += new
                timers.setdefault(obs["veh_id"], set()).add(timer)
        watermark = max_ms - WATERMARK_DELAY_MS - 1
        for veh, due in timers.items():
            for timer in sorted(t for t in due if t <= watermark):
                due.discard(timer)
                states[veh], new = on_timer(states[veh], veh, timer)
                events += new
    return events
