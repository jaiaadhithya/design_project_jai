"""Build the grids the study sees before any live input arrives.

Each case is one n by n grid. Cells are drawn from a few levels. The families
are not copies of one pattern: a strong region on a flat field, a rearrangement
of that field, a shuffle, and a mix of the four quarters. The label is the
task that family is for.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

N = 4
LEVELS = (0.0, 0.5, 1.0)
HERE = Path(__file__).resolve().parent
CASES_PATH = HERE / "data_cases.json"


def quadrant_means(grid: np.ndarray) -> np.ndarray:
    half = N // 2
    means = []
    for row in range(2):
        for col in range(2):
            block = grid[row * half : (row + 1) * half, col * half : (col + 1) * half]
            means.append(float(block.mean()))
    return np.asarray(means, dtype=float)


def regional_label(grid: np.ndarray) -> int:
    return int(np.argmax(quadrant_means(grid)))


def mixed_label(grid: np.ndarray) -> int:
    means = quadrant_means(grid)
    return int(means[0] > means[1]) ^ int(means[2] > means[3])


def _add(cases: list[dict], seen: set[bytes], grid: np.ndarray, family: str, label: int) -> None:
    grid = np.clip(np.asarray(grid, dtype=float), 0.0, 1.0)
    key = np.round(grid, 5).tobytes()
    if key in seen:
        return
    seen.add(key)
    cases.append(
        {
            "id": len(cases),
            "family": family,
            "label": int(label),
            "grid": np.round(grid, 5).reshape(-1).tolist(),
        }
    )


def build_cases(seed: int = 0) -> list[dict]:
    rng = np.random.default_rng(seed)
    cases: list[dict] = []
    seen: set[bytes] = set()
    half = N // 2

    for quadrant, level in ((q, lv) for q in range(4) for lv in LEVELS if lv > 0):
        grid = np.full((N, N), 0.0)
        row, col = divmod(quadrant, 2)
        grid[row * half : (row + 1) * half, col * half : (col + 1) * half] = level
        _add(cases, seen, grid, "regional", regional_label(grid))
        for shift in range(1, N):
            rolled = np.roll(grid, shift, axis=1)
            _add(cases, seen, rolled, "rearranged", regional_label(rolled))

    for direction in range(4):
        ramp = np.linspace(0.0, 1.0, N)
        grid = np.tile(ramp, (N, 1))
        grid = np.rot90(grid, direction)
        _add(cases, seen, grid, "graded", regional_label(grid))

    for _ in range(16):
        grid = rng.choice(LEVELS, size=(N, N))
        _add(cases, seen, grid, "shuffled", mixed_label(grid))

    for _ in range(8):
        grid = np.full((N, N), float(rng.choice(LEVELS[:2])))
        spikes = rng.choice(N * N, size=3, replace=False)
        grid.ravel()[spikes] = 1.0
        _add(cases, seen, grid, "sparse", mixed_label(grid))

    return cases


def save_cases(path: Path = CASES_PATH) -> list[dict]:
    cases = build_cases()
    path.write_text(json.dumps({"n": N, "levels": list(LEVELS), "cases": cases}, indent=2), encoding="utf-8")
    return cases


if __name__ == "__main__":
    rows = save_cases()
    families: dict[str, int] = {}
    for row in rows:
        families[row["family"]] = families.get(row["family"], 0) + 1
    print(f"wrote {len(rows)} data cases to {CASES_PATH.name}")
    for name, count in families.items():
        print(f"  {name}: {count}")
