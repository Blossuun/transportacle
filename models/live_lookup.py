"""개발 확인용 조회 (TASKS S-3, 설계 docs/design/0011-dev-live-view.md).

    uv run --group model models/live_lookup.py <원본.jsonl> [--at ISO시각] [--json]
    uv run --group model models/live_lookup.py <원본.jsonl> --watch [--count N] [--latency-log 경로]

lookup(lines, bundle)은 파일을 읽거나 쓰지 않고 표시도 하지 않는다(S-3a가 그대로 감싼다).
입력은 하루 원본 줄, 출력은 마지막 응답 시각의 편별 행이다. 규칙은 serve_predict.record()를 그대로 쓴다.
"""
import argparse
import json
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import serve_predict as sp  # noqa: E402
import trip_logic as tl  # noqa: E402

KST = sp.fr.KST
STATE_OK, STATE_EMPTY, STATE_FAIL = "정상", "버스 0대", "응답 실패"
FALLBACK = ("인접10", "인접20", "인접30", "정류장")  # 대체 행(eta_source, 결정 0018)
EMPTY_KEY = "버스 목록 없음(버스 0대, 상태 갱신 안 함)"  # responses()의 stats 키


def _parse(line):
    try:
        r = json.loads(line)
    except ValueError:
        return None
    return r if isinstance(r, dict) else None


def _kst(s):
    try:
        return datetime.fromisoformat(s).astimezone(KST)
    except (TypeError, ValueError):
        return None


def _f(v):
    """NaN·None·NA는 None, numpy 값은 파이썬 값으로."""
    if v is None or pd.isna(v):
        return None
    return v.item() if hasattr(v, "item") else v


def _state(line, r):
    """위치 줄 하나의 상태와 요청 시각. 요청 시각이 없으면 (None, None)."""
    t = _kst(r.get("requested_at"))
    if t is None:
        return None, None
    recs, stats = sp.responses([line])
    if recs:
        return (STATE_OK if recs[0][1] else STATE_EMPTY), t
    if stats.get(EMPTY_KEY):
        return STATE_EMPTY, t
    return STATE_FAIL, t


def _trip_row(rec, as_of, recent=None):
    pred = rec["status"] == "예측"
    eta = _f(rec["eta_min"])
    src = _f(rec["eta_source"])
    # 화면 도착 시각: 최근 실측 소요(eta_recent) 우선, 없으면 ETA 표(eta_min). 확률(lead_min)은 ETA 표 그대로(결정 0036)
    shown = recent.lookup(int(sp.ROUTE_ID), _f(rec["station_seq"]), as_of) if recent is not None else None
    shown_src = "최근 실측" if shown is not None else src
    shown = shown if shown is not None else eta
    p_cal = _f(rec["p_cal_live"]) if pred else None  # 당일 날씨가 있으면 그 날씨, 없으면 결측 규칙과 같은 값(결정 0033)
    te = _f(rec["te_b1"]) if pred else None
    arrive = (as_of + timedelta(minutes=shown)).isoformat(timespec="seconds") if shown is not None else None
    return {
        "trip_key": rec["trip_key"], "veh": _f(rec["veh"]), "trip_no": _f(rec["trip_no"]),
        "cur_stop_index": _f(rec["cur_stop_index"]), "station_seq": _f(rec["station_seq"]),
        "status": rec["status"], "eta_min": eta, "eta_source": src, "fallback": src in FALLBACK,
        "arrive_at": arrive, "arrive_min": shown, "arrive_source": shown_src, "lead_min": _f(rec["lead_min"]),
        "p_cal_rt": _f(rec["p_cal_rt"]) if pred else None, "p_cal_live": p_cal, "wx_live_hour": _f(rec["wx_live_hour"]),
        "p_board": None if p_cal is None else 1 - p_cal,
        "te_b1": te, "p_board_table": None if te is None else 1 - te,
    }


def lookup(lines, bundle, recent=None):
    """하루 원본 줄 -> 마지막 응답 시각의 편별 행(설계 0011 선택 2·4). 반환값은 JSON으로 쓸 수 있다.
    recent: eta_recent.RecentEta(화면 도착 시각용, 없으면 ETA 표만)."""
    locs = []  # (요청 시각, 줄 번호, 원본 dict, 상태)
    for i, line in enumerate(lines):
        r = _parse(line)
        if not r or not tl.is_route_location(r):  # 다노선 수집(F026): 3103 위치 응답만
            continue
        state, t = _state(line, r)
        if t is not None:
            locs.append((t, i, r, state))
    last_line = None
    if locs:
        t, _, r, state = max(locs, key=lambda x: (x[0], x[1]))
        recv = _kst(r.get("received_at"))
        last_line = {"requested_at": t.isoformat(timespec="milliseconds"),
                     "received_at": recv.isoformat(timespec="milliseconds") if recv else None, "state": state}
    ok = [x for x in locs if x[3] != STATE_FAIL]
    res = {"last_line": last_line, "as_of": None, "service_date": None, "trips": [],
           "counts": {"trips": 0, "prob": 0, "fallback": 0, "fallback_prob": 0}}
    if not ok:
        return res
    as_of_t, _, _, as_of_state = max(ok, key=lambda x: (x[0], x[1]))
    res["as_of"] = as_of_t.isoformat(timespec="milliseconds")
    res["service_date"] = as_of_t.date().isoformat()
    trips = []
    if as_of_state == STATE_OK:
        df, _ = sp.record(lines, bundle, as_of_t.date())
        sel = df[df.pred_at == pd.Timestamp(as_of_t.astimezone(UTC))]
        trips = [_trip_row(rec, as_of_t, recent) for rec in sel.to_dict("records")]
    trips.sort(key=lambda x: (x["status"] != "예측", x["arrive_at"] is None, x["arrive_at"] or "", x["trip_key"]))
    pred = [x for x in trips if x["status"] == "예측"]
    res["trips"] = trips
    res["counts"] = {"trips": len(trips), "prob": len(pred),
                     "fallback": sum(x["fallback"] for x in trips),
                     "fallback_prob": sum(x["fallback"] for x in pred)}
    return res


