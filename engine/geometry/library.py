"""Original procedural box modules. Local axes align with world axes."""

from dataclasses import dataclass
from random import Random
import re
from math import isfinite


@dataclass(frozen=True)
class Module:
    identifier: str
    color: str
    height: float
    inset: float = 0.0
    source: str = "Procedural Battlefield"
    license: str = "MIT"

    def __post_init__(self):
        if not self.identifier or not re.fullmatch("#[a-fA-F0-9]{6}", self.color):
            raise ValueError("Invalid asset identifier or color")
        if (
            not isfinite(self.height)
            or not 0 < self.height <= 20
            or not 0 <= self.inset < 0.5
        ):
            raise ValueError("Invalid asset height or inset")


DEFAULT_LIBRARY = {
    "Walls": Module("fort.wall", "#797b72", 3.2),
    "Barricades": Module("field.barricade", "#bb8248", 1, 0.08),
    "Structures": Module("industrial.block", "#537077", 3.8, 0.09),
    "Trim": Module("module.cap", "#d8c5a2", 0.32, 0.2),
}


def box(mesh, bounds):
    x, y, z, X, Y, Z = bounds
    points = (
        (x, y, z),
        (X, y, z),
        (X, Y, z),
        (x, Y, z),
        (x, y, Z),
        (X, y, Z),
        (X, Y, Z),
        (x, Y, Z),
    )
    for face in (
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 4, 7, 3),
        (1, 2, 6, 5),
        (3, 7, 6, 2),
        (0, 1, 5, 4),
    ):
        k = len(mesh["vertices"])
        mesh["vertices"].extend(points[i] for i in face)
        mesh["faces"].extend(((k, k + 1, k + 2), (k, k + 2, k + 3)))


def plots(c, cells):
    # Merge neighboring cells into short runs without changing occupancy.
    pending = {p for p in cells if not c.symmetric or p <= c.rotate(p)}
    for x, z in sorted(pending):
        if (x, z) not in pending:
            continue
        w = d = 1
        while w < 4 and (x + w, z) in pending:
            w += 1
        while d < 4 and all((x + i, z + d) in pending for i in range(w)):
            d += 1
        pending.difference_update((x + i, z + j) for i in range(w) for j in range(d))
        group = [(x, z, w, d)]
        other = (c.width - x - w, c.height - z - d, w, d)
        if c.symmetric and other != group[0]:
            group.append(other)
        yield group


def structures(m, c, o, ground, library):
    if (
        set(library) != set(DEFAULT_LIBRARY)
        or len({spec.identifier for spec in library.values()}) != 4
    ):
        raise ValueError("Supply one distinct module for each required role")
    meshes = {
        k: dict(name=k, color=library[k].color, vertices=[], faces=[])
        for k in DEFAULT_LIBRARY
    }
    assets = []

    def add(role, bounds):
        mesh = meshes[role]
        spec = library[role]
        assets.append(
            dict(
                id=len(assets),
                asset_id=spec.identifier,
                mesh=role,
                first_vertex=len(mesh["vertices"]),
                bounds=bounds,
                source=spec.source,
                license=spec.license,
            )
        )
        box(mesh, bounds)

    cover = set(map(tuple, m["cover"]))
    blocks = set(map(tuple, m["obstacles"]))
    walls = set(map(tuple, m["walls"])) - cover - blocks
    r = o.resolution
    stride = c.width * r + 1
    rng = Random(f"modules:{m['seed']}")
    for role, cells in (
        ("Walls", walls),
        ("Barricades", cover),
        ("Structures", blocks),
    ):
        spec = library[role]
        for group in plots(c, cells):
            detailed = rng.randrange(100) < o.structure_density
            for x, z, w, d in group:
                levels = [
                    ground[j * stride + i][1]
                    for j in range(z * r, (z + d) * r + 1)
                    for i in range(x * r, (x + w) * r + 1)
                ]
                a, b = 2 * x - 1 + spec.inset, 2 * z - 1 + spec.inset
                A, B = 2 * (x + w) - 1 - spec.inset, 2 * (z + d) - 1 - spec.inset
                h = spec.height
                if role == "Barricades":
                    h *= o.cover_height
                if role == "Structures" and not detailed:
                    h *= 0.55
                y = max(levels) + h
                add(role, (a, min(levels) - 0.1, b, A, y, B))
                if detailed and role != "Barricades":
                    trim = library["Trim"]
                    for tier in range(o.complexity):
                        pad = min(trim.inset * (tier + 1), 0.4 * min(A - a, B - b))
                        add(
                            "Trim",
                            (a + pad, y, b + pad, A - pad, y + trim.height, B - pad),
                        )
                        y += trim.height
    return [mesh for mesh in meshes.values() if mesh["faces"]], assets
