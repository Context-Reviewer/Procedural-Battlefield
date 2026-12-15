import argparse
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
        m = generate(args.seed, c)
    except (ValueError, GenerationError) as exc:
        parser.error(str(exc))
    args.out.mkdir(parents=True, exist_ok=True)
    stem = args.out / f"{c.profile}-{args.seed}"
    stem.with_suffix(".json").write_text(json.dumps(m), encoding="utf8")
    stem.with_suffix(".svg").write_text(svg(m), encoding="utf8")
    print(
        json.dumps(
            dict(
                config=m["config"],
                attempt=m["attempt"],
                checks=m["checks"],
                output=str(stem),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())
