"""Live MNIST and Audio MNIST study window.

Training can reconfigure through the policy and the routing module. Auto-test
and send-one keep that topology. Conductance, loss, and energy are the
host-side traces of the same samples.
"""

from __future__ import annotations

import random
import tkinter as tk
import winsound
from tkinter import ttk

import numpy as np

from .apply import RoutingSession
from .corpus import Sample, build_pools
from .engine import Sliders
from .growth import N as GRID
from .growth import GrowthEngine

APP = "#d4d4d4"
PAPER = "#ffffff"
INK = "#2b2b2b"
FAINT = "#6a6a6a"
CARD = "#f3f3f3"
HEAD = "#e6e6e6"
LINE = "#bcbcbc"
NAVY = "#1473e6"
GREEN = "#12805c"
WRONG = "#d7373f"

DEFAULTS = {"stall": 3, "step": 2, "strong": 55, "quiet": 20}
G_RESET = 0.08
FIRE_L0 = 1.0
FIRE_H = 8.0
MAX_H = 16
MAX_IN = 28 * 28


def _ink(value: float) -> str:
    t = max(0.0, min(1.0, float(value)))
    red = int(255 + (20 - 255) * t)
    green = int(255 + (115 - 255) * t)
    blue = int(255 + (230 - 255) * t)
    return f"#{red:02x}{green:02x}{blue:02x}"


