import base64
import io
import json
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from engine import generate, Config
from engine.geometry import build
from engine.export.models import glb, obj, metadata
from studio.__main__ import Handler, ThreadingHTTPServer


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layout = generate(72, Config(profile="trench"))
        cls.scene = build(cls.layout)

    def test_binary_and_replay(self):
        binary = glb(self.scene)
        self.assertEqual(binary, glb(build(json.loads(json.dumps(self.layout)))))
        magic, version, length, n, chunk = struct.unpack_from("<4sIII4s", binary)
        self.assertEqual(
            (magic, version, length, chunk), (b"glTF", 2, len(binary), b"JSON")
        )
        doc = json.loads(binary[20 : 20 + n])
        self.assertEqual(doc["buffers"][0]["byteLength"], len(binary) - 28 - n)
        self.assertEqual(doc["asset"]["version"], "2.0")
        for view in doc["bufferViews"]:
            self.assertEqual(view["byteOffset"] % 4, 0)
        faces = 0
        for mesh in doc["meshes"]:
            prim = mesh["primitives"][0]
            v, norm = (
                doc["accessors"][prim["attributes"][a]] for a in ("POSITION", "NORMAL")
            )
            self.assertEqual(v["count"], norm["count"])
            faces += doc["accessors"][prim["indices"]]["count"] // 3
        self.assertEqual(faces, self.scene["stats"]["triangles"])

    def test_obj(self):
        text, mtl = obj(self.scene, "demo")
        self.assertIn("mtllib demo.mtl", text)
        self.assertEqual(text.count("\nf "), self.scene["stats"]["triangles"])
        self.assertEqual(text.count("\nvn "), self.scene["stats"]["vertices"])
        self.assertEqual(text.count("usemtl "), mtl.count("newmtl "))
        self.assertIn("newmtl Terrain", mtl)

    def test_bad_mesh(self):
        for point in [(0, 0, 0), (0, float("nan"), 0)]:
            scene = {
                "meshes": [
                    dict(
                        name="Test",
                        color="#ffffff",
                        vertices=[(0, 0, 0), (1, 0, 0), point],
                        faces=[(0, 1, 2)],
                    )
                ]
            }
            with self.assertRaises(ValueError):
                glb(scene)
            with self.assertRaises(ValueError):
                obj(scene, "test")

    def test_cli_batch_and_budget(self):
        with tempfile.TemporaryDirectory() as temp:
            args = [
                sys.executable,
                "-m",
                "engine",
                "--models",
                "both",
                "--count",
                "2",
                "--size",
                "small",
                "--out",
                temp,
            ]
            subprocess.run(args, check=True, capture_output=True)
            for ext in ("glb", "obj", "mtl", "metadata.json"):
                self.assertEqual(len(list(Path(temp).glob("*." + ext))), 2)
            result = subprocess.run(
                args + ["--triangle-budget", "1", "--seed", "99"], capture_output=True
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(list(Path(temp).glob("*99.*")))

    def test_browser_api(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)

        def get(path):
            with urlopen(
                f"http://127.0.0.1:{server.server_port}/" + path, timeout=10
            ) as response:
                return response.read()

        query = "?profile=trench&seed=72"
        payload = json.loads(get("layout" + query))
        self.assertEqual(base64.b64decode(payload["glb"]), glb(self.scene))
        self.assertEqual(
            payload["metadata"],
            json.loads(json.dumps(metadata(self.layout, self.scene))),
        )
        with zipfile.ZipFile(io.BytesIO(get("obj" + query))) as archive:
            self.assertIn("trench-72.mtl", archive.namelist())
        with self.assertRaises(HTTPError) as error:
            get("layout?resolution=0")
        self.assertEqual(error.exception.code, 400)
