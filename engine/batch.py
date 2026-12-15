"""Repeatable stratified workload, recording every rejected attempt."""

from collections import Counter
from statistics import mean, median
from time import perf_counter
import platform
import random
from .config import PRESETS, PROFILES, Config
from .generation import generate, GenerationError


def batch(count=120, seed=42):
    if count < 1:
        raise ValueError("Count must be positive")
    rng = random.Random(seed)
    failures = Counter()
    samples = []
    attempts = passed = 0

    def observe(checks):
        nonlocal attempts
        attempts += 1
        failures.update(k for k, v in checks.items() if not v)

    for i in range(count):
        w, h = list(PRESETS.values())[i % 4]
        config = Config(
            w,
            h,
            rng.randint(3, 1 + (h - 13) // 7),
            i // 12 % 2 == 0,
            PROFILES[i % 3],
            *(rng.randint(0, 100) for _ in range(4)),
        )
        start = perf_counter()
        try:
            generate(seed + i, config, observe=observe)
            passed += 1
        except GenerationError:
            pass
        samples.append((perf_counter() - start) * 1000)
    return dict(
        python=platform.python_version(),
        seed=seed,
        requested=count,
        accepted=passed,
        exhausted=count - passed,
        success_pct=100 * passed / count,
        attempts=attempts,
        rejected=attempts - passed,
        rejection_pct=100 * (attempts - passed) / attempts,
        failed_checks=dict(failures),
        total_ms=round(sum(samples), 2),
        mean_ms=round(mean(samples), 2),
        median_ms=round(median(samples), 2),
        p95_ms=round(sorted(samples)[(95 * count - 1) // 100], 2),
        max_ms=round(max(samples), 2),
    )
