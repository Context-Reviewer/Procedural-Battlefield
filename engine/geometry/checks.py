"""Mesh checks and conservative grid-level movement diagnostics."""

from collections import defaultdict
from heapq import heappop, heappush
from math import atan2, ceil, degrees, floor, hypot, isfinite
from ..config import Config
from ..validation import connected, neighbors, validate
from .options import Options
from .surface import height


def inspect_meshes(meshes):
    finite = indices = nondegenerate = up = True
    max_grade = 0.0
    for mesh in meshes:
        vertices = mesh["vertices"]
        if not vertices or not mesh["faces"]:
            indices = False
        if not all(len(p) == 3 and all(map(isfinite, p)) for p in vertices):
            finite = False
            continue
        for face in mesh["faces"]:
            if len(face) != 3 or not all(
                type(i) is int and 0 <= i < len(vertices) for i in face
            ):
                indices = False
                continue
            a, b, c = face
            x, y, z = vertices[a]
            X, Y, Z = vertices[b]
            u, v, w = vertices[c]
            X, Y, Z = X - x, Y - y, Z - z
            u, v, w = u - x, v - y, w - z
            nx, ny, nz = Y * w - Z * v, Z * u - X * w, X * v - Y * u
            if nx * nx + ny * ny + nz * nz < 1e-16:
                nondegenerate = False
            if mesh["name"] == "Terrain":
                if ny <= 0:
                    up = False
                max_grade = max(max_grade, degrees(atan2(hypot(nx, nz), ny)))
    return dict(
        finite_vertices=finite,
        valid_indices=indices,
        nondegenerate=nondegenerate,
        terrain_faces_up=up,
    ), max_grade


def occupancy(scene, c):
    # Recompute the AABB of each 24-vertex solid instead of trusting metadata.
    meshes = {m["name"]: m for m in scene["meshes"]}
    buckets = defaultdict(list)
    blocked = set()
    valid = clear = True
    offsets = set()
    for asset in scene["assets"]:
        name = asset["mesh"]
        k = asset["first_vertex"]
        points = meshes[name]["vertices"][k : k + 24]
        offsets.add((name, k))
        xs, ys, zs = zip(*points)
        bounds = min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)
        x, y, z, X, Y, Z = bounds
        if not (
            -1 <= x < X <= 2 * c.width - 1 and -1 <= z < Z <= 2 * c.height - 1 and y < Y
        ):
            valid = False
            continue
        if tuple(asset["bounds"]) != bounds or len(points) != 24:
            valid = False
        for i in range(floor((x + 1) / 2), ceil((X + 1) / 2)):
            for j in range(floor((z + 1) / 2), ceil((Z + 1) / 2)):
                if name != "Trim":
                    blocked.add((i, j))
                for a, b, d, A, B, D in buckets[i, j]:
                    if a < X and x < A and b < Y and y < B and d < Z and z < D:
                        clear = False
                buckets[i, j].append(bounds)
    expected = {
        (name, k)
        for name, m in meshes.items()
        if name != "Terrain"
        for k in range(0, len(m["vertices"]), 24)
    }
    return (
        blocked,
        clear,
        valid and offsets == expected and len(offsets) == len(scene["assets"]),
    )


