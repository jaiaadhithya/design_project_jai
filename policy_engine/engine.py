"""Live policy. Exploit a data case, then make a large change, then search.

The matched case says how to turn the knobs: its ordered steps. The engine
takes one step. A higher score keeps it. A score that does not rise undoes it.
The engine does not settle on that case. After a run of failures, or after the
case's steps are used up, it makes a large change to a different data case.
When no case is left it takes random steps inside the built maximum.

A step is only: add a hidden layer, add one neuron in a named layer, or enable
one connection. The stored steps carry no router address.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

N_LAYERS = 3
STAGNATE = 3


def _shape_key(shape: list[int]) -> tuple[int, ...]:
    return tuple(int(value) for value in shape)


def _depth(shape: list[int]) -> int:
    return sum(1 for value in shape if int(value) > 0)


class PolicyEngine:
    def __init__(self, memory: dict, seed: int = 0):
        self.memory = memory
        self.n = int(memory["n"])
        self.rng = random.Random(seed)
        self.stagnate = STAGNATE
        self.reset()

    def reset(self) -> None:
        self.group = None
        self.case_group = None
        self.queue: list[dict] = []
        self.rule: dict | None = None
        self.cursor = 0
        self.skipped: set[str] = set()
        self.mode = "exploit"
        self.streak = 0
        self.best_score = None
        self.best_steps: list[dict] = []
        self.candidates: list[dict] = []
        self.kept: list[dict] = []
        self.pending: dict | None = None
        self.clear_active = False
        self.reason = "No case yet. The hidden network is empty."

    @staticmethod
    def _key(step: dict) -> str:
        return json.dumps(step, sort_keys=True)

    def match(self, contrast: float, density: float) -> dict:
        node = self.memory["tree"]
        while "feature" in node:
            value = contrast if node["feature"] == "contrast" else density
            node = node["high"] if value >= node["threshold"] else node["low"]
        group_id = int(node["group"])
        return self.memory["groups"][group_id]

    def _queue_for(self, group: dict) -> list[dict]:
        """Matched case first, then cases whose best shape is a different type."""
        others = [item for item in self.memory["groups"] if item["id"] != group["id"] and item["rules"]]
        own_shape = _shape_key(group["shape"])

        def distance(item: dict) -> tuple[int, int]:
            shape = _shape_key(item["shape"])
            return (abs(_depth(shape) - _depth(own_shape)), abs(int(shape[0]) - int(own_shape[0])))

        others.sort(key=distance, reverse=True)
        queue = [{"group": group["id"], "rule": group["rules"][0], "kind": "matched"}]
        for item in others:
            queue.append({"group": item["id"], "rule": item["rules"][0], "kind": "other"})
        for rule in group["rules"][1:]:
            queue.append({"group": group["id"], "rule": rule, "kind": "next-best"})
        for item in others:
            for rule in item["rules"][1:]:
                queue.append({"group": item["id"], "rule": rule, "kind": "next-best"})
        return queue

    def start(self, contrast: float, density: float) -> None:
        self.reset()
        self.group = self.match(contrast, density)
        self.queue = self._queue_for(self.group)
        self._take_rule()
        self.clear_active = False
        shape = self.rule["shape"]
        self.reason = f"Matched group {self.group['id']}. Knob order toward {shape[0]}×{shape[1]}×{shape[2]}."

    def _take_rule(self) -> bool:
        if not self.queue:
            self.mode = "search"
            self.rule = None
            self.cursor = 0
            self.streak = 0
            self.kept = []
            self.clear_active = True
            self.reason = "Data cases are exhausted. Taking random steps."
            return False
        item = self.queue.pop(0)
        self.rule = item["rule"]
        self.case_group = int(item["group"])
        self.cursor = 0
        self.streak = 0
        self.skipped = set()
        self.kept = []
        self.mode = "exploit"
        self.clear_active = True
        shape = self.rule["shape"]
        self.reason = (
            f"Large change to group {item['group']} ({item['kind']}). "
            f"Knob order toward {shape[0]}×{shape[1]}×{shape[2]}."
        )
        return True

    def _note_best(self, score: float) -> None:
        if self.best_score is not None and score <= self.best_score + 1e-9:
            return
        self.best_score = float(score)
        self.best_steps = [dict(step) for step in self.kept]
        self.candidates.append({"score": self.best_score, "steps": list(self.best_steps)})
        del self.candidates[:-4]

    def propose(self, satisfied) -> dict | None:
        if self.mode == "search" or self.rule is None:
            return self._random_step(satisfied)
        steps = self.rule["steps"]
        while self.cursor < len(steps):
            step = steps[self.cursor]
            self.cursor += 1
            if self._key(step) in self.skipped or satisfied(step):
                continue
            self.pending = step
            return step
        self._switch("This data case's steps are used up.")
        return None

    def _switch(self, why: str) -> None:
        self.pending = None
        self.kept = []
        moved = self._take_rule()
        self.clear_active = True
        if moved:
            self.reason = why + " " + self.reason

    def judge(self, score: float, baseline: float) -> str:
        """Keep a step that raises the score. Undo one that does not.

        Three failures in a row, or a run of failures below the best candidate,
        is a large change to another data case rather than settling.
        """
        step = self.pending
        self.pending = None
        improved = score > baseline + 1e-4
        if improved and step is not None:
            self.kept.append(dict(step))
            if self.best_score is None or score > self.best_score + 1e-9:
                self._note_best(score)
            self.streak = 0
            shown = "none" if self.best_score is None else f"{self.best_score:.2f}"
            self.reason = f"Kept the step. Retained best {shown}."
            return "keep"
        if step is not None:
            self.skipped.add(self._key(step))
        self.streak += 1
        below = self.best_score is not None and score < self.best_score - 1e-9
        if self.streak >= self.stagnate and (below or self.best_score is None or not improved):
            if self.mode == "search":
                self.streak = 0
                self.reason = "Score did not rise. Trying another random step."
                return "undo"
            self._switch("Score stagnated or fell below the best candidate.")
            return "switch"
        self.reason = "Score did not rise. Step undone."
        return "undo"

    def _random_step(self, satisfied) -> dict:
        self.mode = "search"
        options = []
        for layer in range(N_LAYERS):
            if not satisfied({"op": "layer", "layer": layer}):
                options.append({"op": "layer", "layer": layer})
                break
            width = 1
            while satisfied({"op": "neuron", "layer": layer, "index": width}):
                width += 1
            if width < self.n:
                options.append({"op": "neuron", "layer": layer, "index": width})
            sources = self.n * self.n if layer == 0 else width
            if layer > 0:
                previous = 1
                while satisfied({"op": "neuron", "layer": layer - 1, "index": previous}):
                    previous += 1
                sources = previous
            for _ in range(8):
                src = self.rng.randrange(max(1, sources))
                dst = self.rng.randrange(width)
                step = {"op": "connect", "layer": layer, "src": src, "dst": dst}
                if not satisfied(step):
                    options.append(step)
                    break
        if not options:
            options.append({"op": "connect", "layer": 0, "src": self.rng.randrange(self.n * self.n), "dst": 0})
        step = dict(self.rng.choice(options))
        self.pending = step
        self.reason = "Random step. The studied cases are exhausted."
        return step


def load_memory(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
