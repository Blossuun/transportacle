"""catalog/datasets.yaml과 실제 파일로 docs/data-catalog.md를 만든다.

    python tools/build_catalog.py
"""
import glob
import sys
from datetime import datetime
from pathlib import Path

import duckdb
import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFINITIONS = ROOT / "catalog" / "datasets.yaml"
OUTPUT = ROOT / "docs" / "data-catalog.md"


def human(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f}{unit}" if unit == "B" else f"{size:.1f}{unit}"
        size /= 1024


def files_of(pattern):
    return sorted(Path(p) for p in glob.glob(str(ROOT / pattern)))


def parquet_stats(files, time_column):
    paths = [str(p) for p in files]
    rows, first, last = duckdb.sql(
        f"SELECT count(*), min({time_column}), max({time_column}) FROM read_parquet($paths)",
        params={"paths": paths},
    ).fetchall()[0]
    return f"{rows:,}", f"{first} ~ {last}"


def build():
    datasets = yaml.safe_load(DEFINITIONS.read_text(encoding="utf-8"))["datasets"]
    lines = [
        "# 데이터 카탈로그",
        "",
        f"`tools/build_catalog.py`가 `catalog/datasets.yaml`과 실제 파일로 만든다. 직접 고치지 않는다. "
        f"생성: {datetime.now():%Y-%m-%d %H:%M}",
        "",
        "계층은 `docs/decisions/0005-data-model.md`. bronze는 받은 그대로, silver는 과거·실시간 공통 표준 표다. "
        "찾아본 출처 전체는 `docs/data-sources.md`, 받은 파일별 해시는 `data/lake/manifest.jsonl`.",
        "",
        "| 계층 | ID | 데이터 | 기간 | 파일 | 크기 | 행 수 | 이용 조건 | 개인정보 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    details = []
    for d in datasets:
        files = files_of(d["path"])
        size = sum(f.stat().st_size for f in files)
        rows, period = "-", d.get("period", "-")
        if files and d.get("format") == "parquet":
            rows, period = parquet_stats(files, d["time_column"])
        lines.append(
            f"| {d['layer']} | `{d['id']}` | {d['title']} | {period} | {len(files)} | {human(size)} | {rows} "
            f"| {d.get('license', '-')} | {d.get('pii', '-')} |"
        )
        detail = [f"### `{d['id']}`", "", f"- **위치**: `{d['path']}`", f"- **형식**: {d.get('format', '-')}"]
        for key, label in (("source", "출처"), ("grain", "단위"), ("keys", "키"), ("produced_by", "만드는 명령"),
                           ("inputs", "입력"), ("refresh", "다시 받기"), ("notes", "참고")):
            if d.get(key):
                value = ", ".join(f"`{v}`" for v in d[key]) if isinstance(d[key], list) else d[key]
                detail.append(f"- **{label}**: {value}")
        if d.get("columns"):
            detail += ["", "| 열 | 뜻 |", "|---|---|"]
            detail += [f"| `{name}` | {meaning} |" for name, meaning in d["columns"].items()]
        if not files:
            detail.append("- **주의**: 파일이 없다")
        details += detail + [""]
    OUTPUT.write_text("\n".join(lines + ["", "## 상세", ""] + details), encoding="utf-8", newline="\n")
    print(f"저장: {OUTPUT.relative_to(ROOT)} ({len(datasets)}개)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
