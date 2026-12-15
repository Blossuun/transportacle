"""노선별 정류장 순번표와 편 시작 규칙을 미리 만들어 서빙·배치가 silver를 읽지 않게 한다(설계 0012 S-3a-2, 결정 0021 결정 4, F009, F027a).

    uv run models/build_stop_map.py [--raw "data/lake/work/f027/raw/*/*.jsonl"]

silver가 늘거나(새 월) 노선 정류장이 바뀌면 다시 돌린다. 출력: data/lake/gold/serving/stop_map.json
- routes[노선]: stops(stop_id → silver stop_index, 한 편에 두 번 지나는 정류장은 dup_stops로 빼냄), start_stops, front_max_seq,
  key_stop·key_index·key_seq(핵심 정류장 stationId·silver stop_index·실시간 stationSeq, collector/targets.json key_stops. F027b),
  board_min_seq(정답 앞 값 구간 하한: 핵심 앞 실제 정류장 BOARD_SPAN개 중 가장 앞 순번. 실제 정류장 = stops에 있는 지점,
  고속도로 가상 지점(2771…)은 silver에 없어 세지 않는다. 사용자 선택 F027b. 3103은 31).
- 맨 위 route_id·stops·start_stops·front_max_seq는 3103(기존 소비자 호환).

편 시작 규칙(findings "다노선 편 시작 기준", 사용자 B안): 학습 편 첫 방문 정류장(편 안 최소 departure_time) 중
비율 MIN_SHARE 이상이고 실시간 stationSeq가 있는 것을 순번으로 정렬해, 앞에서부터 간격 MAX_GAP 이하인 묶음.
front_max_seq = 그 묶음의 최대 순번. 실시간 순번은 --raw 원본의 위치 응답(stationId → stationSeq)에서 읽는다.
"""
import argparse
import glob
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "pipeline"))
import feature_rules as fr  # noqa: E402
import trip_logic as tl  # noqa: E402
from runlog import KST, run  # noqa: E402

OUT = ROOT / "data/lake/gold/serving/stop_map.json"
TARGETS = ROOT / "collector/targets.json"
MIN_SHARE = 0.001
MAX_GAP = 4
BOARD_SPAN = 3


def routes():
    return sorted({int(r) for r in json.loads(TARGETS.read_text(encoding="utf-8"))["location"]} | {fr.ROUTE_ID})


def key_stops():
    return {int(r): int(s) for r, s in json.loads(TARGETS.read_text(encoding="utf-8"))["key_stops"].items()}


def live_seq(paths):
    """위치 응답에서 (노선, stationId) → stationSeq."""
    seq = {}
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("api") != "location" or r.get("status") != 200:
                continue
            try:
                buses = tl._as_list(((json.loads(r["body"]).get("response") or {}).get("msgBody") or {}).get("busLocationList"))
            except (TypeError, ValueError):
                continue
            for b in buses:
                rt, s, st = (tl._int(b.get(k)) for k in ("routeId", "stationSeq", "stationId"))
                if None not in (rt, s, st):
                    seq[(rt, st)] = s
    return seq


