"""Checks for the live policy. These use a tiny study in memory, not the full sweep."""

from __future__ import annotations

import json

from core import steps_for
from engine import PolicyEngine


def _rule(shape: list[int]) -> dict:
    return {"shape": shape, "score": 0.5, "steps": steps_for(tuple(shape), 4)}


def memory() -> dict:
    groups = [
        {
            "id": 0,
            "shape": [4, 0, 0],
            "contrast": 0.2,
            "density": 0.1,
            "families": ["regional"],
            "members": [0],
            "rules": [_rule([4, 0, 0]), _rule([2, 0, 0])],
        },
        {
            "id": 1,
            "shape": [1, 1, 1],
            "contrast": 0.8,
            "density": 0.4,
            "families": ["shuffled"],
            "members": [1],
            "rules": [_rule([1, 1, 1])],
        },
    ]
    tree = {"feature": "contrast", "threshold": 0.5, "low": {"group": 0}, "high": {"group": 1}}
    return {"n": 4, "max_layers": 3, "groups": groups, "tree": tree}


def _never(_step: dict) -> bool:
    return False


def test_steps_name_no_router() -> None:
    steps = steps_for((2, 1, 0), 4)
    assert steps[0] == {"op": "layer", "layer": 0}
    allowed = {"op", "layer", "index", "src", "dst"}
    for step in steps:
        assert step["op"] in ("layer", "neuron", "connect")
        assert set(step) <= allowed
    blob = json.dumps(steps)
    assert "mesh" not in blob and "crossbar" not in blob and "packet" not in blob


def test_one_miss_stays_on_the_case() -> None:
    engine = PolicyEngine(memory(), seed=1)
    engine.start(0.1, 0.1)
    assert engine.case_group == 0
    step = engine.propose(_never)
    assert step is not None
    verdict = engine.judge(0.0, 0.0)
    assert verdict == "undo"
    assert engine.case_group == 0
    assert engine.mode == "exploit"
    assert engine.clear_active is False


def test_stagnation_is_a_large_change() -> None:
    engine = PolicyEngine(memory(), seed=1)
    engine.start(0.1, 0.1)
    engine.best_score = 0.4
    engine.best_steps = [{"op": "layer", "layer": 0}]
    verdicts = []
    for _ in range(3):
        step = engine.propose(_never)
        assert step is not None
        verdicts.append(engine.judge(0.1, 0.4))
    assert verdicts == ["undo", "undo", "switch"]
    assert engine.case_group == 1
    assert engine.clear_active is True
    assert engine.mode == "exploit"
    assert engine.best_score == 0.4
    assert engine.best_steps == [{"op": "layer", "layer": 0}]


def test_exhausted_cases_take_random_steps() -> None:
    engine = PolicyEngine(memory(), seed=2)
    engine.start(0.1, 0.1)
    engine.queue = []
    engine.rule = {"shape": [1, 0, 0], "steps": []}
    engine.cursor = 0
    engine.mode = "exploit"
    assert engine.propose(_never) is None
    assert engine.mode == "search"
    assert engine.clear_active is True
    step = engine.propose(_never)
    assert step is not None
    assert step["op"] in ("layer", "neuron", "connect")
    assert set(step) <= {"op", "layer", "index", "src", "dst"}


def test_best_candidate_survives_the_clear() -> None:
    engine = PolicyEngine(memory(), seed=1)
    engine.start(0.1, 0.1)
    step = engine.propose(_never)
    assert engine.judge(0.55, 0.0) == "keep"
    assert engine.best_steps[0] == step
    for _ in range(3):
        engine.propose(_never)
        verdict = engine.judge(0.1, 0.55)
    assert verdict == "switch"
    assert engine.best_score == 0.55
    assert engine.best_steps[0] == step


def test_search_keeps_going_after_a_miss() -> None:
    engine = PolicyEngine(memory(), seed=2)
    engine.start(0.1, 0.1)
    engine.mode = "search"
    engine.rule = None
    engine.queue = []
    engine.best_score = 0.4
    engine.best_steps = [{"op": "layer", "layer": 0}]
    engine.clear_active = False
    verdicts = []
    for _ in range(3):
        step = engine.propose(_never)
        assert step is not None
        assert step["op"] in ("layer", "neuron", "connect")
        verdicts.append(engine.judge(0.1, 0.4))
    assert verdicts == ["undo", "undo", "undo"]
    assert engine.mode == "search"
    assert engine.clear_active is False
    assert engine.best_score == 0.4


if __name__ == "__main__":
    test_steps_name_no_router()
    test_one_miss_stays_on_the_case()
    test_stagnation_is_a_large_change()
    test_exhausted_cases_take_random_steps()
    test_best_candidate_survives_the_clear()
    test_search_keeps_going_after_a_miss()
    print("policy ok")
