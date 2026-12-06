"""과거 자료를 data/lake/raw/ 아래에 받는다. 받은 파일은 data/lake/manifest.jsonl에 기록한다.

    python collector/fetch_history.py holidays --years 2023-2027
    python collector/fetch_history.py weather --start 2023-12-01 --end 2026-12-03
    python collector/fetch_history.py seoul OA-12914 --from 202312

이미 받은 파일은 건너뛴다. 오류가 나면 다시 시도하지 않고 멈춘다.
"""
import argparse
import hashlib
import html
import json
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime

from collect import KST, ROOT, get_logger, load_key, run_logged

LAKE = ROOT / "data" / "lake"
RAW = LAKE / "raw"
AGENT = {"User-Agent": "transportacle-history/0.1"}
# 경기·서울 생활권을 고르게 덮는 종관기상관측(ASOS) 지점
WEATHER_STATIONS = {108: "서울", 119: "수원", 112: "인천", 98: "동두천", 99: "파주", 202: "양평", 203: "이천"}
SEOUL_PAGE = "https://data.seoul.go.kr/dataList/{}/S/1/datasetView.do"
SEOUL_DOWNLOAD = "https://datafile.seoul.go.kr/bigfile/iot/inf/nio_download.do?&useCache=false"

log = get_logger("fetch_history")


class Stop(Exception):
    pass


TRIES = 4  # 12-06 점검: 일시 오류(429·5xx·연결·시간 초과)는 2·4·8초(+0~1초) 지수 백오프로 다시 묻는다
BACKOFF = 2


def http(url, data=None, timeout=120):
    request = urllib.request.Request(url, data=data, headers=AGENT)
    for attempt in range(TRIES):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as res:
                return res.read(), res.headers.get("Content-Type", "")
        except Exception as e:
            code = getattr(e, "code", None)
            transient = (code == 429 or (code or 0) >= 500) if isinstance(e, urllib.error.HTTPError) else isinstance(e, OSError)
            if not transient or attempt == TRIES - 1:
                raise Stop(f"{type(e).__name__} {code or ''} {url.split('?')[0]}") from e
            log.info("retry", extra={"data": {"attempt": attempt + 1, "error": type(e).__name__, "code": code}})
        time.sleep(BACKOFF * 2**attempt + random.uniform(0, 1))


