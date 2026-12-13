"""Run drAIML on this computer: python3 serve.py, then open http://127.0.0.1:8501

A plain file server for this folder with the two headers Bonsai's threads need. Only this computer can reach it.
"""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm", ".json": "application/json", ".gz": "application/gzip"}

    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "credentialless")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        if any(part.startswith(".") for part in unquote(self.path.split("?")[0]).split("/") if part):
            self.send_error(404)  # never .env, .git or .venv
            return None
        return super().send_head()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", type=int, default=8501)
    a = ap.parse_args()
    print(f"drAIML: http://127.0.0.1:{a.port}")
    ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=str(Path(__file__).parent))).serve_forever()
