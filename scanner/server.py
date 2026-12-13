"""Dashboard server for the market news scanner. Standard library only.

    python3 -m scanner.server           # live: scans free feeds every 10 minutes
    python3 -m scanner.server --demo    # fictional sample headlines, no internet needed
"""
import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import demo
from .engine import DB_PATH, Scanner, load_config
from .store import Store

PAGE = Path(__file__).with_name("index.html")


def make_handler(store, scanner, cfg, is_demo=False):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else (body if isinstance(body, str) else json.dumps(body)).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            hours = max(1, min(336, int(q.get("hours", 24) or 24)))
            if url.path in ("/", "/index.html"):
                self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            elif url.path == "/api/articles":
                self._send(200, store.articles(hours=hours, category=q.get("category") or None,
                                               watch_only=q.get("watch") == "1", search=q.get("q") or None,
                                               sort=q.get("sort", "time")))
            elif url.path == "/api/stats":
                self._send(200, store.stats(hours=hours))
            elif url.path == "/api/status":
                self._send(200, {"demo": is_demo, "scanning": scanner.scanning if scanner else False,
                                 "last_scan": scanner.last_scan if scanner else time.time(),
                                 "next_scan": scanner.next_scan if scanner else None,
                                 "watchlist": cfg.get("watchlist", []),
                                 "alerts_on": bool(cfg.get("alerts", {}).get("ntfy_topic"))})
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if urlparse(self.path).path == "/api/scan" and scanner:
                scanner.trigger()
                self._send(200, {"ok": True})
            else:
                self._send(404, {"error": "not found"})

        def log_message(self, *args):
            pass

    return Handler


def main(argv=None):
    p = argparse.ArgumentParser(description="Market news scanner")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8004)
    p.add_argument("--demo", action="store_true", help="fictional sample data, no internet")
    args = p.parse_args(argv)

    cfg = load_config()
    if args.demo:
        store = Store(":memory:")
        demo.seed(store)
        cfg = dict(cfg, watchlist=demo.DEMO_WATCHLIST)
        scanner = None
    else:
        DB_PATH.parent.mkdir(exist_ok=True)
        store = Store(str(DB_PATH))
        scanner = Scanner(cfg, store)
        threading.Thread(target=scanner.run_forever, daemon=True).start()

    server = ThreadingHTTPServer((args.host, args.port), make_handler(store, scanner, cfg, args.demo))
    print(f"Market news scanner on http://{args.host}:{args.port} ({'DEMO' if args.demo else 'live'})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
