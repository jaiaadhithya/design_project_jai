"""Growth steps stay abstract, and the score decides the shape."""

from __future__ import annotations

import json

import numpy as np

from .growth import N, GrowthEngine, steps_for


def _memory() -> dict:
    first = [
        {"op": "layer", "layer": 0},
        {"op": "neuron", "layer": 0, "index": 1},
        {"op": "connect", "layer": 0, "src": 0, "dst": 0},
    ]
    second = [
        {"op": "layer", "layer": 0},
        {"op": "connect", "layer": 0, "src": 1, "dst": 0},
    ]
    group = {
        "id": 0,
        "shape": [1, 0, 0],
        "rules": [
            {"shape": [2, 0, 0], "score": 1.0, "steps": first},
            {"shape": [1, 0, 0], "score": 0.5, "steps": second},
        ],
    }
    return {"n": 4, "groups": [group], "tree": {"group": 0}}


def test_steps_name_no_router() -> None:
    steps = steps_for((2, 1, 0))
    assert steps[0] == {"op": "layer", "layer": 0}
    assert {step["op"] for step in steps} <= {"layer", "neuron", "connect"}
    text = json.dumps(steps)
    assert "mesh" not in text and "crossbar" not in text
    connects = [step for step in steps if step["op"] == "connect" and step["layer"] == 0]
    early = connects[: N * N]
    assert early[0]["dst"] == 0 and early[1]["dst"] == 1
    assert {step["dst"] for step in early} == {0, 1}
    assert len({step["src"] for step in early}) == N * N
    opened = [index for index, step in enumerate(steps) if step["op"] == "layer"]
    assert len(opened) == 2
    assert opened[1] < steps.index(connects[2])


def _key(step: dict) -> str:
    return json.dumps(step, sort_keys=True)


def test_flat_neuron_is_undone_and_a_layer_is_tried() -> None:
    engine = GrowthEngine(_memory())
    engine.width_tries = 1
    engine.depth_tries = 1
    done: set[str] = set()
    grid = np.zeros((4, 4))

    def satisfied(step: dict) -> bool:
        return _key(step) in done

    def eligible(_step: dict) -> bool:
        return True

    layer = engine.propose(grid, satisfied, eligible)
    assert layer == {"op": "layer", "layer": 0}
    assert engine.judge(0.0, False, baseline=0.0) == "keep"
    done.add(_key(layer))

    seed = engine.propose(grid, satisfied, eligible)
    assert seed["op"] == "connect" and seed["dst"] == 0
    assert engine.judge(0.4, True, baseline=0.0) == "keep"
    done.add(_key(seed))
    assert engine.kept[0] == 1

    neuron = engine.propose(grid, satisfied, eligible)
    assert neuron == {"op": "neuron", "layer": 0, "index": 1}
    assert engine.judge(0.4, False, baseline=0.4) == "keep"
    done.add(_key(neuron))

    failed = engine.propose(grid, satisfied, eligible)
    assert failed["op"] == "connect" and failed["dst"] == 1
    assert engine.judge(0.4, True, baseline=0.4) == "undo_expansion"
    done.discard(_key(neuron))
    assert engine.kept[0] == 1
    assert engine.width_closed

    deeper = engine.propose(grid, satisfied, eligible)
    assert deeper == {"op": "layer", "layer": 1}
    assert engine.judge(0.4, False, baseline=0.4) == "keep"
    done.add(_key(deeper))
    deeper_seed = engine.propose(grid, satisfied, eligible)
    assert deeper_seed["op"] == "connect" and deeper_seed["layer"] == 1
    assert engine.judge(0.4, True, baseline=0.4) == "undo_expansion"
    assert engine.depth_closed
    assert engine.kept == [1, 0, 0]


def test_dark_connection_waits() -> None:
    engine = GrowthEngine(_memory())
    grid = np.zeros((4, 4))
    done: set[str] = set()

    def satisfied(step: dict) -> bool:
        return _key(step) in done

    def eligible(step: dict) -> bool:
        return step["op"] != "connect"

    step = engine.propose(grid, satisfied, eligible)
    assert step["op"] == "layer"
    assert engine.judge(0.0, False, baseline=0.0) == "keep"
    done.add(_key(step))
    assert engine.propose(grid, satisfied, eligible) is None
    assert not engine.held


if __name__ == "__main__":
    test_steps_name_no_router()
    test_flat_neuron_is_undone_and_a_layer_is_tried()
    test_dark_connection_waits()
    print("growth ok")
