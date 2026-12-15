import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from engine import Config, PRESETS, generate
from engine.config import WEIGHTS
from engine.export import svg
from engine.generation import GenerationError


class Handler(BaseHTTPRequestHandler):
    def send(self, status, mime, body):
        data = body.encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/":
            page = Path(__file__).with_name("index.html").read_text(encoding="utf8")
            return self.send(
                200, "text/html", page.replace("__PRESETS__", json.dumps(PRESETS))
            )
        if url.path != "/layout":
            return self.send_error(404)
        try:
            params = {
                k: v[0] for k, v in parse_qs(url.query, max_num_fields=16).items()
            }
            seed = int(params.pop("seed", "42"))
            if abs(seed) > 2**53 - 1:
                raise ValueError("Seed outside browser integer range")
            for k in ("width", "height", "lanes", *WEIGHTS):
                if k in params:
                    params[k] = int(params[k])
            mode = params.pop("mode", "symmetric")
            if mode not in ("symmetric", "asymmetric"):
                raise ValueError("Invalid mode")
            m = generate(seed, Config(symmetric=mode == "symmetric", **params))
            self.send(200, "application/json", json.dumps(dict(layout=m, svg=svg(m))))
        except (ValueError, TypeError, GenerationError) as exc:
            self.send(400, "text/plain", str(exc))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8042)
    with ThreadingHTTPServer(
        ("127.0.0.1", parser.parse_args().port), Handler
    ) as server:
        print(f"Studio at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
