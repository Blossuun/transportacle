"""3103 정류장 순번표를 미리 만들어 서빙이 silver를 읽지 않게 한다(설계 0012 S-3a-2, 결정 0021 결정 4, F009).

    uv run models/build_stop_map.py

silver가 늘거나(새 월) 노선 정류장이 바뀌면 다시 돌린다. 출력: data/lake/gold/serving/stop_map.json
"""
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
from runlog import KST, run  # noqa: E402

OUT = ROOT / "data/lake/gold/serving/stop_map.json"


def main():
    with run("build_stop_map"):
        table = fr.stop_index_of(duckdb.connect())  # stop_id당 순번 하나·목표 25 검사 포함
        stops = {str(sid): int(idx) for (rid, sid), idx in sorted(table.items()) if rid == fr.ROUTE_ID}
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        files = sorted(Path(p).relative_to(ROOT).as_posix() for p in glob.glob(fr.SILVER_VISITS))
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps({
            "route_id": fr.ROUTE_ID, "stops": stops, "rows": len(stops), "source": fr.SILVER_VISITS.replace(ROOT.as_posix() + "/", ""),
            "silver_files": files, "built_at": datetime.now(KST).isoformat(timespec="seconds"), "commit": commit,
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{OUT.relative_to(ROOT)}: 정류장 {len(stops)}, silver 파일 {len(files)}")


if __name__ == "__main__":
    main()