def distances(walk, starts, elevations, c):
    # Dijkstra from each team's nearest spawn to the middle lane at midfield.
    goal = {
        (x, y)
        for x in ((c.width - 1) // 2, c.width // 2)
        for row in {(c.lanes - 1) // 2, c.lanes // 2}
        for y in c.rows[row]
    }

    def shortest(sources):
        queue = []
        cost = {}
        for p in sources & walk:
            heappush(queue, (0.0, p))
            cost[p] = 0.0
        while queue:
            d, p = heappop(queue)
            if d > cost[p]:
                continue
            if p in goal:
                return round(d, 3)
            for q in neighbors(p):
                if q not in walk:
                    continue
                alt = d + hypot(2, elevations[p] - elevations[q])
                if alt < cost.get(q, float("inf")):
                    cost[q] = alt
                    heappush(queue, (alt, q))
        return None

    return {team: shortest(sources) for team, sources in starts.items()}


def regular_grid(mesh, n, res):
    """Only allow the grid topology used by height() for movement sampling."""
    vertices = mesh["vertices"]
    scale = 2 / res
    for i, (x, _, z) in enumerate(vertices):
        if (
            abs(x - ((i % n) * scale - 1)) > 1e-6
            or abs(z - ((i // n) * scale - 1)) > 1e-6
        ):
            return False
    faces = mesh["faces"]
    if len(faces) != 2 * (n - 1) * (len(vertices) // n - 1):
        return False
    for i in range(0, len(faces), 2):
        k = i // 2 + i // 2 // (n - 1)
        if tuple(faces[i]) != (k, k + n, k + 1) or tuple(faces[i + 1]) != (
            k + 1,
            k + n,
            k + n + 1,
        ):
            return False
    return True


def evaluate(m, scene):
    c = Config(**m["config"])
    o = Options(**scene["options"])
    meshes = scene["meshes"]
    checks, slope = inspect_meshes(meshes)
    checks["layout_valid"] = True
    metrics = {"max_slope_deg": round(slope, 5)}
    if not all(checks.values()):
        return checks, metrics
    n = c.width * o.resolution + 1
    vertices = meshes[0]["vertices"]
    checks["terrain_grid"] = meshes[0]["name"] == "Terrain" and len(vertices) == n * (
        c.height * o.resolution + 1
    )
    checks["terrain_grid"] = checks["terrain_grid"] and regular_grid(
        meshes[0], n, o.resolution
    )
    if not checks["terrain_grid"]:
        return checks, metrics
    blocked, clear, valid = occupancy(scene, c)
    walls = set(map(tuple, m["walls"]))
    checks.update(
        no_solid_intersections=clear,
        module_bounds=valid,
        layout_matches=walls == blocked,
        slopes=slope <= o.max_slope + 1e-6,
        triangle_budget=sum(len(mesh["faces"]) for mesh in meshes) <= o.triangle_budget,
        object_budget=len(scene["assets"]) + 1 <= o.object_budget,
    )
    # Include both intended and measured footprints so either form of blockage fails.
    solids = walls | blocked
    walk = {(x, y) for x in range(c.width) for y in range(c.height)} - solids
    if o.player_radius > 1:
        # Test a circular footprint against neighboring 2x2 cell squares.
        directions = [
            (i, j)
            for i in (-1, 0, 1)
            for j in (-1, 0, 1)
            if hypot(i, j) < o.player_radius
        ]
        walk -= {(x + i, y + j) for x, y in solids for i, j in directions}
    starts = {team: set(map(tuple, points)) for team, points in m["spawns"].items()}
    reachable = connected(tuple(m["spawns"]["blue"][0]), walk)
    gates = []
    for team in ("blue", "red"):
        blue = team == "blue"
        local = {p for p in walk if (p[0] <= 8 if blue else p[0] >= c.width - 9)}
        inside = connected(tuple(m["spawns"][team][0]), local)
        gates.append(
            sum(
                any(
                    (8 if blue else c.width - 9, y) in inside
                    and (9 if blue else c.width - 10, y) in reachable
                    for y in range(a - 1, b + 2)
                )
                for a, b in c.rows
            )
        )
    reserved = set(map(tuple, m["reserved"]))
    levels = {p: height(vertices, n, o.resolution, 2 * p[0], 2 * p[1]) for p in walk}
    travel = distances(walk, starts, levels, c)
    cover = m["cover"]
    left = sum(x < c.width / 2 for x, y in cover)
    halves = [left, len(cover) - left]
    metrics.update(travel_m=travel, cover_cells_by_half=halves, viable_exits=gates)
    checks.update(
        movement_clearance=reserved <= walk,
        routes_clear=reserved.isdisjoint(solids),
        connected_space=bool(walk) and reachable == walk,
        spawn_accessible=all(points <= reachable for points in starts.values()),
        multiple_exits=min(gates) >= 2,
        cover_distribution=len(cover) < 16 or min(halves) >= len(cover) * 0.1,
        travel_comparable=all(travel.values())
        and max(travel.values()) <= 1.6 * min(travel.values()),
    )
    return checks, metrics


def validate_geometry(layout, scene):
    """Re-evaluate mutable geometry rather than trusting stored statistics."""
    try:
        checks = evaluate(layout, scene)[0]
        checks["layout_valid"] = all(validate(layout).values())
        return checks
    except (KeyError, ValueError, IndexError, TypeError, OverflowError):
        return {"valid_scene": False}
