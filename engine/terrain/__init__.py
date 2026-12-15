"""Build integer height annotations without affecting collision."""


def relief(c, reserved, rng):
    grid = [[0] * c.width for _ in range(c.height)]
    if not c.terrain:
        return grid
    depth = 1 + (c.terrain - 1) // 25
    if c.profile == "trench" and c.environment:
        for x, y in reserved:
            if 9 <= x < c.width - 9:
                grid[y][x] = -max(1, round(depth * c.environment / 100))
    count = 1 + c.width * c.height * c.terrain // 60000
    if c.profile == "crater":
        count += c.width * c.height * c.environment // 20000
    for _ in range(count):
        cx, cy = rng.randrange(11, c.width - 11), rng.randrange(3, c.height - 3)
        r = rng.randint(2, 4 + c.environment // 25)
        sign = -1 if c.profile == "crater" else 1
        for y in range(max(1, cy - r), min(c.height - 1, cy + r + 1)):
            for x in range(max(9, cx - r), min(c.width - 9, cx + r + 1)):
                d = (x - cx) ** 2 + (y - cy) ** 2
                if d >= r * r or (c.profile == "trench" and (x, y) in reserved):
                    continue
                z = sign * max(1, round(depth * (1 - d / (r * r))))
                if abs(z) > abs(grid[y][x]):
                    grid[y][x] = z
                    if c.symmetric:
                        grid[c.height - 1 - y][c.width - 1 - x] = z
    return grid