class Demo:
    def __init__(self) -> None:
        self.session = RoutingSession(mode=1, width=8, layers=3)
        self.n_in = MAX_IN
        self.n_layers = 0
        self.widths = [0, 0, 0]
        self.growth = GrowthEngine()
        self._fit_class_neurons()
        self.dense = False

    def _fit_class_neurons(self) -> None:
        """The live score chooses the widths. The study shape is not the target."""
        self._expansion_snap = None
        self.wired: set[tuple[int, int]] = set()
        self.links = [set(), set()]
        self.out_of: dict[int, int] = {}
        self.class_neuron: dict[int, int] = {}
        self._blank_scores()

    def _blank_scores(self) -> None:
        self.stalled_for = 0
        self.last_accuracy = 0.0
        self.seen = 0
        self.correct = 0
        self.class_seen = [0] * 10
        self.class_correct = [0] * 10
        self.g_ih = np.full((MAX_IN, MAX_H), G_RESET)
        self.g_link = [np.full((MAX_H, MAX_H), G_RESET) for _ in range(2)]
        self.g_ho = np.full((MAX_H, 10), G_RESET)
        self.loss_hist = []
        self.recent = []
        self.energy_hist = []
        self.util_hist = []
        self.energy_total = 0
        self.last_energy = 0
        self.last_util = 0.0
        self.last_spikes = (0, 0, 0)
        self.last_neuron = None
        self._template_n = {}
        self._expansion_snap = None

    def become_base(self, n_in: int) -> None:
        self.n_in = n_in
        self.n_layers = 0
        self.widths = [0, 0, 0]
        self.dense = False
        self.wired = set()
        self.links = [set(), set()]
        self.out_of = {}
        self.class_neuron = {}
        self._blank_scores()
        if getattr(self, "growth", None) is not None:
            self.growth.reset()

    def become_full(self, n_in: int) -> None:
        self.n_in = n_in
        self.n_layers = 3
        self.widths = [MAX_H, MAX_H, MAX_H]
        self.dense = True
        self.wired = {(src, neuron) for src in range(n_in) for neuron in range(MAX_H)}
        self.links = [
            {(src, dst) for src in range(MAX_H) for dst in range(MAX_H)}
            for _ in range(2)
        ]
        self.out_of = {label: label for label in range(10)}
        self.class_neuron = {label: label for label in range(10)}
        self._blank_scores()
        self.g_ih[:, :] = 0.45
        for link in self.g_link:
            link[:, :] = 0.45
        if getattr(self, "growth", None) is not None:
            self.growth.hold()

    def reset(self) -> None:
        self.become_base(self.n_in)

    def _layer_width(self, layer: int) -> int:
        if layer >= self.n_layers:
            return 0
        return self.widths[layer]

    def _active_inputs(self, sample: Sample) -> list[int]:
        hot = [index for index, level in enumerate(sample.features) if level > 0.28]
        if hot:
            return hot
        return [int(np.argmax(sample.features))]

    def _drop_neuron(self, layer: int) -> None:
        removed = self.widths[layer] - 1
        self.widths[layer] = removed
        if layer == 0:
            self.wired = {edge for edge in self.wired if edge[1] != removed}
            self.class_neuron = {
                key: value for key, value in self.class_neuron.items() if value != removed
            }
        if layer > 0:
            self.links[layer - 1] = {edge for edge in self.links[layer - 1] if edge[1] != removed}
        if layer < 2:
            self.links[layer] = {edge for edge in self.links[layer] if edge[0] != removed}
        if layer == self.n_layers - 1:
            self.out_of = {key: value for key, value in self.out_of.items() if value != removed}

    def _edit(self, sample: Sample, sliders: Sliders) -> str:
        label = sample.label
        active = sorted(self._active_inputs(sample), key=lambda index: -sample.features[index])
        if label not in self.class_neuron and self.widths[0] < MAX_H:
            if self.class_neuron:
                self.widths[0] += 1
            neuron = self.widths[0] - 1
            self.class_neuron[label] = neuron
            return f"add neuron {neuron} on layer 1"
        neuron = self.class_neuron.get(label)
        if neuron is None or neuron >= self.widths[0]:
            return ""
        if label not in self.out_of:
            self.out_of[label] = neuron
            return f"connect neuron {neuron} to class {label}"
        if not any(src_neuron == neuron for _, src_neuron in self.wired):
            self.wired.add((active[0], neuron))
            return f"connect input {active[0]} to neuron {neuron}"
        if (
            self.stalled_for >= sliders.stall_limit
            and self.n_layers < 3
            and self.widths[self.n_layers - 1] >= 2
        ):
            prev = self.n_layers - 1
            self.n_layers += 1
            self.widths[self.n_layers - 1] = 1
            self.links[prev].add((min(neuron, self.widths[prev] - 1), 0))
            return f"add neuron 0 on layer {self.n_layers}"
        if self.stalled_for >= sliders.stall_limit:
            for layer in range(1, self.n_layers):
                if self.widths[layer] < self.widths[layer - 1] and self.widths[layer] < MAX_H:
                    dst = self.widths[layer]
                    src = min(dst, self.widths[layer - 1] - 1)
                    self.widths[layer] += 1
                    self.links[layer - 1].add((src, dst))
                    return f"add neuron {dst} on layer {layer + 1}"
            for layer in range(self.n_layers - 1, -1, -1):
                width = self.widths[layer]
                if width <= 1 or self.n_layers < 3:
                    continue
                if layer == 0 and width <= len(self.class_neuron):
                    continue
                if layer == self.n_layers - 1:
                    strength = float(self.g_ho[:width].mean())
                elif layer == 0:
                    strength = float(self.g_ih[:, :width].mean())
                else:
                    strength = float(self.g_link[layer - 1][:, :width].mean())
                if strength <= sliders.quiet:
                    self._drop_neuron(layer)
                    return f"remove neuron {width - 1} on layer {layer + 1}"
        for src in active:
            if (src, neuron) not in self.wired:
                self.wired.add((src, neuron))
                return f"connect input {src} to neuron {neuron}"
        return ""

    def _path(self, neuron: int) -> list[tuple[int, int]]:
        path = [(0, neuron)]
        current = neuron
        for hop in range(self.n_layers - 1):
            nxt = next((dst for src, dst in self.links[hop] if src == current), None)
            if nxt is None or nxt >= self._layer_width(hop + 1):
                break
            current = nxt
            path.append((hop + 1, current))
        return path

    def _readout(self, fired: int, label: int) -> tuple[int | None, float]:
        scores = self.g_ho[fired].astype(float)
        shifted = scores - float(scores.max())
        exp = np.exp(np.clip(shifted * 8.0, -20, 20))
        prob = exp / float(exp.sum())
        loss = float(1.0 - float(prob[label]))
        order = np.sort(scores)
        margin = float(order[-1] - order[-2]) if scores.size > 1 else 0.0
        if margin < 0.05 or int(np.sum(np.isclose(scores, float(scores.max())))) != 1:
            return None, loss
        return int(scores.argmax()), loss

    def _clip(self, value: float) -> float:
        return float(min(1.0, max(0.0, value)))

    def _learn(self, features: tuple[float, ...], neuron: int, label: int, pred: int | None, rule: str) -> None:
        name = rule.lower()
        rewarded = pred == label
        if name.startswith("oja"):
            eta, out_step, depress = 0.05, 0.025, 0.0
        elif name.startswith("r-"):
            eta, out_step, depress = (0.07, 0.06, 0.012) if rewarded else (0.02, 0.012, 0.0)
        elif name.startswith("stdp"):
            eta, out_step, depress = 0.06, 0.035, 0.0
        else:
            eta, out_step, depress = 0.08, 0.07, 0.012
        for index, level in enumerate(features):
            if index >= self.g_ih.shape[0]:
                break
            weight = float(self.g_ih[index, neuron])
            if name.startswith("oja"):
                delta = eta * (level - weight * weight)
            elif name.startswith("stdp"):
                delta = eta * level if level > 0.28 else -eta * 0.4
            elif name.startswith("r-"):
                delta = eta * level if (rewarded and level > 0.28) else (-eta * 0.2 if level > 0.28 else 0.0)
            else:
                delta = eta * level if level > 0.28 else -eta * 0.04
            self.g_ih[index, neuron] = self._clip(weight + delta)
        self.g_ho[neuron, label] = self._clip(float(self.g_ho[neuron, label]) + out_step)
        if depress:
            for other in range(10):
                if other != label:
                    self.g_ho[neuron, other] = self._clip(float(self.g_ho[neuron, other]) - depress)
        elif pred is not None and pred != label:
            self.g_ho[neuron, pred] = self._clip(float(self.g_ho[neuron, pred]) - 0.02)

    def _power(self, features: tuple[float, ...]) -> tuple[int, int, int]:
        """Synaptic events. A spike is delivered on existing outgoing wires only.

        A first-layer neuron fires when that sum reaches FIRE_L0. A deeper
        neuron fires at FIRE_H, above one spike and above an untrained
        fan-in of 16. Silent neurons add nothing further.
        """
        levels = self._cell_levels(features)
        active = {index for index, level in enumerate(levels) if level > 0.28 and index < self.n_in}
        if not active and levels.size:
            active = {int(np.argmax(levels[: self.n_in]))}
        width0 = self._layer_width(0)
        current = np.zeros(width0, dtype=float)
        synapses = 0
        if self.dense:
            synapses += len(active) * width0
            for index in active:
                current += self.g_ih[index, :width0]
        else:
            for src, neuron in self.wired:
                if src in active and neuron < width0 and src < levels.size:
                    current[neuron] += float(self.g_ih[src, neuron]) * float(levels[src])
                    synapses += 1
        fired: list[set[int]] = [
            {neuron for neuron in range(width0) if current[neuron] >= FIRE_L0},
            set(),
            set(),
        ]
        for layer in range(min(2, self.n_layers - 1)):
            left = self._layer_width(layer)
            right = self._layer_width(layer + 1)
            if right == 0 or not fired[layer]:
                break
            arrived = np.zeros(right, dtype=float)
            if self.dense:
                sources = [src for src in fired[layer] if src < left]
                synapses += len(sources) * right
                for src in sources:
                    arrived += self.g_link[layer][src, :right]
            else:
                for src, dst in self.links[layer]:
                    if src in fired[layer] and src < left and dst < right:
                        arrived[dst] += float(self.g_link[layer][src, dst])
                        synapses += 1
            fired[layer + 1] = {dst for dst in range(right) if arrived[dst] >= FIRE_H}
        for neuron in self.out_of.values():
            if neuron >= width0:
                continue
            layer, shown = self._path(neuron)[-1]
            if shown in fired[layer]:
                synapses += 1
        neurons_fired = sum(len(group) for group in fired)
        return synapses, neurons_fired, synapses

    def _pool_grid(self, features: tuple[float, ...]) -> np.ndarray:
        values = np.asarray(features, dtype=float)
        if self.n_in == MAX_IN and values.size >= MAX_IN:
            image = values[:MAX_IN].reshape(28, 28)
            block = 28 // GRID
            return image.reshape(GRID, block, GRID, block).mean(axis=(1, 3))
        flat = np.zeros(GRID * GRID)
        flat[: min(flat.size, values.size)] = values[: flat.size]
        return flat.reshape(GRID, GRID)

    def _host_input(self, cell: int) -> int:
        if self.n_in == MAX_IN:
            row, col = divmod(int(cell), GRID)
            block = 28 // GRID
            return (row * block) * 28 + col * block
        return int(cell) % max(self.n_in, 1)

    def _cell_levels(self, features: tuple[float, ...]) -> np.ndarray:
        """Per-pixel levels. Each 2×2 anchor carries the brighter pixel of that pair."""
        values = np.asarray(features[: self.n_in], dtype=float)
        if self.n_in != MAX_IN or values.size < MAX_IN:
            return values
        image = values[:MAX_IN].reshape(28, 28)
        block = 28 // GRID
        pooled = image.reshape(GRID, block, GRID, block).max(axis=(1, 3))
        lifted = values.copy()
        for row in range(GRID):
            for col in range(GRID):
                lifted[(row * block) * 28 + col * block] = pooled[row, col]
        return lifted

    def _lit_pixel(self, src: int, features: tuple[float, ...]) -> int:
        if self.n_in != MAX_IN or src >= MAX_IN:
            return src
        block = 28 // GRID
        row, col = divmod(int(src), 28)
        if row % block or col % block:
            return src
        image = np.asarray(features[:MAX_IN], dtype=float).reshape(28, 28)
        patch = image[row : row + block, col : col + block]
        off = np.unravel_index(int(np.argmax(patch)), patch.shape)
        return (row + int(off[0])) * 28 + (col + int(off[1]))

    def _satisfied(self, step: dict) -> bool:
        layer = int(step["layer"])
        if step["op"] == "layer":
            return self.n_layers > layer and self.widths[layer] >= 1
        if step["op"] == "neuron":
            return layer < self.n_layers and self.widths[layer] > int(step["index"])
        if layer == 0:
            return (self._host_input(step["src"]), int(step["dst"])) in self.wired
        if layer - 1 >= len(self.links):
            return False
        return (int(step["src"]), int(step["dst"])) in self.links[layer - 1]

    def _eligible(self, step: dict, features: tuple[float, ...]) -> bool:
        if step["op"] != "connect" or int(step["layer"]) != 0:
            return True
        cell = int(step["src"])
        if self.n_in == MAX_IN and len(features) >= MAX_IN:
            row, col = divmod(cell, GRID)
            block = 28 // GRID
            image = np.asarray(features[:MAX_IN], dtype=float).reshape(28, 28)
            patch = image[row * block : (row + 1) * block, col * block : (col + 1) * block]
            return float(patch.max()) > 0.28
        grid = self._pool_grid(features).reshape(-1)
        return cell < grid.size and float(grid[cell]) > 0.28

    def _apply_growth_step(self, step: dict) -> None:
        layer = int(step["layer"])
        if step["op"] == "layer":
            self.n_layers = max(self.n_layers, layer + 1)
            if self.widths[layer] < 1:
                self.widths[layer] = 1
        elif step["op"] == "neuron":
            self.n_layers = max(self.n_layers, layer + 1)
            self.widths[layer] = max(self.widths[layer], int(step["index"]) + 1)
        else:
            dst = int(step["dst"])
            if layer == 0:
                self.wired.add((self._host_input(step["src"]), dst))
            else:
                self.links[layer - 1].add((int(step["src"]), dst))
        try:
            self.session.enable_step(step)
        except Exception:
            pass

    def _step_text(self, step: dict) -> str:
        if step["op"] == "layer":
            return f"add hidden layer {int(step['layer']) + 1}"
        if step["op"] == "neuron":
            return f"add neuron {step['index']} on layer {int(step['layer']) + 1}"
        if int(step["layer"]) == 0:
            return f"enable connection from cell {step['src']} to neuron {step['dst']}"
        return f"enable connection {step['src']} to {step['dst']} on layer {int(step['layer']) + 1}"

    def _snap(self) -> tuple:
        return (
            self.n_layers,
            list(self.widths),
            set(self.wired),
            [set(links) for links in self.links],
            self.g_ih.copy(),
            [link.copy() for link in self.g_link],
            self.g_ho.copy(),
            dict(self.out_of),
            dict(self.class_neuron),
            self.last_neuron,
            dict(self._template_n),
        )

    def _restore(self, snap: tuple) -> None:
        (
            self.n_layers,
            self.widths,
            self.wired,
            self.links,
            self.g_ih,
            self.g_link,
            self.g_ho,
            self.out_of,
            self.class_neuron,
            self.last_neuron,
            self._template_n,
        ) = snap

    def _soft(self, features: tuple[float, ...], label: int) -> tuple:
        levels = self._cell_levels(features)
        active = {index for index, level in enumerate(levels) if level > 0.28 and index < self.n_in}
        if not active and levels.size:
            active = {int(np.argmax(levels[: self.n_in]))}
        width0 = self._layer_width(0)
        if width0 == 0:
            self._activity = np.zeros(0)
            return None, 1.0, 0.0, None, 0.0, []
        current = np.zeros(width0)
        self._activity = current
        hot = []
        for src, neuron in self.wired:
            if src in active and neuron < width0 and src < levels.size:
                current[neuron] += float(self.g_ih[src, neuron]) * float(levels[src])
        for neuron in range(width0):
            if current[neuron] > 0:
                hot.append(neuron)
        act = current
        for hop in range(max(0, self.n_layers - 1)):
            right = self._layer_width(hop + 1)
            if right == 0:
                break
            nxt = np.zeros(right)
            for src, dst in self.links[hop]:
                if src < len(act) and dst < right:
                    nxt[dst] += float(act[src]) * float(self.g_link[hop][src, dst])
            act = nxt
        signal = float(np.sum(current))
        match = self._match(levels)
        if self.class_neuron:
            logits = self._class_logits(match)
            score = self._owner_score(match, label)
        elif signal <= 0:
            return None, 1.0, 0.0, None, 0.0, hot
        else:
            weights = current / signal
            logits = np.zeros(10)
            for neuron, weight in enumerate(weights):
                logits += weight * self.g_ho[min(neuron, MAX_H - 1)]
            shifted = logits - float(logits.max())
            exp = np.exp(np.clip(shifted, -20, 20))
            prob = exp / float(exp.sum())
            score = float(prob[label])
        if float(np.max(np.abs(logits))) < 1e-8:
            return None, 1.0, score, None, signal, hot
        shown = int(np.argmax(current))
        order = np.sort(logits)
        pred = None
        if float(order[-1] - order[-2]) > 1e-6:
            pred = int(np.argmax(logits))
        return pred, 1.0 - score, score, shown, signal, hot

    def _owner(self, label: int) -> int | None:
        """Each class keeps one neuron. The engine never reads this; only the core does."""
        width = self._layer_width(0)
        if width <= 0:
            return None
        bound = self.class_neuron.get(label)
        if bound is not None and bound < width:
            return bound
        counts = [0] * width
        for cls, neuron in self.class_neuron.items():
            if cls != label and neuron < width:
                counts[neuron] += 1
        free = [neuron for neuron, count in enumerate(counts) if count == 0]
        if not free:
            return None
        choice = free[0]
        self.class_neuron[label] = choice
        self.out_of[label] = choice
        return choice

    def _match(self, levels: np.ndarray) -> np.ndarray:
        """Cosine of each neuron's wires against the input, so a louder weight does not win."""
        width = self._layer_width(0)
        dot = np.zeros(width)
        energy = np.zeros(width)
        power = np.zeros(width)
        for src, neuron in self.wired:
            if neuron >= width or src >= levels.size:
                continue
            weight = float(self.g_ih[src, neuron])
            level = float(levels[src])
            dot[neuron] += weight * level
            energy[neuron] += weight * weight
            power[neuron] += level * level
        match = np.zeros(width)
        alive = (energy > 0) & (power > 0)
        match[alive] = dot[alive] / np.sqrt(energy[alive] * power[alive])
        return match

    def _owner_score(self, current: np.ndarray, label: int) -> float:
        """How strongly this class's own neuron responds. Other neurons do not change it."""
        neuron = self.class_neuron.get(label)
        if neuron is None or neuron >= len(current):
            return 0.0
        row = np.asarray(self.g_ho[neuron], dtype=float)
        favor = float(row[label] - float(row.mean()))
        if favor <= 0:
            return 0.0
        raw = float(current[neuron]) * favor
        return float(raw / (raw + 0.5))

    def _class_logits(self, current: np.ndarray) -> np.ndarray:
        logits = np.zeros(10)
        width = len(current)
        for cls, neuron in self.class_neuron.items():
            if neuron >= width:
                continue
            row = np.asarray(self.g_ho[neuron], dtype=float)
            centered = row - float(row.mean())
            logits += float(current[neuron]) * centered
        return logits

    def _learn_growth(self, features: tuple[float, ...], label: int, pred: int | None, rule: str, hot: list[int]) -> None:
        features = tuple(float(v) for v in self._cell_levels(features))
        owner = self._owner(label)
        if owner is not None:
            before = self.g_ih[:, owner].copy()
            self._learn(features, owner, label, pred, rule)
            seen = np.zeros(self.g_ih.shape[0], dtype=float)
            seen[: len(features)] = features
            count = self._template_n.get(owner, 0) + 1
            self._template_n[owner] = count
            self.g_ih[:, owner] = before * ((count - 1) / count) + seen / count
        for hop in range(max(0, self.n_layers - 1)):
            for src, dst in list(self.links[hop]):
                if src < MAX_H and dst < MAX_H:
                    self.g_link[hop][src, dst] = self._clip(float(self.g_link[hop][src, dst]) + 0.02)

    def _grow(self, sample: Sample, rule: str) -> tuple:
        grid = self._pool_grid(sample.features)
        step = self.growth.propose(
            grid,
            self._satisfied,
            lambda item: self._eligible(item, sample.features),
        )
        if step is None:
            pred, loss, _score, neuron, _signal, hot = self._soft(sample.features, sample.label)
            self._learn_growth(sample.features, sample.label, pred, rule, hot)
            pred, loss, _score, neuron, _signal, hot = self._soft(sample.features, sample.label)
            self.last_neuron = neuron
            return pred, loss, "", self.growth.describe()
        _pred, _loss, before_score, _neuron, before, _hot = self._soft(sample.features, sample.label)
        snap = self._snap()
        claimed = True
        if step["op"] in ("layer", "neuron"):
            self._expansion_snap = snap
            self._apply_growth_step(step)
            seed = self.growth.propose(
                grid,
                self._satisfied,
                lambda item: self._eligible(item, sample.features),
            )
            if seed is None:
                self._restore(snap)
                self.growth.cancel_expansion()
                self._learn_growth(sample.features, sample.label, None, rule, [])
                pred, loss, _score, neuron, _signal, hot = self._soft(sample.features, sample.label)
                self.last_neuron = neuron
                return pred, loss, "", self.growth.describe()
            step = seed
            claimed = False
        self._apply_growth_step(step)
        self._learn_growth(sample.features, sample.label, None, rule, [])
        if self.growth.expand is not None:
            dst = 0 if self.growth.expand["op"] == "layer" else int(self.growth.expand["index"])
            claimed = self.class_neuron.get(sample.label) == dst and int(self.growth.expand["layer"]) == 0
        pred, loss, score, neuron, signal, hot = self._soft(sample.features, sample.label)
        verdict = self.growth.judge(score, signal > before + 1e-6, baseline=before_score, claimed=claimed)
        if verdict in ("undo", "undo_expansion"):
            self._restore(self._expansion_snap if verdict == "undo_expansion" and self._expansion_snap is not None else snap)
            self._learn_growth(sample.features, sample.label, None, rule, [])
            pred, loss, score, neuron, signal, hot = self._soft(sample.features, sample.label)
            self.last_neuron = neuron
            return pred, loss, "", self.growth.describe() + " Last step undone."
        self.last_neuron = neuron
        return pred, loss, self._step_text(step), self.growth.describe()

    def present(self, sample: Sample, learn: bool, reconfigure: bool, sliders: Sliders, rule: str = "Hebbian") -> dict:
        self.n_in = len(sample.features)
        edit = ""
        if learn and reconfigure and not self.dense:
            pred, loss, edit, reason = self._grow(sample, rule)
            teacher = self.last_neuron
        else:
            if not learn:
                reason = "Inference only. The wires stay as they are."
            else:
                reason = f"Fully connected. {rule} updates the conductances, the wires stay."
            teacher = self.class_neuron.get(sample.label)
            if teacher is not None and teacher >= self._layer_width(0):
                teacher = None
            self.last_neuron = teacher
            if teacher is None and not self.dense:
                pred, loss, _score, neuron, _signal, hot = self._soft(sample.features, sample.label)
                self.last_neuron = neuron
                teacher = neuron
            elif teacher is None:
                pred, loss = None, 1.0
            else:
                pred, loss = self._readout(teacher, sample.label)
            if learn and teacher is not None and self.dense:
                self._learn(sample.features, teacher, sample.label, pred, rule)
        try:
            self.session.router.route(src=int(sample.evidence) % 64, dst=(teacher or 0) % 8, layer=0)
        except Exception:
            pass
        ok = pred == sample.label

        energy, neurons_used, synapses = self._power(sample.features)
        live = sum(self._layer_width(layer) for layer in range(3))
        util = live / float(3 * MAX_H)
        self.last_energy = energy
        self.last_util = util
        self.last_spikes = (neurons_used, synapses, live)
        self.energy_total += energy
        self.energy_hist.append(energy)
        self.util_hist.append(util)
        self.loss_hist.append(loss)
        self.seen += 1
        self.class_seen[sample.label] += 1
        if ok:
            self.correct += 1
            self.class_correct[sample.label] += 1
        self.recent.append((sample.label, bool(ok)))
        window = self.recent[-80:]
        accuracy = sum(hit for _, hit in window) / len(window)
        by_class: dict[int, list[int]] = {}
        for label, hit in window:
            by_class.setdefault(label, [0, 0])
            by_class[label][1] += 1
            by_class[label][0] += int(hit)
        if edit.startswith("add neuron") or edit.startswith("remove"):
            self.stalled_for = 0
        else:
            self.stalled_for += 1
        self.last_accuracy = accuracy
        recalls = [hits / count for hits, count in by_class.values() if count]
        try:
            summary = self.session.router.metrics.get_summary()
            routed, dropped = summary["routed"], summary["dropped"]
        except Exception:
            routed, dropped = 0, 0
        return {
            "pred": pred,
            "ok": ok,
            "reason": reason,
            "edit": edit,
            "accuracy": accuracy,
            "recall": sum(recalls) / len(recalls) if recalls else 0.0,
            "loss": sum(self.loss_hist[-80:]) / len(self.loss_hist[-80:]),
            "energy": energy,
            "util": util,
            "routed": routed,
            "dropped": dropped,
        }


