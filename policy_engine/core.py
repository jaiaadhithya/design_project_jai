"""A small feedforward core used to score a topology.

The policy never imports this. Any core that can apply a step and return a
score can sit on the other side. This one is here so the package runs.
"""

from __future__ import annotations

import numpy as np

CLASSES = 4


def shapes(n: int, max_layers: int) -> list[tuple[int, ...]]:
    found: list[tuple[int, ...]] = []
    for depth in range(1, max_layers + 1):
        counts = [1] * depth
        while True:
            found.append(tuple(counts + [0] * (max_layers - depth)))
            cursor = depth - 1
            while cursor >= 0 and counts[cursor] == n:
                cursor -= 1
            if cursor < 0:
                break
            counts[cursor] += 1
            for later in range(cursor + 1, depth):
                counts[later] = 1
    return found


def steps_for(shape: tuple[int, ...], n: int) -> list[dict]:
    """Steps from an empty hidden network to this shape.

    Each layer is opened and each of its neurons is added before the next
    layer. That is the knob order for the shape: a wide single layer adds
    neurons, a deep shape opens the next layer sooner.
    """
    planned = []
    for layer, width in enumerate(shape):
        width = int(width)
        if width <= 0:
            break
        sources = list(range(n * n) if layer == 0 else range(int(shape[layer - 1])))
        planned.append((layer, width, sources))

    steps: list[dict] = []
    for layer, width, _sources in planned:
        steps.append({"op": "layer", "layer": layer})
        for index in range(1, width):
            steps.append({"op": "neuron", "layer": layer, "index": index})

    for layer, width, sources in planned:
        for dst in range(width):
            band = [src for src in sources if src % width == dst]
            if band:
                steps.append({"op": "connect", "layer": layer, "src": int(band[0]), "dst": dst})

    for layer, width, sources in planned:
        owned = [{src for src in sources if src % width == dst} for dst in range(width)]
        pending = [[src for src in sources if src not in owned[dst]] for dst in range(width)]
        while any(pending):
            for dst, band in enumerate(pending):
                if not band:
                    continue
                src = band.pop(0)
                steps.append({"op": "connect", "layer": layer, "src": int(src), "dst": dst})
    return steps


def fit_score(
    train_x: np.ndarray,
    train_y: np.ndarray,
    test_x: np.ndarray,
    test_y: np.ndarray,
    widths: list[int],
    mask: np.ndarray | None = None,
    steps: int = 20,
) -> float:
    """Accuracy of a tanh network with the given hidden widths. Empty net scores 0."""
    if not widths:
        return 0.0
    xtr = np.asarray(train_x, dtype=float)
    xte = np.asarray(test_x, dtype=float)
    if mask is not None:
        xtr = xtr * mask
        xte = xte * mask
    ytr = np.asarray(train_y, dtype=int)
    yte = np.asarray(test_y, dtype=int)
    rng = np.random.default_rng(0)
    dims = [xtr.shape[1], *widths, CLASSES]
    weights = [
        rng.normal(0, 1 / np.sqrt(left), size=(left, right))
        for left, right in zip(dims[:-1], dims[1:])
    ]
    target = np.eye(CLASSES)[ytr]
    for _ in range(steps):
        hidden = xtr
        cache = [hidden]
        for layer, weight in enumerate(weights):
            linear = hidden @ weight
            hidden = np.tanh(linear) if layer < len(weights) - 1 else linear
            cache.append(hidden)
        shifted = hidden - hidden.max(axis=1, keepdims=True)
        prob = np.exp(np.clip(shifted, -20, 20))
        prob /= prob.sum(axis=1, keepdims=True)
        grad = (prob - target) / len(xtr)
        for layer in range(len(weights) - 1, -1, -1):
            incoming = cache[layer]
            update = incoming.T @ grad
            if layer:
                grad = (grad @ weights[layer].T) * (1.0 - cache[layer] ** 2)
            weights[layer] -= 0.3 * update
    hidden = xte
    for layer, weight in enumerate(weights):
        linear = hidden @ weight
        hidden = np.tanh(linear) if layer < len(weights) - 1 else linear
    return float(np.mean(hidden.argmax(axis=1) == yte))


class LiveCore:
    """Applies enable steps and scores the enabled topology on a fixed cloud."""

    def __init__(self, n: int, train_x: np.ndarray, train_y: np.ndarray, test_x: np.ndarray, test_y: np.ndarray):
        self.n = n
        self.train_x = train_x
        self.train_y = train_y
        self.test_x = test_x
        self.test_y = test_y
        self.max_layers = 3
        self._cache: dict[tuple, float] = {}
        self.clear()

    def clear(self) -> None:
        self.layers = 0
        self.widths = [0, 0, 0]
        self.wires: set[tuple[int, int, int]] = set()
        self._undo: list[tuple] = []

    def snapshot(self) -> tuple:
        return (self.layers, list(self.widths), set(self.wires))

    def restore(self, snap: tuple) -> None:
        self.layers, self.widths, self.wires = snap[0], list(snap[1]), set(snap[2])

    def apply(self, step: dict) -> None:
        self._undo.append(self.snapshot())
        layer = int(step["layer"])
        if step["op"] == "layer":
            self.layers = max(self.layers, layer + 1)
            if self.widths[layer] < 1:
                self.widths[layer] = 1
        elif step["op"] == "neuron":
            self.layers = max(self.layers, layer + 1)
            self.widths[layer] = max(self.widths[layer], int(step["index"]) + 1)
        else:
            self.wires.add((layer, int(step["src"]), int(step["dst"])))

    def undo(self) -> None:
        if self._undo:
            self.restore(self._undo.pop())

    def satisfied(self, step: dict) -> bool:
        layer = int(step["layer"])
        if step["op"] == "layer":
            return self.widths[layer] >= 1
        if step["op"] == "neuron":
            return self.widths[layer] > int(step["index"])
        return (layer, int(step["src"]), int(step["dst"])) in self.wires

    def score(self) -> float:
        widths = [width for width in self.widths if width > 0]
        if not widths:
            return 0.0
        mask = np.zeros(self.n * self.n)
        for layer, src, _dst in self.wires:
            if layer == 0 and 0 <= src < mask.size:
                mask[src] = 1.0
        key = (tuple(widths), mask.tobytes())
        if key not in self._cache:
            full = fit_score(self.train_x, self.train_y, self.test_x, self.test_y, widths, np.ones_like(mask), steps=25)
            seen = fit_score(self.train_x, self.train_y, self.test_x, self.test_y, widths, mask, steps=25)
            self._cache[key] = 0.5 * full + 0.5 * seen
        return self._cache[key]
