"""Study memory and the live growth engine.

The study scores topologies on distinct n by n grids and stores, for each
group of grids that share a best shape, the ordered steps to that shape and
to the next-best shapes. A step is only: add a hidden layer, add one neuron
in a named layer, or enable one connection.

The engine does not read weights and does not name a router. It emits one
step at a time. A new neuron or layer is kept only when the core's score
rises, and undone when it does not. The shape that remains is the one the
score kept. It is not a shape stored by the study. A connection that lowers
the score is undone and skipped. The hidden network starts empty.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

N = 14
MAX_LAYERS = 3
SEARCH_LAYERS = 3
SEARCH_WIDTH = 16
WIDTH_TRIES = 80
DEPTH_TRIES = 12
CACHE = Path(__file__).with_name("growth_rules.json")
CANDIDATES = 4


def _quadrants(grid: np.ndarray) -> tuple[float, float, float, float]:
    g = np.asarray(grid, dtype=float).reshape(N, N)
    half = N // 2
    return (
        float(g[:half, :half].mean()),
        float(g[:half, half:].mean()),
        float(g[half:, :half].mean()),
        float(g[half:, half:].mean()),
    )


def grid_features(grid: np.ndarray) -> tuple[float, float]:
    g = np.asarray(grid, dtype=float)
    side = int(round(np.sqrt(g.size)))
    g = g.reshape(side, side)
    half = max(1, side // 2)
    quadrants = (
        float(g[:half, :half].mean()),
        float(g[:half, half:].mean()),
        float(g[half:, :half].mean()),
        float(g[half:, half:].mean()),
    )
    contrast = float(max(quadrants) - min(quadrants))
    return contrast, float(g.mean())


def _shapes() -> list[tuple[int, int, int]]:
    shapes = []
    for depth in range(1, MAX_LAYERS + 1):
        widths = [1] * depth
        while True:
            shapes.append(tuple(widths + [0] * (MAX_LAYERS - depth)))
            cursor = depth - 1
            while cursor >= 0 and widths[cursor] == N:
                cursor -= 1
            if cursor < 0:
                break
            widths[cursor] += 1
            for later in range(cursor + 1, depth):
                widths[later] = 1
    return shapes


def _bands(sources: list[int], width: int) -> list[list[int]]:
    return [[src for src in sources if src % width == dst] for dst in range(width)]


def steps_for(shape: tuple[int, ...]) -> list[dict]:
    """Steps from an empty hidden network to a fully connected shape.

    Each layer is opened, and each of its neurons gets one incoming connection,
    before the next layer. The remaining private bands come next, then the
    cross-connections. The end of the list is still the full shape.
    """
    planned = []
    for layer, width in enumerate(shape):
        if width <= 0:
            break
        width = int(width)
        sources = list(range(N * N) if layer == 0 else range(int(shape[layer - 1])))
        planned.append((layer, width, sources, _bands(sources, width)))

    steps: list[dict] = []
    for layer, width, _sources, bands in planned:
        steps.append({"op": "layer", "layer": layer})
        for index in range(1, width):
            steps.append({"op": "neuron", "layer": layer, "index": index})
        for dst, band in enumerate(bands):
            if not band:
                continue
            steps.append({"op": "connect", "layer": layer, "src": int(band[0]), "dst": dst})

    for layer, _width, _sources, bands in planned:
        pending = [list(band[1:]) for band in bands]
        while any(pending):
            for dst, band in enumerate(pending):
                if not band:
                    continue
                src = band.pop(0)
                steps.append({"op": "connect", "layer": layer, "src": int(src), "dst": dst})

    for layer, width, sources, bands in planned:
        owned = [set(band) for band in bands]
        pending = [[src for src in sources if src not in owned[dst]] for dst in range(width)]
        while any(pending):
            for dst, band in enumerate(pending):
                if not band:
                    continue
                src = band.pop(0)
                steps.append({"op": "connect", "layer": layer, "src": int(src), "dst": dst})
    return steps


def _catalog() -> list[dict]:
    """Distinct 14 by 14 grids, plus rearrangements, with a task label."""
    half = N // 2
    seeds = []
    for quadrant in range(4):
        grid = np.zeros((N, N))
        row, col = divmod(quadrant, 2)
        grid[row * half : (row + 1) * half, col * half : (col + 1) * half] = 1
        seeds.append(grid)
    eye = np.eye(N)
    seeds.append(eye)
    seeds.append(1 - eye)
    for index in range(N):
        row = np.zeros((N, N))
        row[index, :] = 1
        seeds.append(row)
        col = np.zeros((N, N))
        col[:, index] = 1
        seeds.append(col)
    checker = (np.indices((N, N)).sum(axis=0) % 2).astype(float)
    seeds.append(checker)
    seeds.append(1 - checker)
    sparse = np.zeros((N, N))
    sparse[0, 0] = sparse[0, 3] = sparse[3, 1] = 1
    seeds.append(sparse)

    seen: set[tuple[str, bytes]] = set()
    items: list[dict] = []

    def add(grid: np.ndarray, pool: str, label: int) -> None:
        key = (pool, np.asarray(grid, dtype=np.float32).tobytes())
        if key in seen:
            return
        seen.add(key)
        items.append({"grid": np.asarray(grid, dtype=float).reshape(N, N), "pool": pool, "label": int(label)})

    for seed in seeds:
        variants = [seed, np.rot90(seed), np.rot90(seed, 2), np.fliplr(seed), 1 - seed]
        for cell in range(0, N * N, max(1, (N * N) // 16)):
            moved = seed.copy()
            moved.ravel()[cell] = 0.0 if moved.ravel()[cell] > 0.5 else 1.0
            variants.append(moved)
        for grid in variants:
            add(grid, "structured", int(np.argmax(_quadrants(grid))))
            rolled = np.roll(grid, 1, axis=1)
            add(rolled, "rearranged", int(np.argmax(_quadrants(rolled))))
            add(grid, "shuffled", int(np.sum(grid) * 3) % 4)
    return items


def _accuracy(Xtr: np.ndarray, ytr: np.ndarray, Xte: np.ndarray, yte: np.ndarray, shape: tuple[int, ...]) -> float:
    widths = [int(width) for width in shape if width > 0]
    rng = np.random.default_rng(0)
    classes = int(max(int(ytr.max()), int(yte.max()))) + 1
    dims = [Xtr.shape[1], *widths, classes]
    weights = [
        rng.normal(0, 1 / np.sqrt(left), size=(left, right))
        for left, right in zip(dims[:-1], dims[1:])
    ]
    target = np.eye(classes)[ytr]
    for _ in range(25):
        hidden = Xtr
        cache = [hidden]
        for layer, weight in enumerate(weights):
            linear = hidden @ weight
            hidden = np.tanh(linear) if layer < len(weights) - 1 else linear
            cache.append(hidden)
        shifted = hidden - hidden.max(axis=1, keepdims=True)
        prob = np.exp(shifted)
        prob /= prob.sum(axis=1, keepdims=True)
        grad = (prob - target) / len(Xtr)
        for layer in range(len(weights) - 1, -1, -1):
            incoming = cache[layer]
            update = incoming.T @ grad
            if layer:
                grad = (grad @ weights[layer].T) * (1 - cache[layer] ** 2)
            weights[layer] -= 0.2 * update
    hidden = Xte
    for layer, weight in enumerate(weights):
        linear = hidden @ weight
        hidden = np.tanh(linear) if layer < len(weights) - 1 else linear
    prediction = hidden.argmax(axis=1)
    return float(np.mean(prediction == yte))


def build_memory() -> dict:
    items = _catalog()
    pools: dict[str, list[dict]] = {}
    for item in items:
        pools.setdefault(item["pool"], []).append(item)
    shapes = _shapes()
    group_rows = []
    for name, rows in pools.items():
        if len(rows) < 8:
            continue
        if len(rows) > 36:
            rows = rows[:: max(1, len(rows) // 36)][:36]
        grids = np.stack([row["grid"].reshape(-1) for row in rows])
        labels = np.array([row["label"] for row in rows])
        split = max(4, int(len(rows) * 0.75))
        ranking = []
        print(f"{name}: {len(rows)} grids, {len(shapes)} shapes", flush=True)
        for index, shape in enumerate(shapes):
            score = _accuracy(grids[:split], labels[:split], grids[split:], labels[split:], shape)
            ranking.append((score, int(sum(shape)), int(np.count_nonzero(shape)), shape))
            if index and index % 400 == 0:
                print(f"  {name} {index}/{len(shapes)}", flush=True)
        ranking.sort(key=lambda row: (-row[0], row[1], row[2]))
        prototype = grids.mean(axis=0)
        contrast, density = grid_features(prototype)
        group_rows.append(
            {
                "pool": name,
                "contrast": contrast,
                "density": density,
                "prototype": [float(value) for value in prototype],
                "ranking": ranking,
            }
        )
    by_shape: dict[tuple[int, int, int], dict] = {}
    for row in group_rows:
        shape = row["ranking"][0][3]
        bucket = by_shape.setdefault(
            shape,
            {"prototype": np.zeros(N * N), "count": 0, "ranking": row["ranking"], "pools": []},
        )
        bucket["prototype"] += np.array(row["prototype"])
        bucket["count"] += 1
        bucket["pools"].append(row["pool"])
        if row["ranking"][0][0] > bucket["ranking"][0][0]:
            bucket["ranking"] = row["ranking"]
    groups = []
    for index, (shape, bucket) in enumerate(by_shape.items()):
        prototype = bucket["prototype"] / bucket["count"]
        contrast, density = grid_features(prototype)
        rules = []
        for score, _neurons, _depth, rule_shape in bucket["ranking"][:3]:
            rules.append(
                {
                    "shape": [int(value) for value in rule_shape],
                    "score": float(score),
                    "steps": steps_for(rule_shape),
                }
            )
        groups.append(
            {
                "id": index,
                "shape": [int(value) for value in shape],
                "pools": bucket["pools"],
                "contrast": contrast,
                "density": density,
                "prototype": [float(value) for value in prototype],
                "rules": rules,
            }
        )

    def tree(items: list[dict]) -> dict:
        if len(items) <= 1:
            return {"group": items[0]["id"]}
        contrasts = [item["contrast"] for item in items]
        densities = [item["density"] for item in items]
        feature = "contrast" if np.var(contrasts) >= np.var(densities) else "density"
        values = contrasts if feature == "contrast" else densities
        order = list(np.argsort(values))
        mid = len(order) // 2
        if mid == 0:
            return {"group": items[0]["id"]}
        threshold = float((values[order[mid - 1]] + values[order[mid]]) / 2)
        return {
            "feature": feature,
            "threshold": threshold,
            "low": tree([items[i] for i in order[:mid]]),
            "high": tree([items[i] for i in order[mid:]]),
        }

    return {"n": N, "groups": groups, "tree": tree(groups)}


def _with_current_steps(memory: dict) -> dict:
    """The stored shapes stay. The step order is rebuilt from those shapes."""
    for group in memory.get("groups", []):
        for rule in group.get("rules", []):
            rule["steps"] = steps_for(tuple(int(v) for v in rule["shape"]))
    return memory


def load_memory(rebuild: bool = False) -> dict:
    if CACHE.is_file() and not rebuild:
        return _with_current_steps(json.loads(CACHE.read_text(encoding="utf-8")))
    memory = build_memory()
    CACHE.write_text(json.dumps(memory), encoding="utf-8")
    return memory


class GrowthEngine:
    """One growth episode. The score decides the shape. Nothing stored is the target."""

    def __init__(self, memory: dict | None = None):
        self.memory = memory if memory is not None else load_memory()
        self.width_tries = WIDTH_TRIES
        self.depth_tries = DEPTH_TRIES
        self.reset()

    def reset(self) -> None:
        self.group = None
        self.held = False
        self.best_score = None
        self.candidates: list[float] = []
        self.pending: dict | None = None
        self.expand: dict | None = None
        self.rejected: set[str] = set()
        self.last_action = "ready"
        self.kept = [0, 0, 0]
        self.misses = 0
        self.tried = "width"
        self.width_closed = False
        self.depth_closed = False
        self.wire_steps: list[dict] | None = None
        self.reason = "The hidden network is empty."

    @staticmethod
    def _key(step: dict) -> str:
        return json.dumps(step, sort_keys=True)

    def hold(self) -> None:
        self.held = True
        self.pending = None
        self.expand = None
        self.last_action = "hold"
        self.reason = f"Holding shape {self._shape_text()}."

    def match(self, grid: np.ndarray) -> dict:
        contrast, density = grid_features(grid)
        node = self.memory["tree"]
        while "feature" in node:
            value = contrast if node["feature"] == "contrast" else density
            node = node["high"] if value >= node["threshold"] else node["low"]
        group_id = int(node["group"])
        return self.memory["groups"][group_id]

    def _live_width(self, satisfied, layer: int) -> int:
        if not satisfied({"op": "layer", "layer": layer}):
            return 0
        width = 1
        while width < SEARCH_WIDTH and satisfied({"op": "neuron", "layer": layer, "index": width}):
            width += 1
        return width

    def _shape_text(self) -> str:
        return f"{self.kept[0]}×{self.kept[1]}×{self.kept[2]}"

    def _next_shape(self, satisfied) -> dict | None:
        if not satisfied({"op": "layer", "layer": 0}):
            self.tried = "width"
            return {"op": "layer", "layer": 0}
        deepest = 0
        while deepest + 1 < SEARCH_LAYERS and satisfied({"op": "layer", "layer": deepest + 1}):
            deepest += 1
        width = self._live_width(satisfied, deepest)
        if not self.width_closed and width < SEARCH_WIDTH:
            self.tried = "width"
            if width <= 0:
                return {"op": "layer", "layer": deepest}
            return {"op": "neuron", "layer": deepest, "index": width}
        if not self.depth_closed and deepest + 1 < SEARCH_LAYERS:
            self.tried = "depth"
            return {"op": "layer", "layer": deepest + 1}
        return None

    def _seed(self, expansion: dict, satisfied, eligible) -> dict | None:
        layer = int(expansion["layer"])
        dst = 0 if expansion["op"] == "layer" else int(expansion["index"])
        if layer == 0:
            sources = range(N * N)
        else:
            sources = range(max(1, self._live_width(satisfied, layer - 1)))
        for src in sources:
            step = {"op": "connect", "layer": layer, "src": int(src), "dst": dst}
            if satisfied(step) or self._key(step) in self.rejected:
                continue
            if not eligible(step):
                continue
            return step
        return None

    def _remember(self, expansion: dict) -> None:
        layer = int(expansion["layer"])
        width = 1 if expansion["op"] == "layer" else int(expansion["index"]) + 1
        self.kept[layer] = max(self.kept[layer], width)

    def _fail_expansion(self) -> None:
        self.misses += 1
        limit = self.width_tries if self.tried == "width" else self.depth_tries
        if self.misses < limit:
            return
        self.misses = 0
        if self.tried == "width":
            self.width_closed = True
            self.reason = f"Shape {self._shape_text()}. Another neuron did not raise the score."
            return
        self.depth_closed = True
        self.reason = f"Shape {self._shape_text()}. A further layer did not raise the score."

    def _next_wire(self, satisfied, eligible) -> dict | None:
        deferred = False
        for step in self.wire_steps or []:
            if self._key(step) in self.rejected or satisfied(step):
                continue
            if not eligible(step):
                deferred = True
                continue
            return step
        if deferred:
            self.last_action = "wait"
            self.reason = f"Shape {self._shape_text()}. No eligible connection on this input."
            return None
        self.held = True
        self.last_action = "hold"
        self.reason = f"Holding shape {self._shape_text()}."
        return None

    def propose(self, grid: np.ndarray, satisfied, eligible) -> dict | None:
        if self.held:
            self.last_action = "hold"
            return None
        if self.group is None and self.memory.get("groups"):
            self.group = self.match(grid)
        if self.expand is not None:
            seed = self._seed(self.expand, satisfied, eligible)
            if seed is None:
                self.last_action = "wait"
                self.reason = f"Searching. Kept {self._shape_text()}. This input has no wire for the new neuron."
                return None
            self.pending = seed
            self.last_action = "step"
            return seed
        if self.wire_steps is None:
            step = self._next_shape(satisfied)
            if step is not None:
                self.expand = step
                self.pending = step
                self.last_action = "step"
                self.reason = f"Searching. Kept {self._shape_text()}."
                return step
            widths = tuple(self._live_width(satisfied, layer) for layer in range(SEARCH_LAYERS))
            self.kept = [int(width) for width in widths]
            self.wire_steps = [item for item in steps_for(widths) if item["op"] == "connect"]
            self.reason = f"Shape {self._shape_text()}. The score stopped the search."
        chosen = self._next_wire(satisfied, eligible)
        if chosen is not None:
            self.pending = chosen
            self.last_action = "step"
        return chosen

    def cancel_expansion(self) -> None:
        """The new neuron had no eligible wire on this input. Do not count that as a failed score."""
        self.expand = None
        self.pending = None
        self.last_action = "wait"

    def judge(self, score: float, carried: bool, baseline: float | None = None, claimed: bool = True) -> str:
        """Keep a step that raises this sample's score. A new neuron or layer that does not is undone.

        baseline is this sample's score before the step. claimed is true when the new
        neuron is the one this sample's class actually uses.
        """
        step = self.pending or {"op": "connect"}
        reference = 0.0 if baseline is None else baseline
        if self.expand is not None and step is self.expand:
            self.pending = None
            self.last_action = "keep"
            return "keep"
        if self.expand is not None and step.get("op") == "connect":
            self.pending = None
            if claimed and score > reference + 1e-4:
                self._remember(self.expand)
                if self.tried == "depth":
                    self.width_closed = False
                    self.tried = "width"
                self.expand = None
                self.misses = 0
                self.best_score = float(score if self.best_score is None else max(self.best_score, score))
                self.last_action = "keep"
                self.reason = f"Searching. Kept {self._shape_text()}."
                return "keep"
            self.expand = None
            self._fail_expansion()
            self.last_action = "undo"
            return "undo_expansion"
        self.pending = None
        if score < reference - 1e-4 and step.get("op") == "connect":
            self.rejected.add(self._key(step))
            self.last_action = "undo"
            return "undo"
        if score > reference + 1e-4:
            self.best_score = float(score if self.best_score is None else max(self.best_score, score))
        self.last_action = "keep"
        return "keep"

    def describe(self) -> str:
        return self.reason


def main() -> None:
    memory = load_memory(rebuild=True)
    print(f"groups {len(memory['groups'])}")
    for group in memory["groups"]:
        top = group["rules"][0]
        print(group["pools"], top["shape"], round(top["score"], 3), "steps", len(top["steps"]))


if __name__ == "__main__":
    main()
