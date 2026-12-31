"""The keep's page on this computer only, with the second resident on it, living what his records say:

    py -X utf8 studies/resident-site/local.py [folder with his life] [port]

then http://localhost:8673/keep.html?resident&follow. It reads his records and changes nothing. Nothing leaves the
computer, and his records are never copied into the project."""
import functools
import http.server
import json
import sys
from pathlib import Path

import feed

DOCS = Path(__file__).resolve().parents[2] / "docs"
HOME = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "knight-second-resident"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8673
last = None                                             # what the page was last told, should his evidence be unreadable for a moment


class Page(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *_):
        pass

    def do_GET(self):
        global last
        if self.path.split("?")[0] != "/data/resident.json":
            return super().do_GET()
        try:
            last = feed.told(HOME, last)
            body = json.dumps(last).encode()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:                 # (between two writes: the page asks again in a minute)
            return self.send_error(503, type(err).__name__)
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"http://localhost:{PORT}/keep.html?resident&follow", flush=True)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(Page, directory=str(DOCS))).serve_forever()
