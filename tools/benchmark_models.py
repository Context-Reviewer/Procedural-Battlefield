"""Run as python -m tools.benchmark_models. Writes to ignored output/."""

from pathlib import Path
from time import perf_counter
import json
from engine import PRESETS, PROFILES, Config, generate
from engine.geometry import build
from engine.export.models import glb, obj, metadata


def main():
    folder = Path("output/benchmark")
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for size, (w, h) in PRESETS.items():
        for profile in PROFILES:
            layout = generate(42, Config(w, h, profile=profile))
            start = perf_counter()
            scene = build(layout)
            built = perf_counter()
            if not all(scene["checks"].values()):
                raise ValueError(scene["checks"])
            stem = f"{size}-{profile}"
            binary = glb(scene)
            encoded = perf_counter()
            model, material = obj(scene, stem)
            done = perf_counter()
            (folder / (stem + ".glb")).write_bytes(binary)
            (folder / (stem + ".obj")).write_bytes(model.encode())
            (folder / (stem + ".mtl")).write_bytes(material.encode())
            (folder / (stem + ".metadata.json")).write_text(
                json.dumps(metadata(layout, scene)), encoding="utf8"
            )
            results.append(
                dict(
                    size=size,
                    profile=profile,
                    **scene["stats"],
                    build_ms=round(1000 * (built - start), 2),
                    glb_ms=round(1000 * (encoded - built), 2),
                    obj_ms=round(1000 * (done - encoded), 2),
                    glb_bytes=len(binary),
                    obj_mtl_bytes=len(model) + len(material),
                )
            )
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
