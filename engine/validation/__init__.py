"""Grid traversal inherited from v0.1.0."""

import collections
from ..config import Config


def neighbors(p):
    x, y = p
    return ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))


def connected(start, allowed):
    if start not in allowed:
        return set()
    seen = {start}
    q = collections.deque([start])
    while q:
        for n in neighbors(q.popleft()):
            if n in allowed and n not in seen:
                seen.add(n)
                q.append(n)
    return seen


def line(a, b):
    # Conservative grid traversal: include both corner-adjacent cells on ties.
    x, y = a
    X, Y = b
    dx = X - x
    dy = Y - y
    nx, ny = abs(dx), abs(dy)
    sx = 1 if dx > 0 else -1
    sy = 1 if dy > 0 else -1
    ix = iy = 0
    yield x, y
    while ix < nx or iy < ny:
        lhs = (1 + 2 * ix) * ny
        rhs = (1 + 2 * iy) * nx
        if lhs == rhs:
            yield x + sx, y
            yield x, y + sy
            x += sx
            y += sy
            ix += 1
            iy += 1
        elif lhs < rhs:
            x += sx
            ix += 1
        else:
            y += sy
            iy += 1
        yield x, y


def validate(m):
    """Recompute checks from geometry, including JSON-decoded layouts."""
    try:
        return _validate(m, Config(**m["config"]))
    except (TypeError, ValueError, IndexError, KeyError):
        return {"valid_schema": False}


def _validate(m, c):
    w, h = c.width, c.height
    walls, cover, blocks, routes = (
        set(map(tuple, m[k])) for k in ("walls", "cover", "obstacles", "reserved")
    )
    blue, red = ([tuple(p) for p in m["spawns"][team]] for team in ("blue", "red"))
    links = m["crosslinks"]
    z = m["height"]
    grid = {(x, y) for x in range(w) for y in range(h)}
    walk = grid - walls
    reached = connected(blue[0], walk)

    def rotated(points):
        return set(map(c.rotate, points))

    gates = c.gates()

    def intact(shell):
        for edge in (2, 3):
            perimeter = {
                (x, y)
                for x in range(1, 9)
                for y in range(edge, h - edge)
                if x in (1, 8) or y in (edge, h - 1 - edge)
            }
            if perimeter - gates <= shell:
                return True
        return False

    def local(points):
        inside = {p for p in walk if p[0] <= 8}
        if points == red:
            inside = {p for p in walk if p[0] >= w - 9}
        return connected(points[0], inside)

    def blocked(a, b):
        return any(p in walls for p in line(a, b))

    def lane(a, b):
        band = {
            (x, y)
            for x in range(8, w - 8)
            for y in range(a - 2, b + 3)
            if (x, y) in routes and (x, y) in walk
        }
        return (w - 9, a) in connected((8, a), band)

    cap1, cap2 = c.budgets()
    height_ok = len(z) == h and all(
        len(row) == w
        and all(type(v) is int and abs(v) <= (c.terrain + 24) // 25 for v in row)
        for row in z
    )
    return dict(
        dimensions=(m["width"], m["height_cells"], m["profile"]) == (w, h, c.profile)
        and walls <= grid
        and height_ok,
        boundary_closed=c.boundary() <= walls,
        density_budgets=len(cover) <= cap1
        and len(blocks) <= cap2
        and cover.isdisjoint(blocks)
        and (cover | blocks) <= walls
        and all(9 <= x < w - 9 for x, y in cover | blocks),
        symmetry_mode=not c.symmetric
        or (
            height_ok
            and all(rotated(s) == s for s in (walls, cover, blocks, routes))
            and rotated(blue) == set(red)
            and z == [row[::-1] for row in reversed(z)]
        ),
        spawns_valid=all(
            len(set(team)) == len(team) == 3
            and all(x == 3 and 3 < y < h - 4 for x, y in team)
            for team in (blue, list(map(c.rotate, red)))
        )
        and set(blue + red) <= walk,
        all_walkable_connected=reached == walk,
        reserved_routes_clear=routes <= walk and (gates | rotated(gates)) <= routes,
        lane_bands=all(lane(a, b) for a, b in c.rows),
        fortifications=intact(walls) and intact(rotated(walls)),
        protected_exits=gates <= local(blue)
        and rotated(gates) <= local(red)
        and all(
            blocked(p, g)
            for team, doors in ((blue, gates), (red, rotated(gates)))
            for p in team
            for g in doors
        ),
        opposing_spawns_screened=all(blocked(p, q) for p in blue for q in red),
        crosslinks_clear=len(set(links)) >= 2
        and all(
            9 <= x < w - 9
            and all((x, y) in walk and (x, y) in routes for y in range(4, h - 4))
            for x in links
        ),
    )
