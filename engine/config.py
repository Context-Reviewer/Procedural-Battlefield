from dataclasses import dataclass

PRESETS = {"small": (45, 31), "medium": (61, 41), "large": (93, 61), "huge": (125, 81)}
PROFILES = ("obstacle", "trench", "crater")
WEIGHTS = ("cover", "obstacles", "terrain", "environment")


@dataclass(frozen=True)
class Config:
    width: int = 61
    height: int = 41
    lanes: int = 3
    symmetric: bool = True
    profile: str = "obstacle"
    cover: int = 60
    obstacles: int = 45
    terrain: int = 60
    environment: int = 70

    def __post_init__(self):
        for key in ("width", "height", "lanes", *WEIGHTS):
            if type(getattr(self, key)) is not int:
                raise ValueError(f"{key} must be an integer")
        if type(self.symmetric) is not bool or self.profile not in PROFILES:
            raise ValueError("Invalid symmetry or profile")
        if not (41 <= self.width <= 241 and 31 <= self.height <= 161):
            raise ValueError("Width must be 41–241 and height 31–161")
        limit = 1 + (self.height - 13) // 7
        if not 3 <= self.lanes <= limit:
            raise ValueError(f"Choose 3–{limit} lanes for this height")
        if any(not 0 <= getattr(self, k) <= 100 for k in WEIGHTS):
            raise ValueError("Weights must be 0–100")

    @property
    def rows(self):
        # Inclusive center intervals keep the middle gate symmetric on even grids.
        rows = []
        for i in range(self.lanes):
            j = min(i, self.lanes - 1 - i)
            y = 6 + j * (self.height - 13) // (self.lanes - 1)
            opposite = self.height - 1 - y
            if 2 * i == self.lanes - 1:
                rows.append((y, opposite))
            else:
                center = y if i == j else opposite
                rows.append((center, center))
        return rows

    def rotate(self, p):
        return self.width - 1 - p[0], self.height - 1 - p[1]

    def gates(self):
        return {(8, y) for a, b in self.rows for y in range(a - 1, b + 2)}

    def boundary(self):
        return {(x, y) for x in range(self.width) for y in (0, self.height - 1)} | {
            (x, y) for y in range(self.height) for x in (0, self.width - 1)
        }

    def budgets(self):
        area = (self.width - 22) * (self.height - 4)
        return (
            area * self.cover // 1000,
            area
            * self.obstacles
            * (100 + (self.environment if self.profile == "obstacle" else 0))
            // 200000,
        )