class LiveDemo(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Reconfigurable spiking network")
        self.configure(bg=APP)
        self.geometry("1360x860")
        self.minsize(1180, 760)
        self.pools: dict | None = None
        self.demo = Demo()
        self.job = None
        self.cursor = {"train": 0, "test": 0}
        self._catalog: list[Sample] = []
        self._ready = False
        self._pending: Sample | None = None
        self._style()
        self._build()
        self.after(80, self._load)

    def _style(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=CARD, foreground=INK, font=("Segoe UI", 9))
        style.configure("TFrame", background=APP)
        style.configure("Card.TFrame", background=CARD)
        style.configure("TLabel", background=APP, foreground=INK, font=("Segoe UI", 9))
        style.configure("Card.TLabel", background=CARD, foreground=INK, font=("Segoe UI", 9))
        style.configure("TRadiobutton", background=CARD, foreground=INK, font=("Segoe UI", 9))
        style.map("TRadiobutton", background=[("active", CARD)])
        style.configure(
            "Paper.TButton", background="#f5f5f5", foreground=INK, bordercolor="#b3b3b3",
            lightcolor="#f5f5f5", darkcolor="#b3b3b3", padding=(8, 3), font=("Segoe UI", 9),
        )
        style.map("Paper.TButton", background=[("active", "#e1e1e1"), ("pressed", "#d4d4d4")])
        style.configure(
            "Primary.TButton", background=NAVY, foreground="#ffffff", bordercolor=NAVY,
            lightcolor=NAVY, darkcolor=NAVY, padding=(8, 3), font=("Segoe UI", 9),
        )
        style.map("Primary.TButton", background=[("active", "#0d66d0"), ("pressed", "#095aba")])
        style.configure(
            "TCombobox", fieldbackground=PAPER, background=PAPER, foreground=INK,
            bordercolor=LINE, arrowcolor=INK, padding=3,
        )

    def _panel(self, parent: tk.Misc, title: str) -> tuple[tk.Frame, tk.Frame]:
        shell = tk.Frame(parent, bg=LINE, bd=0, highlightthickness=0)
        inner = tk.Frame(shell, bg=CARD)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(
            inner, text=title, bg=HEAD, fg=INK, anchor="w",
            font=("Segoe UI", 9), padx=8, pady=3,
        ).pack(fill="x")
        tk.Frame(inner, bg=LINE, height=1).pack(fill="x")
        body = tk.Frame(inner, bg=CARD)
        body.pack(fill="both", expand=True)
        return shell, body

    def _build(self) -> None:
        self.columnconfigure(1, weight=1)
        self.columnconfigure(0, minsize=296)
        self.rowconfigure(1, weight=1)

        bar = tk.Frame(self, bg="#f7f7f7", height=36)
        bar.grid(row=0, column=0, columnspan=3, sticky="ew")
        bar.grid_propagate(False)
        tk.Label(bar, text="SNN", bg="#f7f7f7", fg=INK, font=("Segoe UI", 11, "bold"), padx=12).pack(side="left")
        tk.Label(
            bar, text="MNIST  /  Audio MNIST", bg="#f7f7f7", fg=FAINT, font=("Segoe UI", 9),
        ).pack(side="left")
        tk.Frame(bar, bg=LINE, height=1).pack(side="bottom", fill="x")

        side_shell, side = self._panel(self, "Controls")
        side_shell.grid(row=1, column=0, sticky="nsew", padx=(8, 4), pady=8)
        self._controls(side)

        center = tk.Frame(self, bg=APP)
        center.grid(row=1, column=1, sticky="nsew", padx=4, pady=8)
        center.columnconfigure(0, weight=1)
        center.rowconfigure(2, weight=1)
        stim, stim_body = self._panel(center, "Stimulus")
        stim.grid(row=0, column=0, sticky="ew")
        self.view = tk.Canvas(stim_body, bg=PAPER, height=210, highlightthickness=0)
        self.view.pack(fill="x")
        chan, chan_body = self._panel(center, "Channels")
        chan.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.channels = tk.Canvas(chan_body, bg=PAPER, height=78, highlightthickness=0)
        self.channels.pack(fill="x")
        topo, topo_body = self._panel(center, "Topology")
        topo.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.net = tk.Canvas(topo_body, bg=PAPER, highlightthickness=0)
        self.net.pack(fill="both", expand=True)

        right = tk.Frame(self, bg=APP, width=390)
        right.grid(row=1, column=2, sticky="nsew", padx=(4, 8), pady=8)
        right.grid_propagate(False)
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)
        right.rowconfigure(3, weight=1)
        info, info_body = self._panel(right, "Info")
        info.grid(row=0, column=0, sticky="ew")
        self.metrics = tk.Label(
            info_body, text="", bg=PAPER, fg=INK, justify="left", anchor="nw",
            font=("Segoe UI", 9), padx=10, pady=8,
        )
        self.metrics.pack(fill="x")
        cond, cond_body = self._panel(right, "Conductance")
        cond.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        self.cond = tk.Canvas(cond_body, bg=PAPER, height=210, highlightthickness=0)
        self.cond.pack(fill="x")
        loss, loss_body = self._panel(right, "Loss")
        loss.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.loss = tk.Canvas(loss_body, bg=PAPER, highlightthickness=0)
        self.loss.pack(fill="both", expand=True)
        energy, energy_body = self._panel(right, "Power")
        energy.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        self.energy = tk.Canvas(energy_body, bg=PAPER, highlightthickness=0)
        self.energy.pack(fill="both", expand=True)

        foot = tk.Frame(self, bg="#f7f7f7", height=26)
        foot.grid(row=2, column=0, columnspan=3, sticky="ew")
        foot.grid_propagate(False)
        tk.Frame(foot, bg=LINE, height=1).pack(fill="x")
        self.reason = tk.Label(
            foot, text="Loading MNIST and Audio MNIST.", bg="#f7f7f7", fg=INK,
            anchor="w", font=("Segoe UI", 9), padx=10,
        )
        self.reason.pack(fill="both", expand=True)
        self._redraw()

    def _controls(self, side: tk.Frame) -> None:
        self.dataset = tk.StringVar(value="MNIST")
        for name in ("MNIST", "Audio MNIST"):
            ttk.Radiobutton(
                side, text=name, variable=self.dataset, value=name, command=self._switch_dataset,
            ).pack(anchor="w", padx=10, pady=1)
        self.reconfigure = tk.BooleanVar(value=True)
        tk.Checkbutton(
            side, text="Reconfigure while training", variable=self.reconfigure, command=self._on_mode,
            bg=CARD, fg=INK, selectcolor="#ffffff", activebackground=CARD, activeforeground=INK,
            font=("Segoe UI", 9), highlightthickness=0, anchor="w",
        ).pack(anchor="w", padx=10, pady=(8, 1))
        self.play = tk.BooleanVar(value=True)
        tk.Checkbutton(
            side, text="Play audio before sending", variable=self.play,
            bg=CARD, fg=INK, selectcolor="#ffffff", activebackground=CARD, activeforeground=INK,
            font=("Segoe UI", 9), highlightthickness=0, anchor="w",
        ).pack(anchor="w", padx=10, pady=1)
        ttk.Label(side, text="Learning rule", style="Card.TLabel").pack(anchor="w", padx=10, pady=(8, 0))
        self.rule = ttk.Combobox(
            side, state="readonly", width=28,
            values=("Hebbian", "STDP", "Oja", "R-STDP"),
        )
        self.rule.current(0)
        self.rule.pack(anchor="w", padx=10, pady=(0, 2))

        self.stall = self._slider(side, "Stall limit", 1, 8, DEFAULTS["stall"])
        self.step = self._slider(side, "Step size", 1, 4, DEFAULTS["step"])
        self.strong = self._slider(side, "Strong path", 0, 100, DEFAULTS["strong"])
        self.quiet = self._slider(side, "Quiet path", 0, 100, DEFAULTS["quiet"])

        row = tk.Frame(side, bg=CARD)
        row.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Button(row, text="Train", command=self._train, style="Primary.TButton").pack(side="left", padx=2)
        ttk.Button(row, text="Stop", command=self._stop, style="Paper.TButton").pack(side="left", padx=2)
        row2 = tk.Frame(side, bg=CARD)
        row2.pack(fill="x", padx=8, pady=2)
        ttk.Button(row2, text="Auto test", command=self._auto, style="Paper.TButton").pack(side="left", padx=2)
        ttk.Button(row2, text="Send one", command=self._send_one, style="Paper.TButton").pack(side="left", padx=2)
        row3 = tk.Frame(side, bg=CARD)
        row3.pack(fill="x", padx=8, pady=2)
        ttk.Button(row3, text="Reset network", command=self._reset, style="Paper.TButton").pack(side="left", padx=2)
        ttk.Button(row3, text="Reset parameters", command=self._reset_parameters, style="Paper.TButton").pack(side="left", padx=2)

        ttk.Label(side, text="One sample", style="Card.TLabel").pack(anchor="w", padx=10, pady=(6, 0))
        self.sample = ttk.Combobox(side, state="readonly", width=32)
        self.sample.pack(anchor="w", padx=10, pady=4)
        ttk.Label(
            side,
            text="Checked: one neuron or one wire per step, from a single neuron. Unchecked: 3×16, fully connected.",
            style="Card.TLabel",
            wraplength=260,
            foreground=FAINT,
        ).pack(anchor="w", padx=10, pady=(6, 8))

    def _slider(self, parent: tk.Frame, label: str, lo: int, hi: int, start: int) -> tk.Scale:
        ttk.Label(parent, text=label, style="Card.TLabel").pack(anchor="w", padx=10, pady=(6, 0))
        scale = tk.Scale(
            parent, from_=lo, to=hi, orient="horizontal", bg=CARD, fg=INK,
            troughcolor="#c8c8c8", highlightthickness=0, length=250, font=("Segoe UI", 8),
            activebackground=NAVY, sliderrelief="flat", bd=0,
        )
        scale.set(start)
        scale.pack(anchor="w", padx=10)
        return scale

    def _sliders(self) -> Sliders:
        return Sliders(
            stall_limit=int(self.stall.get()),
            step=int(self.step.get()),
            strong=int(self.strong.get()) / 100,
            quiet=int(self.quiet.get()) / 100,
            mode=1,
        )

    def _load(self) -> None:
        try:
            self.pools = build_pools(self._note)
        except Exception as exc:
            self.reason.configure(text=f"Could not load the corpora. {exc}")
            return
        self._ready = True
        self._fill_samples()
        self.reason.configure(text="Ready. Train reconfigures when the box is checked. Send one plays Audio MNIST first.")

    def _note(self, message: str) -> None:
        self.reason.configure(text=message)
        self.update_idletasks()

    def _fill_samples(self) -> None:
        if not self.pools:
            return
        frames = self.pools[self.dataset.get()]["test"] + self.pools[self.dataset.get()]["train"]
        self._catalog = frames
        labels = []
        for frame in frames:
            speaker = ""
            if frame.audio_path:
                speaker = "  speaker " + frame.audio_path.replace("\\", "/").split("/")[-2]
            labels.append(f"{frame.dataset}  #{frame.index:03d}  class {frame.label}{speaker}")
        self.sample["values"] = labels
        if labels:
            self.sample.current(0)

    def _stop(self) -> None:
        if self.job is not None:
            self.after_cancel(self.job)
            self.job = None
        self._pending = None
        winsound.PlaySound(None, winsound.SND_PURGE)

    def _switch_dataset(self) -> None:
        self._fill_samples()
        if self._ready:
            self._stop()
            self._on_mode()

    def _n_in(self) -> int:
        return MAX_IN if self.dataset.get() == "MNIST" else 32

    def _on_mode(self) -> None:
        if not self._ready:
            return
        self._stop()
        self._apply_mode()
        if self.reconfigure.get():
            self.reason.configure(text="Reconfiguration starts from one neuron and no wires.")
        else:
            self.reason.configure(text="Fully connected. Three layers, 16 neurons each.")

    def _apply_mode(self) -> None:
        if self.reconfigure.get():
            self.demo.become_base(self._n_in())
        else:
            self.demo.become_full(self._n_in())
        self.cursor = {"train": 0, "test": 0}
        self._redraw()

    def _reset(self) -> None:
        self._stop()
        self._apply_mode()
        self.reason.configure(text="Network reset to the mode selected on the left.")

    def _reset_parameters(self) -> None:
        self.stall.set(DEFAULTS["stall"])
        self.step.set(DEFAULTS["step"])
        self.strong.set(DEFAULTS["strong"])
        self.quiet.set(DEFAULTS["quiet"])
        self.reconfigure.set(True)
        self.play.set(True)
        self.rule.current(0)
        self._on_mode()
        self.reason.configure(text="Parameters restored: stall 3, step 2, strong 0.55, quiet 0.20, Hebbian.")

    def _train(self) -> None:
        if not self._ready:
            return
        self._stop()
        self._apply_mode()
        self._tick("train", True)

    def _auto(self) -> None:
        if not self._ready:
            return
        self._stop()
        self._tick("test", False)

    def _tick(self, split: str, learn: bool) -> None:
        frames = self.pools[self.dataset.get()][split]
        frame = frames[self.cursor[split] % len(frames)]
        self.cursor[split] += 1
        self._begin(frame, learn, split)

    def _send_one(self) -> None:
        if not self._ready:
            return
        self._stop()
        label = self.sample.get()
        for frame in self._catalog:
            text = self._sample_text(frame)
            if text == label:
                self._begin(frame, False, None)
                return

    def _sample_text(self, frame: Sample) -> str:
        speaker = ""
        if frame.audio_path:
            speaker = "  speaker " + frame.audio_path.replace("\\", "/").split("/")[-2]
        return f"{frame.dataset}  #{frame.index:03d}  class {frame.label}{speaker}"

    def _begin(self, frame: Sample, learn: bool, split: str | None) -> None:
        self._pending = frame
        self._draw_input(frame, None)
        self._draw_channels(frame)
        wait = 30
        if frame.audio_path and self.play.get():
            try:
                winsound.PlaySound(frame.audio_path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
                wait = min(1200, max(450, frame.duration_ms))
                self.caption_text(f"Playing class {frame.label}, then sending it.")
            except RuntimeError:
                self.caption_text(f"Could not play class {frame.label}. Sending it.")
        self.job = self.after(wait, lambda: self._finish(frame, learn, split))

    def caption_text(self, text: str) -> None:
        self.reason.configure(text=text)

    def _finish(self, frame: Sample, learn: bool, split: str | None) -> None:
        if self._pending is not frame:
            return
        self._pending = None
        result = self.demo.present(
            frame, learn, bool(self.reconfigure.get()), self._sliders(), self.rule.get() or "Hebbian",
        )
        pred = "—" if result["pred"] is None else str(result["pred"])
        verdict = "correct" if result["ok"] else "miss"
        self.reason.configure(text=f"class {frame.label}  →  {pred}   {verdict}.  {result['reason']}  {result['edit']}".strip())
        self._draw_metrics(result)
        self._draw_input(frame, result["ok"])
        self._draw_channels(frame)
        self._draw_net(frame)
        self._draw_cond()
        self._draw_loss()
        self._draw_energy()
        if split is not None:
            self.job = self.after(140, lambda: self._tick(split, learn))

    def _draw_metrics(self, result: dict) -> None:
        neurons_used, synapses, live = self.demo.last_spikes
        self.metrics.configure(
            text=(
                f"Accuracy        {result['accuracy'] * 100:6.1f} %\n"
                f"Macro recall    {result['recall'] * 100:6.1f} %\n"
                f"Loss            {result['loss']:6.3f}\n"
                f"Samples         {self.demo.seen:6d}\n"
                f"Power           {result['energy']:6d}\n"
                f"Mean power      {self.demo.energy_total / self.demo.seen:6.0f}\n"
                f"Neurons fired   {neurons_used:6d} / {live}\n"
                f"Synaptic events {synapses:6d}\n"
                f"Utilization     {result['util'] * 100:6.1f} %\n"
                f"Routed          {result['routed']:6d}\n"
                f"Dropped         {result['dropped']:6d}"
            )
        )

    def _redraw(self) -> None:
        self.metrics.configure(
            text=(
                "Accuracy             —\n"
                "Macro recall         —\n"
                "Loss                 —\n"
                "Samples              0\n"
                "Power                —\n"
                "Mean power           —\n"
                "Neurons fired        —\n"
                "Synaptic events      —\n"
                "Utilization          —\n"
                "Routed               0\n"
                "Dropped              0"
            )
        )
        for canvas in (self.view, self.channels, self.net, self.cond, self.loss, self.energy):
            canvas.delete("all")
        self.view.create_text(
            20, 28, anchor="w", fill=FAINT, font=("Segoe UI", 12),
            text="Train, auto-test, or send one sample.",
        )
        self.channels.create_text(
            20, 36, anchor="w", fill=FAINT, font=("Segoe UI", 11),
            text="Inputs from the current sample.",
        )
        self._draw_net(None)
        self._draw_cond()
        self._draw_loss()
        self._draw_energy()

    def _draw_input(self, frame: Sample, ok: bool | None) -> None:
        self.view.delete("all")
        self.view.update_idletasks()
        if frame.dataset == "MNIST":
            cell = 6
            ox, oy = 16, 16
            for y, row in enumerate(frame.grid):
                for x, value in enumerate(row):
                    shade = 255 - int(value)
                    color = f"#{shade:02x}{shade:02x}{shade:02x}"
                    self.view.create_rectangle(
                        ox + x * cell, oy + y * cell, ox + (x + 1) * cell - 1, oy + (y + 1) * cell - 1,
                        fill=color, width=0,
                    )
            self.view.create_text(ox, oy + 28 * cell + 8, anchor="w", fill=FAINT, font=("Segoe UI", 9), text="784 inputs, one per square")
        else:
            self._draw_spectrogram(frame)
        if ok is None:
            note = "waiting to send"
            color = FAINT
        else:
            note = "correct" if ok else "miss"
            color = GREEN if ok else WRONG
        edge = max(self.view.winfo_width(), 640) - 16
        self.view.create_text(edge, 20, anchor="ne", fill=INK, font=("Segoe UI", 12), text=f"class {frame.label}")
        self.view.create_text(edge, 42, anchor="ne", fill=color, font=("Segoe UI", 12), text=note)

    def _draw_spectrogram(self, frame: Sample) -> None:
        rows = frame.height
        cols = frame.width
        cell_x, cell_y = 4, 4
        ox, oy = 16, 12
        for y, row in enumerate(frame.grid):
            draw_y = rows - 1 - y
            for x, value in enumerate(row):
                self.view.create_rectangle(
                    ox + x * cell_x, oy + draw_y * cell_y,
                    ox + (x + 1) * cell_x, oy + (draw_y + 1) * cell_y,
                    fill=_ink(value / 255.0), width=0,
                )
        base = oy + rows * cell_y + 8
        if frame.wave:
            width = cols * cell_x
            mid = base + 16
            points = []
            for i, value in enumerate(frame.wave):
                x = ox + int(i * width / max(1, len(frame.wave) - 1))
                points.extend((x, mid - int(value * 14)))
            if len(points) >= 4:
                self.view.create_line(*points, fill=NAVY, width=1)
        self.view.create_text(ox + cols * cell_x + 16, 28, anchor="w", fill=FAINT, font=("Segoe UI", 10), text="spectrogram")
        self.view.create_text(ox + cols * cell_x + 16, 48, anchor="w", fill=FAINT, font=("Segoe UI", 10), text="waveform")

    def _draw_channels(self, frame: Sample) -> None:
        self.channels.delete("all")
        self.channels.update_idletasks()
        width = max(self.channels.winfo_width(), 640)
        count = len(frame.features)
        gap = (width - 40) / max(count, 1)
        for i, level in enumerate(frame.features):
            x = 20 + i * gap
            h = 8 + int(level * 48)
            self.channels.create_rectangle(x, 64 - h, x + max(1, gap * 0.62), 64, fill=_ink(level), width=0)
            if gap >= 10:
                self.channels.create_text(x + 4, 70, anchor="n", fill=FAINT, font=("Consolas", 8), text=str(i))
        active = sum(level > 0.28 for level in frame.features)
        self.channels.create_text(
            width - 12, 8, anchor="ne", fill=FAINT, font=("Segoe UI", 9),
            text=f"{active} of {count} channels active",
        )

    def _draw_net(self, frame: Sample | None) -> None:
        self.net.delete("all")
        demo = self.demo
        n_in = demo.n_in
        height = max(self.net.winfo_height(), 320)
        width = max(self.net.winfo_width(), 720)
        square = n_in == 28 * 28
        cols = 28 if square else (8 if n_in > 16 else max(1, n_in))
        rows = max(1, (n_in + cols - 1) // cols)
        gap = max(4, min(14, int((height - 48) / rows)))
        pos = {}
        active = set()
        levels = frame.features if frame is not None else ()
        if frame is not None:
            active = {i for i, level in enumerate(frame.features) if level > 0.28}
        layer0_preview = demo._layer_width(0)
        aimed = demo.last_neuron
        if aimed is not None and layer0_preview:
            aimed = min(aimed, layer0_preview - 1)
        else:
            aimed = None
        for index in range(n_in):
            row, col = divmod(index, cols)
            x = 16 + col * gap
            y = 28 + row * gap
            pos[("in", index)] = (x + gap // 2, y + gap // 2)
            level = levels[index] if index < len(levels) else 0.0
            if square:
                shade = int(255 - level * 210)
                color = f"#{shade:02x}{shade:02x}{shade:02x}"
                self.net.create_rectangle(x, y, x + gap, y + gap, fill=color, outline="#8a8a8a", width=1)
            else:
                hot = index in active
                self.net.create_oval(x, y, x + 8, y + 8, fill="#d7ebff" if hot else PAPER, outline=NAVY if hot else LINE)
        self.net.create_text(16, 12, anchor="w", fill=FAINT, font=("Segoe UI", 9), text=f"inputs · {n_in}")
        grid_right = 16 + cols * gap
        span = max(70, (width - grid_right - 36) / 4)
        xs = [int(grid_right + 24 + span * i) for i in range(4)]

        def ys(count: int, i: int) -> int:
            return 28 + int((height - 48) * (i + 0.5) / max(count, 1))

        for layer in range(3):
            count = demo._layer_width(layer)
            title = f"layer {layer + 1} · {count}" if count else f"layer {layer + 1} · off"
            self.net.create_text(xs[layer], 12, fill=FAINT, font=("Segoe UI", 9), text=title)
            radius = 7 if count > 10 else 11
            for neuron in range(count):
                y = ys(count, neuron)
                pos[("h", layer, neuron)] = (xs[layer], y)
                self.net.create_oval(
                    xs[layer] - radius, y - radius, xs[layer] + radius, y + radius,
                    fill="#d7ebff", outline="#4a4a4a",
                )
                self.net.create_text(xs[layer], y, fill=INK, font=("Consolas", 7 if count > 10 else 8), text=str(neuron))
        for cls in range(10):
            y = ys(10, cls)
            pos[("c", cls)] = (xs[3], y)
            hot = frame is not None and cls == frame.label
            wired = cls in demo.out_of
            self.net.create_oval(
                xs[3] - 10, y - 10, xs[3] + 10, y + 10,
                fill="#d9f2e6" if hot else PAPER, outline=GREEN if wired else LINE, width=2 if hot else 1,
            )
            self.net.create_text(xs[3] + 16, y, anchor="w", fill=FAINT, font=("Consolas", 8), text=str(cls))
        self.net.create_text(xs[3], 12, fill=FAINT, font=("Segoe UI", 9), text="class")
        legend_y = height - 8
        self.net.create_line(16, legend_y, 36, legend_y, fill=NAVY, width=2)
        self.net.create_text(40, legend_y, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="this sample")
        self.net.create_line(120, legend_y, 140, legend_y, fill="#c5ced8", width=1)
        self.net.create_text(144, legend_y, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="other wires")
        self.net.create_line(230, legend_y, 250, legend_y, fill=GREEN, width=2)
        self.net.create_text(254, legend_y, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="neuron to class")

        layer0 = demo._layer_width(0)
        chain = set(demo._path(aimed)) if aimed is not None else set()
        draw_all_wires = len(demo.wired) <= 400
        for src, neuron in demo.wired:
            if src >= n_in or neuron >= layer0 or ("in", src) not in pos:
                continue
            if not draw_all_wires and src not in active:
                continue
            if square:
                shown = demo._lit_pixel(src, levels)
                row, col = divmod(shown, cols)
                x1 = 16 + (col + 1) * gap
                y1 = 28 + row * gap + gap // 2
            else:
                x1, y1 = pos[("in", src)]
            x2, y2 = pos[("h", 0, neuron)]
            live = neuron == aimed and src in active
            self.net.create_line(x1, y1, x2 - 8, y2, fill=NAVY if live else "#c5ced8", width=2 if live else 1)
        for layer in range(2):
            left = demo._layer_width(layer)
            right = demo._layer_width(layer + 1)
            for src, dst in demo.links[layer]:
                if src >= left or dst >= right:
                    continue
                x1, y1 = pos[("h", layer, src)]
                x2, y2 = pos[("h", layer + 1, dst)]
                live = (layer, src) in chain and (layer + 1, dst) in chain
                self.net.create_line(x1 + 8, y1, x2 - 8, y2, fill=NAVY if live else "#c5ced8", width=2 if live else 1)
        for label, neuron in demo.out_of.items():
            if neuron >= layer0:
                continue
            layer, shown = demo._path(neuron)[-1]
            if ("h", layer, shown) not in pos:
                continue
            x1, y1 = pos[("h", layer, shown)]
            x2, y2 = pos[("c", label)]
            self.net.create_line(x1 + 8, y1, x2 - 10, y2, fill=GREEN, arrow=tk.LAST)

    def _heat(self, canvas: tk.Canvas, matrix: np.ndarray, x0: int, y0: int, cw: int, ch: int) -> None:
        rows, cols = matrix.shape
        for r in range(rows):
            for c in range(cols):
                canvas.create_rectangle(
                    x0 + c * cw, y0 + r * ch, x0 + (c + 1) * cw - 1, y0 + (r + 1) * ch - 1,
                    fill=_ink(matrix[r, c]), width=0,
                )

    def _draw_cond(self) -> None:
        self.cond.delete("all")
        shown_h = min(MAX_H, self.demo.g_ih.shape[1])
        neuron = self.demo.last_neuron if self.demo.last_neuron is not None else 0
        neuron = min(max(neuron, 0), shown_h - 1)
        if self.demo.n_in == MAX_IN:
            weights = self.demo.g_ih[:MAX_IN, neuron].reshape(28, 28)
            self._heat(self.cond, weights, 8, 22, 5, 5)
            self.cond.create_text(36, 12, anchor="w", fill=FAINT, font=("Segoe UI", 9), text=f"weights into neuron {neuron}")
        else:
            shown_in = min(self.demo.n_in, self.demo.g_ih.shape[0])
            self._heat(self.cond, self.demo.g_ih[:shown_in, :shown_h], 8, 22, max(4, 150 // max(shown_h, 1)), max(2, 150 // max(shown_in, 1)))
            self.cond.create_text(36, 12, anchor="w", fill=FAINT, font=("Segoe UI", 9), text="input × neuron")
        self._heat(self.cond, self.demo.g_ho[:shown_h], 200, 28, 12, 10)
        self.cond.create_text(230, 12, anchor="w", fill=FAINT, font=("Segoe UI", 9), text="neuron × class")
        for i, level in enumerate((0.08, 0.35, 0.65, 1.0)):
            x = 36 + i * 28
            self.cond.create_rectangle(x, 192, x + 22, 204, fill=_ink(level), width=0)
        self.cond.create_text(160, 198, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="low  →  high")

    def _series(self, canvas: tk.Canvas, values: list[float], color: str, height: int) -> None:
        canvas.delete("all")
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 360)
        canvas.create_line(36, 12, 36, height - 22, fill=LINE)
        canvas.create_line(36, height - 22, width - 12, height - 22, fill=LINE)
        canvas.create_text(8, 16, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="1")
        canvas.create_text(8, height - 26, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="0")
        canvas.create_text(width - 12, height - 8, anchor="e", fill=FAINT, font=("Segoe UI", 8), text="sample")
        if len(values) < 2:
            canvas.create_text(width / 2, height / 2, fill=FAINT, font=("Segoe UI", 10), text="waiting for samples")
            return
        window = values[-240:]
        smooth = []
        for i, _value in enumerate(window):
            start = max(0, i - 11)
            chunk = window[start:i + 1]
            smooth.append(sum(chunk) / len(chunk))
        usable = width - 52
        step = usable / (len(smooth) - 1)
        points = []
        for i, value in enumerate(smooth):
            y = (height - 22) - max(0.0, min(1.0, value)) * (height - 40)
            points.extend((38 + i * step, y))
        canvas.create_line(*points, fill=color, width=2, smooth=True)

    def _draw_loss(self) -> None:
        self.loss.update_idletasks()
        height = max(self.loss.winfo_height(), 120)
        self._series(self.loss, self.demo.loss_hist, WRONG, height)
        if self.demo.loss_hist:
            self.loss.create_text(
                44, 14, anchor="w", fill=FAINT, font=("Segoe UI", 8),
                text="1 minus probability of the true class",
            )

    def _draw_energy(self) -> None:
        self.energy.delete("all")
        self.energy.update_idletasks()
        width = max(self.energy.winfo_width(), 360)
        height = max(self.energy.winfo_height(), 110)
        hist = self.demo.energy_hist[-240:]
        n_in = max(self.demo.n_in, 1)
        ceiling = n_in * MAX_H
        self.energy.create_line(36, 16, 36, height - 22, fill=LINE)
        self.energy.create_line(36, height - 22, width - 12, height - 22, fill=LINE)
        self.energy.create_text(4, 16, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="16×")
        self.energy.create_text(8, height - 26, anchor="w", fill=FAINT, font=("Segoe UI", 8), text="0")
        if len(hist) >= 2:
            step = (width - 52) / (len(hist) - 1)
            points = []
            for i, value in enumerate(hist):
                y = (height - 22) - (min(value, ceiling) / ceiling) * (height - 42)
                points.extend((38 + i * step, y))
            self.energy.create_line(*points, fill=NAVY, width=2, smooth=True)
        else:
            self.energy.create_text(width / 2, height / 2 - 8, fill=FAINT, font=("Segoe UI", 10), text="waiting for samples")
        mean_power = sum(self.demo.energy_hist) / len(self.demo.energy_hist) if self.demo.energy_hist else 0.0
        self.energy.create_text(
            44, 14, anchor="w", fill=FAINT, font=("Segoe UI", 8),
            text=f"synaptic events    mean {mean_power:.0f}    a neuron fires only past threshold",
        )


def main() -> None:
    LiveDemo().mainloop()


if __name__ == "__main__":
    main()
