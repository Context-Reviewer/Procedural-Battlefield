"""Compact SVG with horizontal runs grouped by fill."""

from collections import defaultdict
from itertools import groupby


def svg(m):
    w, h = m["width"], m["height_cells"]
    paint = {}
    for key, color in (
        ("reserved", "#b6c9a6"),
        ("walls", "#26373a"),
        ("obstacles", "#576b68"),
        ("cover", "#aa7544"),
    ):
        paint.update((tuple(p), color) for p in m[key])

    def color(x, y):
        z = m["height"][y][x]
        fill = paint.get((x, y))
        if z and fill in (None, "#b6c9a6"):
            return (
                ["", "#94afa6", "#73978f", "#537c79", "#416864"]
                if z < 0
                else ["", "#d6ccac", "#c7b990", "#b7a77d", "#a59971"]
            )[abs(z)]
        return fill or "#e9e6d6"

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w * 12}" height="{h * 12}" role="img" aria-label="{m["profile"]} seed {m["seed"]}">'
    ]
    paths = defaultdict(list)
    for y in range(h):
        x = 0
        for fill, run in groupby(color(i, y) for i in range(w)):
            n = sum(1 for _ in run)
            paths[fill].append(f"M{x} {y}h{n}v1h-{n}z")
            x += n
    for fill, path in paths.items():
        out.append(
            f'<path fill="{fill}" shape-rendering="crispEdges" d="{"".join(path)}"/>'
        )
    for team, fill in (("blue", "#0063cb"), ("red", "#dd3f27")):
        for x, y in m["spawns"][team]:
            out.append(f'<circle fill="{fill}" cx="{x + 0.5}" cy="{y + 0.5}" r=".47"/>')
    return "\n".join(out + ["</svg>"])
