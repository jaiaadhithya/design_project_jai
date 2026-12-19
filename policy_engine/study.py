"""Score every data case on every topology, then group cases that share a best shape.

The product is one hidden layer with 1..n neurons, then two layers, then three.
Each group stores the ordered steps from an empty hidden network to that shape,
then the steps to the next-best shapes. A tree on the grid sends a live input
to a group. The tree does not name a router or a neuron model.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from core import fit_score, shapes, steps_for
from generate_cases import CASES_PATH, N, build_cases, save_cases

HERE = Path(__file__).resolve().parent
MEMORY_PATH = HERE / "study_memory.json"
MAX_LAYERS = 3


def task_kind(family: str) -> str:
    """Regional grids ask where the mass sits. Shuffled grids ask for an interaction."""
    if family in ("shuffled", "sparse"):
        return "interaction"
    return "regional"


def task_split(family: str, seed: int = 0) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Train and test clouds for the task this family poses.

    A single frozen grid does not prefer a shape, because every topology can
    memorize it. The grid is scored on fresh draws of the same task: a bright
    quadrant, or the exclusive-or of the quadrant comparisons.
    """
    kind = task_kind(family)
    rng = np.random.default_rng(seed + (1 if kind == "interaction" else 0))
    half = N // 2
    rows = []
    labels = []
    for _ in range(80):
        if kind == "regional":
            quadrant = int(rng.integers(0, 4))
            grid = rng.normal(0.15, 0.05, size=(N, N))
            row, col = divmod(quadrant, 2)
            grid[row * half : (row + 1) * half, col * half : (col + 1) * half] += 0.7
            labels.append(quadrant)
        else:
            grid = rng.choice((0.0, 0.5, 1.0), size=(N, N))
            means = []
            for row in range(2):
                for col in range(2):
                    block = grid[row * half : (row + 1) * half, col * half : (col + 1) * half]
                    means.append(float(block.mean()))
            labels.append(int(means[0] > means[1]) ^ int(means[2] > means[3]))
        rows.append(np.clip(grid, 0.0, 1.0).reshape(-1))
    data = np.stack(rows)
    targets = np.asarray(labels, dtype=int)
    return data[:60], targets[:60], data[60:], targets[60:]


def _features(grid: np.ndarray) -> tuple[float, float]:
    side = int(round(np.sqrt(grid.size)))
    image = grid.reshape(side, side)
    half = max(1, side // 2)
    quarters = [
        float(image[:half, :half].mean()),
        float(image[:half, half:].mean()),
        float(image[half:, :half].mean()),
        float(image[half:, half:].mean()),
    ]
    return float(max(quarters) - min(quarters)), float(image.mean())


def _rank_task(
    train_x: np.ndarray,
    train_y: np.ndarray,
    test_x: np.ndarray,
    test_y: np.ndarray,
    catalog: list[tuple[int, ...]],
) -> list[tuple]:
    ranking = []
    mask = np.ones(train_x.shape[1])
    for shape in catalog:
        widths = [int(width) for width in shape if int(width) > 0]
        score = fit_score(train_x, train_y, test_x, test_y, widths, mask, steps=25)
        depth = int(np.count_nonzero(shape))
        ranking.append((score, int(sum(shape)), depth, shape))
    ranking.sort(key=lambda row: (-row[0], row[1], row[2]))
    return ranking


def _tree(groups: list[dict]) -> dict:
    if len(groups) <= 1:
        return {"group": groups[0]["id"]}
    contrasts = [group["contrast"] for group in groups]
    densities = [group["density"] for group in groups]
    feature = "contrast" if float(np.var(contrasts)) >= float(np.var(densities)) else "density"
    values = contrasts if feature == "contrast" else densities
    if float(np.var(values)) == 0.0:
        feature = "density" if feature == "contrast" else "contrast"
        values = densities if feature == "density" else contrasts
    order = list(np.argsort(np.asarray(values) + np.linspace(0, 1e-9, len(values))))
    mid = max(1, len(order) // 2)
    threshold = float((values[order[mid - 1]] + values[order[mid]]) / 2.0)
    low = [groups[index] for index in order[:mid]]
    high = [groups[index] for index in order[mid:]]
    return {"feature": feature, "threshold": threshold, "low": _tree(low), "high": _tree(high)}


def build_memory(cases: list[dict] | None = None) -> dict:
    if cases is None:
        cases = build_cases()
    catalog = shapes(N, MAX_LAYERS)
    print(f"cases {len(cases)}  topologies {len(catalog)}", flush=True)
    ranked_by_kind: dict[str, list[tuple]] = {}
    ranked_cases = []
    for index, case in enumerate(cases):
        grid = np.asarray(case["grid"], dtype=float)
        kind = task_kind(case["family"])
        if kind not in ranked_by_kind:
            print(f"scoring the {kind} task across {len(catalog)} topologies", flush=True)
            train_x, train_y, test_x, test_y = task_split(case["family"])
            ranked_by_kind[kind] = _rank_task(train_x, train_y, test_x, test_y, catalog)
            top = ranked_by_kind[kind][0]
            print(f"  {kind} best {list(top[3])} score {top[0]:.2f}", flush=True)
        contrast, density = _features(grid)
        ranked_cases.append({**case, "ranking": ranked_by_kind[kind], "contrast": contrast, "density": density})

    by_shape: dict[tuple[int, ...], dict] = {}
    for case in ranked_cases:
        shape = case["ranking"][0][3]
        bucket = by_shape.setdefault(shape, {"cases": [], "ranking": case["ranking"]})
        bucket["cases"].append(case)
        if case["ranking"][0][0] > bucket["ranking"][0][0]:
            bucket["ranking"] = case["ranking"]

    groups = []
    for index, (shape, bucket) in enumerate(by_shape.items()):
        members = bucket["cases"]
        contrast = float(np.mean([case["contrast"] for case in members]))
        density = float(np.mean([case["density"] for case in members]))
        rules = []
        for score, _neurons, _depth, rule_shape in bucket["ranking"][:3]:
            rules.append(
                {
                    "shape": [int(value) for value in rule_shape],
                    "score": float(score),
                    "steps": steps_for(rule_shape, N),
                }
            )
        groups.append(
            {
                "id": index,
                "shape": [int(value) for value in shape],
                "families": sorted({case["family"] for case in members}),
                "contrast": contrast,
                "density": density,
                "members": [int(case["id"]) for case in members],
                "rules": rules,
            }
        )
    return {"n": N, "max_layers": MAX_LAYERS, "groups": groups, "tree": _tree(groups)}


def save_memory(path: Path = MEMORY_PATH) -> dict:
    if not CASES_PATH.is_file():
        save_cases()
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    memory = build_memory(cases)
    path.write_text(json.dumps(memory, indent=2), encoding="utf-8")
    return memory


if __name__ == "__main__":
    memory = save_memory()
    print(f"groups {len(memory['groups'])}  wrote {MEMORY_PATH.name}")
    for group in memory["groups"]:
        print(
            f"  group {group['id']} shape {group['shape']} "
            f"families {group['families']} members {len(group['members'])} "
            f"rules {[rule['shape'] for rule in group['rules']]}"
        )
