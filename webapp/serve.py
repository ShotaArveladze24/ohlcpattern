#!/usr/bin/env python3
"""OHLC Patterns: a web app on top of the ohlcpattern library.

    <venv>/bin/python webapp/serve.py [repo folder] [port]      (the folder above webapp/, port 8006; 127.0.0.1 only)

Pages
    /               Analyze: a Yahoo Finance ticker (search, period, interval), the bundled sample or a CSV upload;
                    chart with the candlestick patterns found, list, CSV downloads, "add to watchlist"
    /watchlists     folders of tickers (one per instrument type or portfolio) with last prices
    /patterns       the library's cheat-sheet pictures
API (JSON)
    GET  /api/search?q=                    Yahoo Finance ticker search
    POST /api/analyze?source=yahoo|sample|upload&symbol=&period=&interval=&kind=&last=   (upload: CSV body)
    GET  /api/series.csv?symbol=&period=&interval=     the whole price series as CSV
    GET  /api/quotes?symbols=A,B           last close and daily change
    GET  /api/folders                      the person's folders and their tickers
    POST /api/folders {name, kind}  ·  PATCH|DELETE /api/folders/<id>
    POST /api/folders/<id>/items {symbol, name, exchange, type}  ·  DELETE /api/folders/<id>/items/<symbol>
    POST /api/folders/<id>/items/<symbol>/move {to}

Behind Pineapple Hub: every page has a top bar with 🍍 Hub; when the repo's .env has HUB_SECRET (the hub writes it),
only requests carrying it in X-Hub-Secret are answered, and the watchlists belong to the hub person (X-Hub-User).
Run alone (no HUB_SECRET), everything belongs to one local user. Data: <repo>/data/webapp.db.
"""
import hmac
import html
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE.parent
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8006
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

import analysis  # noqa: E402
import i18n  # noqa: E402
import market  # noqa: E402
from store import FOLDER_KINDS, Store  # noqa: E402

STATIC = HERE / "static"
IMG_DIR = (ROOT / "src" / "ohlcpattern" / "candlesticks").resolve()
SAMPLE = ROOT / "examples" / "VN30F1M_5minutes.csv"
MAX_UPLOAD = 8 * 1024 * 1024
STORE = Store(ROOT / "data" / "webapp.db")
TYPES = {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}

_secret_cache = {"mtime": None, "value": ""}


def hub_secret() -> str:
    env = ROOT / ".env"
    try:
        mtime = env.stat().st_mtime
    except OSError:
        return ""
    if mtime != _secret_cache["mtime"]:
        value = ""
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            key, sep, val = line.partition("=")
            if sep and key.strip() == "HUB_SECRET":
                value = val.strip().strip('"').strip("'")
        _secret_cache.update(mtime=mtime, value=value)
    return _secret_cache["value"]


def sample_bytes(rows: int | None = None) -> bytes:
    lines = SAMPLE.read_text(encoding="utf-8").splitlines()
    if rows:
        lines = lines[:1] + lines[1:][-rows:]
    return ("\n".join(lines) + "\n").encode()


# ---------------------------------------------------------------- pages

def bar(active: str) -> str:
    links = [("/", "📈 Analyze"), ("/watchlists", "⭐ Watchlists"), ("/patterns", "📚 Guide")]
    tabs = "".join(f'<a href="{u}"{" class=on" if u == active else ""}>{name}</a>' for u, name in links)
    return i18n.html('<nav class="bar"><a class="hub" href="/hub" target="_top" '
            'title="Back to the apps page (Pineapple Hub)">🍍 Hub</a>'
            f'{tabs}<span class="t">🕯 OHLC Patterns</span></nav>')


def page(title: str, active: str, body: str, scripts: tuple = ()) -> bytes:
    js = "".join(f'<script src="/static/{s}?v=3"></script>' for s in scripts)
    kinds = json.dumps({k: v.split(" ")[0] + " " + i18n.t(v.split(" ", 1)[1]) for k, v in FOLDER_KINDS.items()}, ensure_ascii=False)
    texts = json.dumps(i18n.CATALOG.get(i18n.lang(), {}), ensure_ascii=False).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="{i18n.lang()}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(i18n.t(title))} · OHLC Patterns</title><link rel="stylesheet" href="/static/style.css?v=2"></head>