def start_rule(first, seq, route):
    """first: [(stop_id, 편 수)] → (시작 정류장 목록, front_max_seq). 실시간 순번이 없는 정류장은 쓰지 않는다."""
    total = sum(n for _, n in first)
    cand = sorted((seq[(route, s)], s) for s, n in first if n / total >= MIN_SHARE and (route, s) in seq)
    front, last = [], None
    for q, s in cand:
        if last is not None and q - last > MAX_GAP:
            break
        front.append((q, s))
        last = q
    if not front:
        raise ValueError(f"{route}: 시작 정류장 없음(실시간 순번과 겹치는 학습 첫 방문 정류장 없음)")
    return sorted(s for _, s in front), max(q for q, _ in front)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/lake/work/f027/raw/*/*.jsonl", help="실시간 순번을 읽을 원본(저장소 기준 glob)")
    a = ap.parse_args()
    with run("build_stop_map"):
        rs = routes()
        paths = sorted(glob.glob((ROOT / a.raw).as_posix()))
        if not paths:
            raise FileNotFoundError(f"원본 없음: {a.raw}")
        seq = live_seq(paths)
        con = duckdb.connect()
        idx = con.execute(f"""SELECT route_id, stop_id, min(stop_index), max(stop_index) FROM read_parquet('{fr.SILVER_VISITS}')
                              WHERE route_id IN ({",".join(map(str, rs))}) GROUP BY ALL""").fetchall()
        bad = {(r[0], r[1]) for r in idx if r[2] != r[3]}  # 한 편에 두 번 지나는 정류장: stop_id로 순번을 정할 수 없어 표에서 뺀다
        if any(rt == fr.ROUTE_ID for rt, _ in bad):
            raise ValueError(f"3103에 stop_index가 둘 이상인 정류장: {sorted(bad)[:5]}")
        first = con.execute(f"""
            WITH v AS (SELECT route_id, stop_id, row_number() OVER (PARTITION BY trip_key ORDER BY departure_time, stop_index) rn
                       FROM read_parquet('{fr.SILVER_VISITS}') WHERE route_id IN ({",".join(map(str, rs))}) AND departure_time IS NOT NULL)
            SELECT route_id, stop_id, count(*) FROM v WHERE rn = 1 GROUP BY ALL""").fetchall()
        keys = key_stops()
        out = {}
        for r in rs:
            stops = {str(s): int(i) for rt, s, i, _ in sorted(idx) if rt == r and (rt, s) not in bad}
            dup = sorted(s for rt, s in bad if rt == r)
            starts, fmax = start_rule([(s, n) for rt, s, n in first if rt == r], seq, r)
            k = keys[r]
            if str(k) not in stops or (r, k) not in seq:
                raise ValueError(f"{r}: 핵심 정류장 {k}의 stop_index 또는 실시간 순번 없음")
            front = sorted(seq[(r, int(s))] for s in stops if (r, int(s)) in seq and seq[(r, int(s))] < seq[(r, k)])
            if len(front) < BOARD_SPAN:
                raise ValueError(f"{r}: 핵심 정류장 앞 실제 정류장이 {BOARD_SPAN}개 미만")
            out[str(r)] = {"stops": stops, "dup_stops": dup, "start_stops": starts, "front_max_seq": fmax,
                           "key_stop": k, "key_index": stops[str(k)], "key_seq": seq[(r, k)], "board_min_seq": front[-BOARD_SPAN]}
        main_route = out[str(fr.ROUTE_ID)]
        if (main_route["key_stop"], main_route["key_index"], main_route["key_seq"], main_route["board_min_seq"]) != (
                fr.TARGET_STOP_ID, fr.TARGET_STOP_INDEX, 34, 31):
            raise ValueError("3103 핵심 정류장이 화랑공원남편(stop_index 25, stationSeq 34, 앞 구간 31~)이 아님")
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        files = sorted(Path(p).relative_to(ROOT).as_posix() for p in glob.glob(fr.SILVER_VISITS))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({
            "route_id": fr.ROUTE_ID, **{k: v for k, v in main_route.items() if k != "dup_stops"}, "rows": len(main_route["stops"]), "routes": out,
            "rule": {"min_share": MIN_SHARE, "max_gap": MAX_GAP},
            "source": fr.SILVER_VISITS.replace(ROOT.as_posix() + "/", ""), "silver_files": files,
            "raw_files": [Path(p).relative_to(ROOT).as_posix() for p in paths[:1]] + [f"... {len(paths)}개"],
            "built_at": datetime.now(KST).isoformat(timespec="seconds"), "commit": commit,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        for r, v in out.items():
            print(r, "정류장", len(v["stops"]), "중복 뺌", len(v["dup_stops"]), "시작", v["start_stops"], "front_max_seq",
                  v["front_max_seq"], "핵심", v["key_stop"], v["key_index"], v["key_seq"], "앞 구간", v["board_min_seq"])


if __name__ == "__main__":
    main()