def _hms(iso):
    return iso[11:19] if iso else "--:--:--"


def render(res):
    """표 출력(사람이 보는 최소판). 값은 lookup() 반환값만 쓴다."""
    ll, as_of, c = res["last_line"], res["as_of"], res["counts"]
    if as_of is None:
        head = "표시할 응답 없음"
    elif ll and ll["state"] == STATE_FAIL:
        head = f"최신 응답 실패, {_hms(as_of)} 기준"
    elif ll and ll["state"] == STATE_EMPTY:
        head = f"버스 0대 ({_hms(as_of)})"
    else:
        head = f"기준 응답 {_hms(as_of)} (KST)"
    last = f"마지막 위치 응답 {ll['state']} {_hms(ll['requested_at'])}" if ll else "위치 응답 없음"
    out = [head, f"{last} · 편 {c['trips']} · 확률 편 {c['prob']} · 대체 행 {c['fallback']}",
           "도착 시각은 평소 ETA 기준"]
    marked = False
    for x in res["trips"]:
        if x["status"] == "예측" and not marked:
            out.append("--- 다음 편 ---")
            marked = True
        arr = x["arrive_at"][11:16] if x["arrive_at"] else "--:--"
        stop = "-" if x["cur_stop_index"] is None else x["cur_stop_index"]
        tag = f"  [대체:{x['eta_source']}]" if x["fallback"] else ""
        who = f"차량 {x['veh']} 편 {x['trip_no']}"
        if x["status"] == "예측":
            out.append(f"  {arr}  탈 확률 {round(x['p_board'] * 100):3d}%  (표 {round(x['p_board_table'] * 100):3d}%)"
                       f"  정류장 {stop:>2}  {who}{tag}")
        else:
            out.append(f"  {arr}  {x['status']}  정류장 {stop:>2}  {who}{tag}")
    return "\n".join(out)


def _read(path, at):
    lines = path.read_text(encoding="utf-8").splitlines()
    if at is None:
        return lines
    keep = []
    for line in lines:
        r = _parse(line)
        t = _kst(r.get("requested_at")) if r else None
        if t is not None and t <= at:
            keep.append(line)
    return keep


def watch(a, bundle):
    if a.latency_log:
        a.latency_log.parent.mkdir(parents=True, exist_ok=True)
    sig, prev_req, first, counted = None, None, True, 0
    while True:
        try:
            st = a.raw.stat()
            cur = (st.st_size, st.st_mtime_ns)
        except FileNotFoundError:
            cur = None
        if cur is not None and cur != sig:
            detected = datetime.now(KST)
            t0 = time.perf_counter()
            res = lookup(_read(a.raw, None), bundle)
            compute_ms = round((time.perf_counter() - t0) * 1000)
            sig = cur
            ll = res["last_line"]
            req = ll["requested_at"] if ll else None
            changed = not first and req is not None and req != prev_req
            first, prev_req = False, req
            shown = datetime.now(KST)
            print(f"--- {shown:%H:%M:%S} 갱신 ---", flush=True)
            print(render(res), flush=True)
            if changed:
                counted += 1
                if a.latency_log:
                    recv = _kst(ll["received_at"]) if ll["received_at"] else None
                    entry = {"requested_at": req, "received_at": ll["received_at"],
                             "detected_at": detected.isoformat(timespec="milliseconds"),
                             "shown_at": shown.isoformat(timespec="milliseconds"), "compute_ms": compute_ms,
                             "latency_ms": round((shown - recv).total_seconds() * 1000) if recv else None,
                             "state": ll["state"], "trips": res["counts"]["trips"], "prob": res["counts"]["prob"]}
                    with open(a.latency_log, "a", encoding="utf-8") as f:
                        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
                print(f"지연 측정 {counted}/{a.count or '무제한'}: compute_ms {compute_ms}", flush=True)
                if a.count and counted >= a.count:
                    return
        time.sleep(1)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", type=Path, help="하루 원본 jsonl")
    ap.add_argument("--at", type=sp.kst_datetime, help="이 시각까지의 줄만 입력(시간대 없으면 KST)")
    ap.add_argument("--json", action="store_true", help="표 대신 lookup() 반환값을 JSON으로")
    ap.add_argument("--watch", action="store_true", help="파일이 바뀔 때마다 다시 조회")
    ap.add_argument("--count", type=int, default=0, help="--watch에서 지연 N건을 잰 뒤 종료")
    ap.add_argument("--latency-log", type=Path, help="--watch에서 지연 JSONL 경로")
    a = ap.parse_args()
    bundle = sp.Bundle()
    if a.watch:
        watch(a, bundle)
        return
    res = lookup(_read(a.raw, a.at), bundle)
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else render(res))


if __name__ == "__main__":
    from runlog import run  # logs/runs/에 시작·종료·시간·최대 메모리

    with run("live_lookup"):
        main()
