"""Try the Games tab on this computer: the home page (streamlit_app.py) with this folder's docs/
keep page and games.js, and the real Groq key from .env (spends real tokens: a game is ~2,500).

    py docs/dev/games_local.py            then open http://localhost:8533 (Games tab)
    py docs/dev/games_local.py --plan 30000    (the most it may spend; default 15,000: ~6 games)

It checks today's room first (llm.test_room: his use + tests + 40k kept for visitors + the plan must fit
Groq's day), and the app it starts stops calling once the plan is spent.

It serves docs/ on port 8621 with cross-origin allowed (the keep loads games.js from there) and
hands the key in as KNIGHT_APP_GROQ_API_KEY (the live app reads its Streamlit secret instead).
The app's log shows "[games] main: N tokens" per line: record what a test spent with
llm.record_test_usage (see MAINTAINING.md, "Testing with the real key").
No gate key here, so finished games are only printed, never sent to him.
"""
import functools
import http.server
import os
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=int, default=15000, help="most tokens this run may spend on each of his two models")
    args = ap.parse_args()
    sys.path.insert(0, str(ROOT / "brain"))
    import llm
    llm.test_room({"main": args.plan, "check": args.plan}, "games tried locally")   # the app inherits the plan
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("GROQ_API_KEY="):
            os.environ["KNIGHT_APP_GROQ_API_KEY"] = line.split("=", 1)[1].strip()
    os.environ["KEEP_ASSET_BASE"] = "http://localhost:8621/"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 8621), functools.partial(Handler, directory=str(ROOT / "docs")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        subprocess.call([sys.executable, "-m", "streamlit", "run", str(ROOT / "streamlit_app.py"),
                         "--server.port", "8533", "--server.headless", "true"])
    finally:
        server.shutdown()


if __name__ == "__main__":
    main()
