import argparse
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
HOSTS = {
    "DATA_GO_KR_KEY": "apis.data.go.kr",
    "GG_DATA_KEY": "openapi.gg.go.kr",
    "SEOUL_DATA_KEY": "openapi.seoul.go.kr",
}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def load_key(name):
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name and value.strip():
            return urllib.parse.unquote(value.strip().strip("\"'"))
    sys.exit(f".env에 {name}이 없습니다.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="API를 1회 호출하고 키를 가려 출력한다.")
    parser.add_argument("url", help="경로에 키가 들어가면 {key}로 적는다")
    parser.add_argument("--key", required=True, choices=HOSTS)
    parser.add_argument("--key-param", default="serviceKey")
    parser.add_argument("-p", "--param", action="append", default=[], metavar="이름=값")
    parser.add_argument("--max", type=int, default=2000, help="출력할 본문 글자 수")
    args = parser.parse_args()

    if urllib.parse.urlsplit(args.url).hostname != HOSTS[args.key]:
        sys.exit(f"{args.key}는 {HOSTS[args.key]}에만 보낼 수 있습니다.")

    key = load_key(args.key)
    quoted = urllib.parse.quote(key, safe="")
    params = dict(p.split("=", 1) for p in args.param)
    url = args.url
    if "{key}" in url:
        url = url.replace("{key}", quoted)
    else:
        params[args.key_param] = key
    if params:
        url += "?" + urllib.parse.urlencode(params)

    try:
        with urllib.request.build_opener(NoRedirect).open(url, timeout=60) as res:
            status, body = res.status, res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read().decode("utf-8", "replace")
    except OSError as e:
        sys.exit(f"호출 실패: {type(e).__name__}")

    for secret in {key, quoted, urllib.parse.quote_plus(key)}:
        body = body.replace(secret, "[KEY]")
    print(f"status {status}, 본문 {len(body)}자")
    print(body[:args.max])


if __name__ == "__main__":
    main()
