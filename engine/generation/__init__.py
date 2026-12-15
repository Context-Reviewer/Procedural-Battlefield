import random
from dataclasses import asdict
from ..config import Config
from ..terrain import relief
from ..validation import validate


def fort(c, rng):
    h = c.height
    edge = rng.choice((2, 3))
    screen = rng.choice((5, 6))
    margin = rng.randint(5, 7)
    walls = {
        (x, y)
        for x in range(1, 9)
        for y in range(edge, h - edge)
        if x in (1, 8) or y in (edge, h - 1 - edge)
    }
    walls -= c.gates()
    walls.update((screen, y) for y in range(margin, h - margin))
    center = h // 2 + rng.choice((-1, 0, 1))
    return walls, [(3, y) for y in range(center - 1, center + 2)]


def corridors(c, rng):
    def half(stop):
        cells = c.gates()
        for a, b in c.rows:
            offset = 0
            for x in range(9, stop):
                new = (
                    0
                    if x >= stop - 3
                    else max(-1, min(1, offset + rng.choice((-1, 0, 0, 1))))
                )
                cells.update(
                    (x, y)
                    for y in range(a + min(offset, new) - 1, b + max(offset, new) + 2)
                )
                offset = new
        return cells

    left = half((c.width + 1) // 2)
    right = left if c.symmetric else half(c.width // 2)
    routes = left | set(map(c.rotate, right))

    def link():
        return rng.randrange(12, c.width // 2 - 2)

    x = link()
    links = [x, c.width - 1 - (x if c.symmetric else link())]
    routes.update((x, y) for x in links for y in range(4, c.height - 4))
    return routes, links


def scatter(c, routes, rng):
    # Sample spaced plots. Keep a walkable strip between neighboring plots.
    plots = [
        (x, y)
        for x in range(10, c.width // 2 - 1 if c.symmetric else c.width - 11, 3)
        for y in range(2, c.height - 3, 3)
    ]
    rng.shuffle(plots)
    cover, blocks = set(), set()
    cover_cap, block_cap = c.budgets()

    def footprint(piece):
        return piece | set(map(c.rotate, piece)) if c.symmetric else piece

    for x, y in plots:
        piece = footprint({(x + i, y + j) for i in range(2) for j in range(2)})
        if len(blocks) + len(piece) > block_cap:
            break
        if piece.isdisjoint(routes):
            blocks.update(piece)

    # Revisit partial plots beside routes where a full obstacle could not fit.
    occupied = routes | blocks
    rng.shuffle(plots)
    for x, y in plots:
        if len(cover) >= cover_cap:
            break
        options = [{(x + i, y), (x + i, y + 1)} for i in range(2)]
        options.extend({(x, y + j), (x + 1, y + j)} for j in range(2))
        rng.shuffle(options)
        for option in options:
            piece = footprint(option)
            if len(cover) + len(piece) <= cover_cap and piece.isdisjoint(occupied):
                cover.update(piece)
                break
    return cover, blocks


def candidate(seed, c, attempt=0):
    def stream(name):
        return random.Random(f"v2:{seed}:{attempt}:{name}")

    rng = stream("fort")
    left, blue = fort(c, rng)
    right, red = (left, blue) if c.symmetric else fort(c, rng)
    routes, links = corridors(c, stream("routes"))
    cover, blocks = scatter(c, routes, stream("objects"))
    walls = c.boundary() | left | set(map(c.rotate, right)) | cover | blocks
    return dict(
        version=2,
        seed=seed,
        attempt=attempt,
        config=asdict(c),
        profile=c.profile,
        width=c.width,
        height_cells=c.height,
        cell_m=2,
        walls=sorted(walls),
        cover=sorted(cover),
        obstacles=sorted(blocks),
        reserved=sorted(routes),
        crosslinks=links,
        spawns=dict(blue=blue, red=list(map(c.rotate, red))),
        height=relief(c, routes, stream("terrain")),
    )


class GenerationError(RuntimeError):
    pass


def generate(seed=42, config=Config(), *, observe=None):
    if type(seed) is not int:
        raise ValueError("Seed must be an integer")
    for attempt in range(50):
        m = candidate(seed, config, attempt)
        checks = m["checks"] = validate(m)
        if observe:
            observe(checks)
        if all(checks.values()):
            return m
    raise GenerationError(f"Seed {seed} failed 50 attempts: {checks}")
