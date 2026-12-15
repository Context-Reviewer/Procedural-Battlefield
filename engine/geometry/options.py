"""Bounds apply equally to direct Python callers and the studio."""

from dataclasses import dataclass, field, fields


def bounded(default, low, high):
    return field(default=default, metadata={"min": low, "max": high})


@dataclass(frozen=True)
class Options:
    resolution: int = bounded(1, 1, 3)
    roughness: float = bounded(0.12, 0, 1)
    elevation: float = bounded(1.0, 0, 5)
    max_slope: float = bounded(35.0, 1, 70)
    trench_depth: float = bounded(1.6, 0, 6)
    trench_width: float = bounded(4.0, 2, 10)
    crater_depth: float = bounded(2.4, 0, 10)
    crater_diameter: float = bounded(18.0, 4, 60)
    cover_height: float = bounded(1.3, 0.3, 5)
    structure_density: int = bounded(50, 0, 100)
    complexity: int = bounded(1, 0, 2)
    triangle_budget: int = bounded(250000, 1, 2000000)
    object_budget: int = bounded(10000, 1, 100000)
    player_radius: float = bounded(0.4, 0.1, 1.5)

    def __post_init__(self):
        for f in fields(self):
            value = getattr(self, f.name)
            lo, hi = f.metadata["min"], f.metadata["max"]
            allowed = (int,) if f.type is int else (int, float)
            if type(value) not in allowed or not lo <= value <= hi:
                raise ValueError(f"{f.name} must be {f.type.__name__} in [{lo}, {hi}]")
