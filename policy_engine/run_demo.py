"""Run one live input through the policy and print the trace.

The hidden network starts empty. The engine follows the matched data case one
step at a time. A step that raises the score stays. A step that does not is
undone, and the engine stays on that case. After a run of failures, or after
the case's steps are used up, the active hidden network is cleared and a
different data case supplies the next knob order. The best candidate seen so
far is kept in memory. When no case is left, the steps are random.
"""

from __future__ import annotations

import json

import numpy as np

from core import LiveCore
from engine import PolicyEngine
from generate_cases import CASES_PATH, N, save_cases
from study import MEMORY_PATH, _features, save_memory, task_split


def _load() -> tuple[list[dict], dict]:
    if not CASES_PATH.is_file():
        save_cases()
    if not MEMORY_PATH.is_file():
        print("No study memory yet. Scoring the data cases first.", flush=True)
        save_memory()
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]
    memory = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    return cases, memory


def run(steps: int = 48) -> None:
    cases, memory = _load()
    case = cases[0]
    grid = np.asarray(case["grid"], dtype=float)
    contrast, density = _features(grid)
    train_x, train_y, test_x, test_y = task_split(case["family"])
    core = LiveCore(N, train_x, train_y, test_x, test_y)
    engine = PolicyEngine(memory, seed=0)
    engine.start(contrast, density)
    print(
        f"input case {case['id']} family {case['family']} "
        f"matched group {engine.group['id']} shape {engine.group['shape']}"
    )
    print(engine.reason)
    baseline = 0.0
    for tick in range(steps):
        if engine.clear_active:
            core.clear()
            engine.clear_active = False
        step = engine.propose(core.satisfied)
        if engine.clear_active:
            core.clear()
            engine.clear_active = False
            baseline = 0.0
            if step is None:
                step = engine.propose(core.satisfied)
        if step is None:
            print(f"{tick:02d}  no step  {engine.reason}")
            break
        core.apply(step)
        score = core.score()
        verdict = engine.judge(score, baseline)
        if verdict in ("undo", "switch"):
            core.undo()
        if verdict == "switch":
            core.clear()
            engine.clear_active = False
            baseline = 0.0
        elif verdict == "keep":
            baseline = score
        where = "search" if engine.mode == "search" else f"group {engine.case_group}"
        print(
            f"{tick:02d}  {step['op']:7}  score {score:.2f}  {verdict:6}  {where}  "
            f"best {engine.best_score}  {engine.reason}"
        )
    kept = len(engine.best_steps)
    print(
        f"done. mode {engine.mode}. best score {engine.best_score}. "
        f"best candidate has {kept} steps. candidates {len(engine.candidates)}. "
        f"active widths {core.widths}."
    )


if __name__ == "__main__":
    run()
