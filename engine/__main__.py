import argparse
from dataclasses import fields
from .geometry import Options, build
from .export.models import write_models
import json
from pathlib import Path
from . import Config, PRESETS, PROFILES, generate
from .batch import batch
from .config import WEIGHTS
from .export import svg
from .generation import GenerationError


def main():
    parser = argparse.ArgumentParser(
        description="Export a layout or benchmark a mixed batch."
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--batch", type=int, metavar="COUNT", help="Mixed workload using only --seed"
    )
    parser.add_argument("--size", choices=PRESETS, default="medium")
    parser.add_argument("--profile", choices=PROFILES, default="obstacle")
    parser.add_argument("--asymmetric", action="store_true")
    parser.add_argument("--out", type=Path, default=Path("output"))
    for key in ("width", "height", "lanes", *WEIGHTS):
        parser.add_argument(
            "--" + key,
            type=int,
            default=None if key in ("width", "height") else getattr(Config, key),
        )
    parser.add_argument(
        "--models",
        choices=["glb", "obj", "both"],
        help="Also write 3D models and metadata",
    )
    parser.add_argument(
        "--count", type=int, default=1, help="Consecutive seeds to export"
    )
    for f in fields(Options):
        parser.add_argument(
            "--" + f.name.replace("_", "-"),
            type=f.type,
            default=f.default,
            help=f"{f.metadata['min']} to {f.metadata['max']} (default {f.default})",
        )
    args = parser.parse_args()
    try:
        if args.batch is not None:
            result = batch(args.batch, args.seed)
            print(json.dumps(result, indent=2))
            return int(bool(result["exhausted"]))
        w, h = PRESETS[args.size]
        c = Config(
            w if args.width is None else args.width,
            h if args.height is None else args.height,
            args.lanes,
            not args.asymmetric,
            args.profile,
            **{k: getattr(args, k) for k in WEIGHTS},
        )
        if args.count < 1:
            parser.error("--count must be positive")
        options = Options(**{f.name: getattr(args, f.name) for f in fields(Options)})
        args.out.mkdir(parents=True, exist_ok=True)
        failed = 0
        for seed in range(args.seed, args.seed + args.count):
            try:
                m = generate(seed, c)
                stem = args.out / f"{c.profile}-{seed}"
                info = dict(
                    config=m["config"],
                    attempt=m["attempt"],
                    checks=m["checks"],
                    output=str(stem),
                )
                if args.models:
                    scene = build(m, options)
                    info.update(geometry_checks=scene["checks"], stats=scene["stats"])
                    if not all(scene["checks"].values()):
                        failed += 1
                        print(json.dumps(dict(info, rejected=True)))
                        continue
                    write_models(
                        stem,
                        m,
                        scene,
                        ("glb", "obj") if args.models == "both" else [args.models],
                    )
                stem.with_suffix(".json").write_text(json.dumps(m), encoding="utf8")
                stem.with_suffix(".svg").write_text(svg(m), encoding="utf8")
                print(json.dumps(info))
            except GenerationError as exc:
                print(json.dumps(dict(seed=seed, error=str(exc))))
                failed += 1
        return int(bool(failed))
    except (ValueError, GenerationError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