<body>{bar(active)}<main>{i18n.html(body)}</main><script>window.T = {texts}; window.FOLDER_KINDS = {kinds};</script>{js}</body></html>""".encode()


def gallery() -> bytes:
    figures = []
    for p in sorted(IMG_DIR.rglob("*")):
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg") or not p.is_file():
            continue
        rel = p.relative_to(IMG_DIR).as_posix()
        group = p.parent.name if p.parent != IMG_DIR else "overview"
        figures.append((group != "overview", group, p.stem.replace("-", " ").replace("_", " "), rel))
    body = ['<h1>📚 Pattern guide</h1><p class="lead">The cheat sheets that come with the ohlcpattern library. '
            'Tap a picture to open it full size.</p><div class="gallery">']
    for _, group, name, rel in sorted(figures):
        url = "/img/" + quote(rel)
        body.append(f'<figure><a href="{url}" target="_blank"><img src="{url}" loading="lazy" '
                    f'alt="{html.escape(name)}"></a><figcaption>{html.escape(name.capitalize())} '
                    f'· {html.escape(group)}</figcaption></figure>')
    body.append('</div><p class="hint">Library: <a href="https://github.com/tempusoneps/ohlcpattern">'
                'tempusoneps/ohlcpattern</a>, MIT licence (<a href="/LICENSE">text</a>). Prices: Yahoo Finance, '
                'through <a href="https://github.com/ranaroussi/yfinance">yfinance</a>, for personal use.</p>')
    return page("Pattern guide", "/patterns", "".join(body))


ANALYZE_BODY = (HERE / "static" / "analyze.html")
WATCH_BODY = (HERE / "static" / "watchlists.html")


# ---------------------------------------------------------------- server

class Handler(BaseHTTPRequestHandler):
    server_version = "ohlcpattern-web"

    def log_message(self, fmt, *args):
        pass

    # ---- answers
    def send(self, code: int, body: bytes, ctype: str, extra: dict | None = None, cache: int = 0):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", f"public, max-age={cache}" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, code: int, data):
        self.send(code, json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode(), "application/json")

    def fail(self, code: int, message: str):
        self.send_json(code, {"error": i18n.say(message)})

    # ---- who
    def allowed(self) -> bool:
        i18n.use(i18n.choose(self.headers.get("X-Hub-Lang"), self.headers.get("Accept-Language")))
        secret = hub_secret()
        if not secret or hmac.compare_digest(self.headers.get("X-Hub-Secret", ""), secret):
            return True
        self.send(403, i18n.t("Open this app from Pineapple Hub.").encode(), "text/plain; charset=utf-8", {"X-Hub-Required": "1"})
        return False

    def owner(self) -> str:
        if not hub_secret():
            return "local"
        uid = self.headers.get("X-Hub-User", "")
        return f"tg:{uid}" if re.fullmatch(r"-?\d{1,20}", uid) else "hub:unknown"

    def body_json(self) -> dict:
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            raise ValueError("Send JSON.")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 64 * 1024:
            raise ValueError("Too much data.")
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            raise ValueError("Send JSON.") from None
        if not isinstance(data, dict):
            raise ValueError("Send a JSON object.")
        return data

    # ---- routes
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.allowed():
            return
        url = urlsplit(self.path)
        path = unquote(url.path)
        q = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            if path in ("/", "/index.html"):
                return self.send(200, page("Analyze", "/", ANALYZE_BODY.read_text(encoding="utf-8"),
                                           ("common.js", "chart.js", "analyze.js")), "text/html; charset=utf-8")
            if path == "/watchlists":
                return self.send(200, page("Watchlists", "/watchlists", WATCH_BODY.read_text(encoding="utf-8"),
                                           ("common.js", "watchlists.js")), "text/html; charset=utf-8")
            if path == "/patterns":
                return self.send(200, gallery(), "text/html; charset=utf-8")
            if path.startswith("/static/"):
                return self.static(STATIC, path[8:], 3600)
            if path.startswith("/img/"):
                return self.static(IMG_DIR, path[5:], 86400)
            if path == "/sample.csv":
                return self.send(200, sample_bytes(2000), "text/csv; charset=utf-8",
                                 {"Content-Disposition": 'attachment; filename="sample.csv"'}, 86400)
            if path == "/LICENSE":
                return self.send(200, (ROOT / "LICENSE").read_bytes(), "text/plain; charset=utf-8", 86400)
            if path == "/api/search":
                return self.send_json(200, market.search(q.get("q", "")))
            if path == "/api/series.csv":
                df, info = market.history(q.get("symbol", ""), q.get("period", "1y"), q.get("interval", "1d"))
                name = re.sub(r"[^A-Za-z0-9._-]", "_", f"{info['symbol']}_{info['period']}_{info['interval']}")
                return self.send(200, df.to_csv(index=False).encode(), "text/csv; charset=utf-8",
                                 {"Content-Disposition": f'attachment; filename="{name}.csv"'})
            if path == "/api/quotes":
                syms = [s for s in q.get("symbols", "").split(",") if s.strip()]
                return self.send_json(200, market.quotes(syms))
            if path == "/api/folders":
                return self.send_json(200, {"folders": STORE.folders(self.owner()), "kinds": FOLDER_KINDS})
        except ValueError as e:
            return self.fail(400, str(e))
        except Exception as e:  # Yahoo down, rate limit…
            print(f"GET {path} failed: {e!r}", file=sys.stderr, flush=True)
            return self.fail(502, f"Yahoo Finance did not answer ({e.__class__.__name__}): try again in a minute.")
        self.send(404, b"Not found", "text/plain; charset=utf-8")

    def static(self, base: Path, rel: str, cache: int):
        target = (base / rel).resolve()
        if (re.fullmatch(r"[\w\-./ ]+", rel) and base in target.parents and target.is_file()
                and target.suffix.lower() in TYPES):
            return self.send(200, target.read_bytes(), TYPES[target.suffix.lower()], cache=cache)
        self.send(404, b"Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        if not self.allowed():
            return
        url = urlsplit(self.path)
        path = unquote(url.path)
        q = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            if path == "/api/analyze":
                return self.analyze(q)
            owner = self.owner()
            if path == "/api/folders":
                d = self.body_json()
                return self.send_json(200, {"id": STORE.create_folder(owner, d.get("name", ""), d.get("kind", ""))})
            m = re.fullmatch(r"/api/folders/(\d+)", path)
            if m:  # POST works like PATCH, for simple clients
                d = self.body_json()
                STORE.update_folder(owner, int(m[1]), d.get("name", ""), d.get("kind", ""))
                return self.send_json(200, {"ok": True})
            m = re.fullmatch(r"/api/folders/(\d+)/items", path)
            if m:
                d = self.body_json()
                symbol = market.check_symbol(d.get("symbol", ""))
                added = STORE.add_item(owner, int(m[1]), symbol, d.get("name", ""), d.get("exchange", ""),
                                       d.get("type", ""))
                return self.send_json(200, {"ok": True, "added": added})
            m = re.fullmatch(r"/api/folders/(\d+)/items/([^/]+)/move", path)
            if m:
                d = self.body_json()
                STORE.move_item(owner, int(m[1]), market.check_symbol(m[2]), int(d.get("to", 0)))
                return self.send_json(200, {"ok": True})
        except LookupError as e:
            return self.fail(404, str(e))
        except ValueError as e:
            return self.fail(400, str(e))
        except Exception as e:
            print(f"POST {path} failed: {e!r}", file=sys.stderr, flush=True)
            return self.fail(500, f"Something went wrong ({e.__class__.__name__}).")
        self.send(404, b"Not found", "text/plain; charset=utf-8")

    def do_PATCH(self):
        self.do_POST()

    def do_DELETE(self):
        if not self.allowed():
            return
        path = unquote(urlsplit(self.path).path)
        owner = self.owner()
        try:
            m = re.fullmatch(r"/api/folders/(\d+)", path)
            if m:
                STORE.delete_folder(owner, int(m[1]))
                return self.send_json(200, {"ok": True})
            m = re.fullmatch(r"/api/folders/(\d+)/items/([^/]+)", path)
            if m:
                STORE.remove_item(owner, int(m[1]), market.check_symbol(m[2]))
                return self.send_json(200, {"ok": True})
        except LookupError as e:
            return self.fail(404, str(e))
        except ValueError as e:
            return self.fail(400, str(e))
        self.send(404, b"Not found", "text/plain; charset=utf-8")

    def analyze(self, q: dict):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_UPLOAD:
            return self.fail(413, "The file is larger than 8 MB.")
        raw = self.rfile.read(size) if size else b""
        source, info = q.get("source", "yahoo"), None
        try:
            if source == "yahoo":
                df, info = market.history(q.get("symbol", ""), q.get("period", "1y"), q.get("interval", "1d"))
                df = analysis.clean(df)
            elif source == "sample":
                df = analysis.frame_from_csv(sample_bytes(analysis.MAX_CANDLES))
                info = {"symbol": "VN30F1M", "name": "VN30 index futures (sample)", "currency": "VND",
                        "interval": "5m", "period": "", "exchange": "HNX"}
            else:
                if not raw.strip():
                    return self.fail(400, "The file is empty.")
                df = analysis.frame_from_csv(raw)
            result = analysis.analyze(df, q.get("kind", "full"), int(q.get("last", "500") or 500))
        except ValueError as e:
            return self.fail(400, str(e))
        except Exception as e:
            print(f"analyze failed: {e!r}", file=sys.stderr, flush=True)
            msg = ("Yahoo Finance did not answer: try again in a minute." if source == "yahoo"
                   else f"The analysis failed ({e.__class__.__name__}).")
            return self.fail(502 if source == "yahoo" else 500, msg)
        result["info"] = info
        return self.send_json(200, result)


def main():
    if not (ROOT / "src" / "ohlcpattern" / "candlestick.py").is_file():
        sys.exit(f"{ROOT} is not an ohlcpattern checkout (src/ohlcpattern/candlestick.py is missing).")
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    server.daemon_threads = True
    print(f"OHLC Patterns on http://127.0.0.1:{PORT} (repo {ROOT})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