def record(path, source, **extra):
    path = path.resolve()
    data = path.read_bytes()
    entry = {
        "path": path.relative_to(ROOT).as_posix(),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "source": source,
        "fetched_at": datetime.now(KST).isoformat(timespec="seconds"),
        **extra,
    }
    LAKE.mkdir(parents=True, exist_ok=True)
    with open(LAKE / "manifest.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    log.info("saved", extra={"data": entry})


def data_go_kr(path, params):
    query = urllib.parse.urlencode({"ServiceKey": load_key(), **params})
    body, _ = http(f"https://apis.data.go.kr/{path}?{query}")
    data = json.loads(body)["response"]
    if str(data["header"]["resultCode"]) not in ("0", "00"):
        raise Stop(f"API 오류 {data['header']}")
    return data["body"]


def items_of(body):
    items = body.get("items") or {}
    items = items.get("item", []) if isinstance(items, dict) else []
    return items if isinstance(items, list) else [items]


def holidays(args):
    first, last = map(int, args.years.split("-"))
    folder = RAW / "kasi" / "holidays"
    folder.mkdir(parents=True, exist_ok=True)
    for year in range(first, last + 1):
        path = folder / f"{year}.json"
        if path.exists():
            continue
        body = data_go_kr("B090041/openapi/service/SpcdeInfoService/getRestDeInfo",
                          {"solYear": year, "numOfRows": 100, "_type": "json"})
        path.write_text(json.dumps(items_of(body), ensure_ascii=False), encoding="utf-8")
        record(path, "data.go.kr 15012690 getRestDeInfo", year=year)
        print(year, len(items_of(body)), flush=True)


def weather(args):
    start, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    for station, name in WEATHER_STATIONS.items():
        for year in range(start.year, end.year + 1):
            begin, finish = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
            folder = RAW / "kma" / "asos_hourly" / f"stn={station}"
            path = folder / f"{year}.json"
            if path.exists() and json.loads(path.read_text(encoding="utf-8"))["end"] >= finish.isoformat():
                continue
            rows, page = [], 1
            while True:
                body = data_go_kr("1360000/AsosHourlyInfoService/getWthrDataList", {
                    "pageNo": page, "numOfRows": 999, "dataType": "JSON", "dataCd": "ASOS", "dateCd": "HR",
                    "startDt": f"{begin:%Y%m%d}", "startHh": "00", "endDt": f"{finish:%Y%m%d}", "endHh": "23",
                    "stnIds": station,
                })
                rows += items_of(body)
                if len(rows) >= body["totalCount"] or not items_of(body):
                    break
                page += 1
                time.sleep(0.2)
            folder.mkdir(parents=True, exist_ok=True)
            payload = {"station": station, "name": name, "start": begin.isoformat(), "end": finish.isoformat(), "rows": rows}
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            record(path, "data.go.kr 15057210 getWthrDataList", station=station, rows=len(rows))
            print(station, name, year, len(rows), flush=True)


def seoul_files(dataset):
    page, _ = http(SEOUL_PAGE.format(dataset))
    text = page.decode("utf-8", "replace")
    form = re.search(r'name="frmFile".*?</form>', text, re.S)
    inf_seq = re.search(r'name="infSeq"[^>]*value="(\d+)"', form.group(0) if form else text)
    files = re.findall(r"downloadFile\('(\d+)'\);\"\s+title=\"([^\"]+)\"", text)
    if not inf_seq or not files:
        raise Stop(f"{dataset} 파일 목록을 찾지 못함")
    return inf_seq.group(1), [(seq, html.unescape(name)) for seq, name in files]


def period_of(name):
    """파일 이름에서 YYYYMM을 찾는다. '2026년_..._(10월)' 형식도 처리한다."""
    match = re.search(r"(20\d{2})(\d{2})(?!\d)", name) or re.search(r"(20\d{2})년.*?\((\d{2})월\)", name)
    return f"{match.group(1)}{match.group(2)}" if match else None


def seoul(args):
    inf_seq, files = seoul_files(args.dataset)
    folder = RAW / "seoul" / args.dataset
    folder.mkdir(parents=True, exist_ok=True)
    targets = [(seq, name) for seq, name in files if (period_of(name) or "") >= args.since]
    print(f"{args.dataset}: 목록 {len(files)}개 중 {args.since} 이후 {len(targets)}개", flush=True)
    for seq, name in targets:
        path = folder / name
        if path.exists():
            continue
        form = urllib.parse.urlencode({"infId": args.dataset, "seqNo": "", "seq": seq, "infSeq": inf_seq}).encode()
        body, kind = http(SEOUL_DOWNLOAD, data=form, timeout=600)
        if "html" in kind.lower() or body[:15].lower().startswith(b"<!doctype") or body[:6].lower() == b"<html>":
            raise Stop(f"{name}: 파일 대신 HTML 응답 (차단 또는 오류)")
        path.with_suffix(path.suffix + ".part").write_bytes(body)
        path.with_suffix(path.suffix + ".part").replace(path)
        record(path, f"data.seoul.go.kr {args.dataset} seq={seq}", period=period_of(name))
        print(name, f"{len(body) / 1e6:.1f}MB", flush=True)
        time.sleep(1)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("holidays")
    p.add_argument("--years", default="2023-2027")
    p = sub.add_parser("weather")
    p.add_argument("--start", default="2023-12-01")
    p.add_argument("--end", default=date.today().isoformat())
    p = sub.add_parser("seoul")
    p.add_argument("dataset")
    p.add_argument("--since", default="202312")
    args = parser.parse_args()
    try:
        {"holidays": holidays, "weather": weather, "seoul": seoul}[args.command](args)
    except Stop as e:
        log.error("stopped", extra={"data": {"command": args.command, "reason": str(e)}})
        sys.exit(f"중단: {e}")


if __name__ == "__main__":
    run_logged(log, main)
