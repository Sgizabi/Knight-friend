"""Try the Games tab on this computer: the home page (streamlit_app.py) with this folder's docs/
keep page and games.js, and the real Groq key from .env (spends real tokens: a game is ~2,500).

    py docs/dev/games_local.py            then open http://localhost:8533 (Games tab)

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
