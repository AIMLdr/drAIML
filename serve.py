"""Run drAIML on this computer: python3 serve.py, then open http://127.0.0.1:8501

A plain file server for this folder with the two headers Bonsai's threads need. Only this computer can reach it.
It also passes questions on to Ollama cloud, which does not accept them from a web page. It keeps and logs none of them.
"""
import argparse
import json
import urllib.error
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote


RELAY = "/relay/ollama/"
UPSTREAM = "https://ollama.com/v1/"
PATHS = {"POST": ("chat/completions",), "GET": ("models",)}   # nothing else is passed on
LARGEST = 2_000_000


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".mjs": "text/javascript",
                      ".wasm": "application/wasm", ".json": "application/json", ".gz": "application/gzip"}

    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "credentialless")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def _relay(self):
        """Pass one call to Ollama cloud with the key the page sent. Only this page may ask: another site, or a name
        pointed at this computer, is refused."""
        host, origin, port = self.headers.get("Host", ""), self.headers.get("Origin"), self.server.server_address[1]
        ours = {f"127.0.0.1:{port}", f"localhost:{port}"}
        path = self.path.split("?")[0].removeprefix(RELAY)
        if host not in ours or (origin and origin.removeprefix("http://") not in ours) or self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
            return self._say(403, {"error": "only drAIML on this computer may use this"})
        if path == "health":
            return self._say(200, {"relay": "ollama"})
        key, size = self.headers.get("Authorization", ""), int(self.headers.get("Content-Length") or 0)
        if path.removeprefix("v1/") not in PATHS.get(self.command, ()) or not path.startswith("v1/"):
            return self._say(404, {"error": "not passed on"})
        if not key.startswith("Bearer ") or size > LARGEST:
            return self._say(401 if size <= LARGEST else 413, {"error": "an Ollama API key is needed" if size <= LARGEST else "too long"})
        req = urllib.request.Request(UPSTREAM + path.removeprefix("v1/"), data=self.rfile.read(size) if self.command == "POST" else None, method=self.command,
                                     headers={"Authorization": key, "Content-Type": "application/json", "Accept": self.headers.get("Accept", "*/*"), "User-Agent": "drAIML"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                self.send_response(r.status)
                self.send_header("Content-Type", r.headers.get("Content-Type", "application/json"))
                self.end_headers()
                while chunk := r.read1(16384):
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except urllib.error.HTTPError as e:
            self._say(e.code, e.read()[:4000])
        except (BrokenPipeError, ConnectionResetError):
            pass                                                       # the person left the page
        except OSError as e:
            self._say(502, {"error": f"Ollama cloud could not be reached ({type(e).__name__})"})

    def _say(self, code, body):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if self.path.startswith(RELAY):
            return self._relay()
        self.send_error(405)

    def do_GET(self):
        if self.path.startswith(RELAY):
            return self._relay()
        super().do_GET()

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
