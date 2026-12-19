"""공개 페이지용 요약(F039, 결정 0037). 허용한 키만 새로 만들어 담는다(차량 ID·번호·원본 응답은 넣지 않는다).

- live(): 서빙 VM이 2분마다 공개 버킷 live.json으로 올리는 실시간 요약.
- night(): 밤 정리(Dagster public_summary)가 공개 버킷 night.json으로 올리는 그날 처리 요약.

    uv run --group model models/public_summary.py night --date 2026-12-18 [--out 파일] [--upload]
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GOLD = ROOT / "data/lake/gold"
KST = timezone(timedelta(hours=9))
PUBLIC_BUCKET = os.environ.get("PUBLIC_BUCKET", "transportacle-public")
CACHE = "no-cache, max-age=0"
NEXT_TRIPS = 5
HISTORY_DAYS = 7
# 노선 번호(결정 0027 확정 21노선 표 + 3103). 위치 응답에는 노선 번호가 없다.
ROUTE_NAMES = {
    "216000107": "3103", "200000108": "3003", "200000115": "5100", "200000149": "7790", "200000150": "7800",
    "200000337": "9100", "204000057": "3330", "204000070": "9007", "204000082": "G8110", "216000061": "3102",
    "218000158": "M7731", "218000167": "M7412", "224000067": "3202", "227000038": "3000", "228000175": "5005",
    "228000184": "5600", "228000442": "9241", "234000050": "1650", "234001237": "8106", "234001243": "M5107",
    "234001245": "M4108", "234001577": "M4130",
}


def _now():
    return datetime.now(KST).isoformat(timespec="seconds")


def _r(x, n=4):
    return None if x is None else round(float(x), n)


def live(res, lines, dup, lag_s=None, now=None):
    """serve_live의 lookup 결과(res)에서 공개할 값만 뽑는다. 다음 편은 확률이 있는 편만 도착 순 NEXT_TRIPS개."""
    ll = res.get("last_line") or {}
    nxt = []
    for x in res.get("trips", []):
        if x.get("status") != "예측" or x.get("p_board") is None or not x.get("arrive_at"):
            continue
        nxt.append({"arrive": x["arrive_at"][11:16], "min": _r(x.get("arrive_min"), 1),
                    "p_board": _r(x["p_board"], 3), "source": x.get("arrive_source")})
        if len(nxt) >= NEXT_TRIPS:
            break
    c = res.get("counts") or {}
    return {
        "kind": "live", "generated_at": now or _now(), "service_date": res.get("service_date"),
        "as_of": res.get("as_of"), "last_received_at": ll.get("received_at"), "last_state": ll.get("state"),
        "lag_s": _r(lag_s, 2), "lines_today": int(lines), "dup": int(dup),
        "trips_tracked": int(c.get("trips", 0)), "trips_with_prob": int(c.get("prob", 0)), "next": nxt,
    }


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _run_time(s):
    """요약의 run.id(예: 20261218T223115) → KST ISO. 없으면 None."""
    rid = ((s or {}).get("run") or {}).get("id")
    try:
        return datetime.strptime(rid, "%Y%m%dT%H%M%S").replace(tzinfo=KST).isoformat(timespec="seconds")
    except (TypeError, ValueError):
        return None


def _checks(cs):
    return [{k: c.get(k) for k in ("check", "state", "n", "pos", "why")} for c in (cs or [])]


def _metrics(d, gold):
    import pandas as pd
    p = gold / "quality" / f"service_date={d}" / "metrics.parquet"
    if not p.exists():
        return None
    m = pd.read_parquet(p)
    return m[m.lead_min == m.lead_min.min()] if len(m) else m


def _day_total(m):
    n = int(m.n.sum())
    if not n:
        return None
    w = m.n / n
    return {"n": n, "pos": int(m.pos.sum()), "exp_pos": _r(m.exp_pos.sum(), 1),
            "brier_m2": _r((m.brier_m2 * w).sum()), "brier_table": _r((m.brier_te_b1 * w).sum())}


def night(d, gold=GOLD, now=None):
    """그날 밤 정리 결과 요약. d: 'YYYY-MM-DD'."""
    pred = _json(gold / "prediction_m2" / f"service_date={d}" / "summary.json")
    lab = _json(gold / "live_label" / f"service_date={d}" / "summary.json")
    qual = _json(gold / "quality" / f"service_date={d}" / "summary.json")
    m = _metrics(d, gold)
    routes = []
    if m is not None:
        for rid, g in m.groupby("route_id"):
            t = _day_total(g)
            if t:
                routes.append({"route": ROUTE_NAMES.get(str(rid), str(rid)), "route_id": str(rid), **t})
        routes.sort(key=lambda x: (-x["n"], x["route"]))
    hist = []
    day0 = date.fromisoformat(d)
    for i in range(HISTORY_DAYS - 1, -1, -1):
        di = (day0 - timedelta(days=i)).isoformat()
        mi = _metrics(di, gold)
        t = _day_total(mi) if mi is not None else None
        hist.append({"date": di, **(t or {"n": 0})})
    steps = [
        {"step": "예측 기록", "at": _run_time(pred), "ok": pred is not None},
        {"step": "정답 만들기", "at": _run_time(lab), "ok": lab is not None},
        {"step": "점수", "at": None, "ok": qual is not None},
    ]
    st = (lab or {}).get("상태별 편 수") or {}
    return {
        "kind": "night", "generated_at": now or _now(), "service_date": d, "steps": steps,
        "raw_responses_3103": (pred or {}).get("버스 응답 수"),
        "trips_3103": (pred or {}).get("편 수"), "prob_rows_3103": (pred or {}).get("확률 행 수"),
        "labels_3103": (lab or {}).get("정답 편 수"), "full_3103": (lab or {}).get("y=1 편 수(정답 행)"),
        "label_states_3103": {str(k): int(v) for k, v in st.items()},
        "quality_rows": (qual or {}).get("rows"),
        "checks_all": _checks((qual or {}).get("checks")), "checks_3103": _checks((qual or {}).get("checks_3103")),
        "day_all": _day_total(m) if m is not None else None, "routes": routes, "history": hist,
    }


def upload(path, name):
    """gcloud로 공개 버킷에 올린다(배치 VM). 실패하면 예외."""
    p = subprocess.run(["gcloud", "storage", "cp", str(path), f"gs://{PUBLIC_BUCKET}/{name}",
                        f"--cache-control={CACHE}", "--content-type=application/json"],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"공개 버킷 올리기 실패: {p.stderr[-500:]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["night"])
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", default=None)
    ap.add_argument("--upload", action="store_true")
    a = ap.parse_args()
    out = Path(a.out) if a.out else GOLD / "public" / "night.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    s = night(a.date)
    out.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.upload:
        upload(out, "night.json")
    print(json.dumps({"out": str(out), "routes": len(s["routes"]), "uploaded": a.upload}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
