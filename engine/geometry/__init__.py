"""Build renderable mesh groups and spatial diagnostics for v2 layouts."""

from dataclasses import asdict
from ..config import Config
from ..validation import validate
from .options import Options
from .library import DEFAULT_LIBRARY, Module, structures
from .surface import paths, terrain, height
from .checks import evaluate, validate_geometry

__all__ = ["Options", "build", "DEFAULT_LIBRARY", "Module", "validate_geometry"]


def build(layout, options=Options(), library=DEFAULT_LIBRARY):
    if not all(validate(layout).values()) or layout.get("cell_m") != 2:
        raise ValueError("Expected a valid two-metre v2 layout")
    c = Config(**layout["config"])
    routes = list(paths(layout, c))
    ground = terrain(layout, c, options, routes)
    vertices = ground["vertices"]

    def at(x, z):
        r = options.resolution
        return (x, height(vertices, c.width * r + 1, r, x, z), z)

    spawns = {
        team: [at(2 * x, 2 * z) for x, z in cells]
        for team, cells in layout["spawns"].items()
    }
    lanes = [[at(x, z) for x, z in route] for route in routes]
    modules, assets = structures(layout, c, options, vertices, library)
    meshes = [ground, *modules]
    v = sum(len(m["vertices"]) for m in meshes)
    t = sum(len(m["faces"]) for m in meshes)
    stats = dict(
        vertices=v,
        triangles=t,
        objects=len(assets) + 1,
        materials=len(set(m["color"] for m in meshes)),
        bytes=24 * v + 12 * t,
    )
    scene = dict(
        meshes=meshes,
        stats=stats,
        assets=assets,
        spawns=spawns,
        lanes=lanes,
        options=asdict(options),
    )
    scene["checks"], scene["metrics"] = evaluate(layout, scene)
    return scene
