import os
import threading
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from nrg_nexus.generation.ollama import OllamaProvider

paths = []
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        paths.append(self.path)
        self.send_response(302 if self.path == "/redirect" else 200)
        if self.path == "/redirect":
            self.send_header("Location", "/must-not-follow")
        self.end_headers()
    def log_message(self, *_):
        pass

with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        os.environ[key] = origin
    os.environ["NO_PROXY"] = ""
    provider = OllamaProvider()
    assert provider.health()["model_found"]
    assert not paths, paths
    print("Real Ollama health passed without hitting the configured proxy.")
    try:
        provider._opener.open(f"{origin}/redirect", timeout=5)
    except urllib.error.HTTPError as exc:
        assert exc.code == 302
    else:
        raise AssertionError("Redirect was followed")
    assert paths == ["/redirect"], paths
    print("Real HTTP 302 reached the caller without a second request.")
    server.shutdown()
