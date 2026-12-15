import argparse
import base64
from dataclasses import asdict, fields
from engine.geometry import Options, build
from engine.export.models import bundle, glb, metadata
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
        data = body if isinstance(body, bytes) else body.encode("utf8")
        self.send_response(status)
        self.send_header(
            "Content-Type",
            mime if isinstance(body, bytes) else mime + "; charset=utf-8",
        )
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
        if url.path in ("/studio.css", "/viewer.js", "/editor.js", "/three-vendor.js"):
            file = Path(__file__).with_name(url.path[1:])
            return self.send(
                200,
                "text/css" if file.suffix == ".css" else "text/javascript",
                file.read_bytes(),
            )
        if url.path == "/options":
            return self.send(200, "application/json", json.dumps(asdict(Options())))
        if url.path not in ("/layout", "/obj"):
            return self.send_error(404)
        try:
            params = {
                k: v[0] for k, v in parse_qs(url.query, max_num_fields=48).items()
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
            options = Options(
                **{
                    f.name: f.type(params.pop(f.name))
                    for f in fields(Options)
                    if f.name in params
                }
            )
            m = generate(seed, Config(symmetric=mode == "symmetric", **params))
            scene = build(m, options)
            if url.path == "/obj":
                return self.send(200, "application/zip", bundle(m, scene))
            payload = dict(
                layout=m,
                svg=svg(m),
                metadata=metadata(m, scene),
                glb=base64.b64encode(glb(scene)).decode(),
            )
            self.send(200, "application/json", json.dumps(payload, allow_nan=False))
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
