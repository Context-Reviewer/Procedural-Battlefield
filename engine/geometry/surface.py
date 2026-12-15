"""Generate one continuous indexed height field. Coordinates are metres."""

from math import hypot, radians, sqrt, tan, ceil
from random import Random
from ..validation import neighbors


def paths(m, c):
    reserved = set(map(tuple, m["reserved"]))
    for a, b in c.rows:
        row = []
        for x in range(8, c.width - 8):
            ys = [y for y in range(a - 2, b + 3) if (x, y) in reserved]
            row.append((2 * x, min(ys) + max(ys)))
        yield row
    for x in m["crosslinks"]:
        yield [(2 * x, 2 * y) for y in range(4, c.height - 4)]


def basins(m):
    # Collapse tied local minima into one basin each.
    grid = m["height"]
    seen = set()
    for y, row in enumerate(grid):
        for x, z in enumerate(row):
            if z >= 0 or (x, y) in seen:
                continue
            group = [(x, y)]
            seen.add((x, y))
            minimal = True
            for p in group:
                for i, j in neighbors(p):
                    if not (0 <= j < len(grid) and 0 <= i < len(row)):
                        continue
                    if grid[j][i] < z:
                        minimal = False
                    if grid[j][i] == z and (i, j) not in seen:
                        group.append((i, j))
                        seen.add((i, j))
            if minimal:
                xs, ys = zip(*group)
                yield min(xs) + max(xs), min(ys) + max(ys), -z


def relief(m, c, o, routes):
    data = [[float(max(0, z)) for z in row] for row in m["height"]]
    if c.profile == "crater":
        radius = o.crater_diameter / 2
        r = ceil(0.7 * radius)
        for cx, cz, depth in basins(m):
            for j in range(max(0, cz // 2 - r), min(c.height, cz // 2 + r + 1)):
                for i in range(max(0, cx // 2 - r), min(c.width, cx // 2 + r + 1)):
                    d = hypot(2 * i - cx, 2 * j - cz) / radius
                    if d < 1:
                        data[j][i] = min(
                            data[j][i], -o.crater_depth * depth / 3 * (1 - d * d)
                        )
                    elif data[j][i] >= 0 and d < 1.4:
                        data[j][i] = max(
                            data[j][i],
                            o.crater_depth * depth / 18 * (1 - abs(d - 1.2) / 0.2),
                        )
    elif c.profile == "trench" and c.environment:
        half = o.trench_width / 2
        depth = -o.trench_depth * min(map(min, m["height"])) / 2
        for path in routes:
            vertical = path[0][0] == path[-1][0]
            for x, z in path:
                if not 18 <= x <= 2 * (c.width - 10):
                    continue
                for offset in range(-5, 6):
                    i, j = (
                        (x // 2 + offset, z // 2)
                        if vertical
                        else (x // 2, z // 2 + offset)
                    )
                    if not 0 <= j < c.height:
                        continue
                    d = abs(2 * i - x if vertical else 2 * j - z) - half
                    if d < 2:
                        data[j][i] = min(data[j][i], -depth * min(1, 1 - d / 2))
                    elif data[j][i] >= 0:
                        data[j][i] = max(
                            data[j][i], depth * 0.25 * max(0, 1 - abs(d - 3) / 2)
                        )
    return data


def limit_grade(data, n, delta):
    # Separable distance transforms compute lower and upper Lipschitz
    # envelopes. Averaging prevents a one-sided bias against hills or pits.
    lower = data.copy()
    upper = data.copy()
    for stride in (1, n):
        for direction in (stride, -stride):
            indices = (
                range(stride, len(data))
                if direction > 0
                else range(len(data) - stride - 1, -1, -1)
            )
            for i in indices:
                j = i - direction
                if stride == 1 and i // n != j // n:
                    continue
                lower[i] = min(lower[i], lower[j] + delta)
                upper[i] = max(upper[i], upper[j] - delta)
    return [(a + b) / 2 for a, b in zip(lower, upper)]


def terrain(m, c, o, routes):
    s = 2 / o.resolution
    n = c.width * o.resolution + 1
    rows = c.height * o.resolution + 1
    data = [0.0] * (n * rows)
    if c.terrain and o.elevation:
        grid = relief(m, c, o, routes)
        rng = Random(f"terrain3:{m['seed']}")
        for j in range(rows):
            y = min(c.height - 1, max(0, (j * s - 1) / 2))
            a, b = int(y), min(int(y) + 1, c.height - 1)
            for i in range(n):
                x = min(c.width - 1, max(0, (i * s - 1) / 2))
                left, right = int(x), min(int(x) + 1, c.width - 1)
                u = (1 - x + left) * grid[a][left] + (x - left) * grid[a][right]
                v = (1 - x + left) * grid[b][left] + (x - left) * grid[b][right]
                data[j * n + i] = o.elevation * (
                    (1 - y + a) * u
                    + (y - a) * v
                    + rng.uniform(-o.roughness, o.roughness)
                )
        mid = len(data) // 2
        if c.symmetric:
            data[-mid:] = data[:mid][::-1]
        data = limit_grade(data, n, s * tan(radians(o.max_slope)) / sqrt(2))
        if c.symmetric:
            data[-mid:] = data[:mid][::-1]
    vertices = [((i % n) * s - 1, h, (i // n) * s - 1) for i, h in enumerate(data)]
    faces = []
    for j in range(rows - 1):
        for i in range(n - 1):
            k = j * n + i
            faces.extend(((k, k + n, k + 1), (k + 1, k + n, k + n + 1)))
    return dict(name="Terrain", color="#8f9e6d", vertices=vertices, faces=faces)


def height(vertices, n, res, x, z):
    """Triangle interpolation using the same diagonal as the indexed mesh."""
    u, v = (x + 1) * res / 2, (z + 1) * res / 2
    a, b = int(u), int(v)
    k = b * n + a
    u, v = u - a, v - b
    if u + v <= 1:
        return (
            vertices[k][1] * (1 - u - v)
            + vertices[k + 1][1] * u
            + vertices[k + n][1] * v
        )
    return (
        vertices[k + n + 1][1] * (u + v - 1)
        + vertices[k + 1][1] * (1 - v)
        + vertices[k + n][1] * (1 - u)
    )
