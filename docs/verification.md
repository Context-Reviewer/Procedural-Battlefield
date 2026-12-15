# v0.2.0 verification

On Windows, the nine original tests (including 90 seed/profile combinations) and eleven new tests passed on each of Python 3.10.11, 3.11.9, 3.12.0 and 3.13.14. The default layout serialized by json.dumps had the same SHA-256 digest on all four runtimes.

```text
6d265e6c8e33ce9fda1f981581c42378da8302c88e0c334079e44a8e71b2827e
```

The new suite covers distinct exit counts, custom even grids, reproducibility, both symmetry modes, weights, dense layouts, damaged routes and forts, malformed data, parameter bounds and batch accounting. Forced failures exercise the retry limit separately from performance measurements.

A Chromium smoke test exercised an eight-lane asymmetric huge trench map, validated the JSON download, downloaded SVG and generated another seed at a 375-pixel viewport.

## Mixed batch

`python -m engine --batch 240 --seed 42` on Python 3.13.14 produced [these measurements](benchmark.json). Each size/profile/mode combination occurred ten times. The run accepted 240 of 240 requests (100%). Zero of 240 candidate attempts failed (0%). No validation check failed and no retry was needed.

| Generation and validation | Milliseconds |
|---|---:|
| Total | 1366.65 |
| Mean | 5.69 |
| Median | 4.64 |
| 95th percentile | 13.17 |
| Maximum | 15.31 |

These are single-run wall-clock observations on the development machine. Other machines and workloads will differ. The workload samples presets and does not exhaust all custom grids. Passing checks establish only the grid properties described in the [README](../README.md).
