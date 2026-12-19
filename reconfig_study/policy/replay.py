"""One pass of each ZedBoard study situation through the policy and the router.

The flags are the reading of those tests: when the starting routing already
matches, when it cannot see the class, and when the evidence itself moves.
"""

from __future__ import annotations

from .apply import RoutingSession
from .engine import Observation, Sliders, decide


def situation(
    name: str,
    routing_matches: bool,
    evidence_stable: bool,
    stalled_for: int,
    score_delta: float,
    strength: tuple[float, float, float],
    evidence_src: int,
    evidence_neuron: int,
    layers_needed: int,
) -> Observation:
    return Observation(
        name=name,
        routing_matches=routing_matches,
        evidence_stable=evidence_stable,
        stalled_for=stalled_for,
        score_delta=score_delta,
        layer_strength=strength,
        evidence_src=evidence_src,
        evidence_neuron=evidence_neuron,
        layers_needed=layers_needed,
    )


# Each case is a short sequence. A later step sees the routing after the edit
# the previous step committed.
SEQUENCES: list[list[Observation]] = [
    [
        situation("aligned_small", True, True, 0, 0.25, (0.80, 0.0, 0.0), 0, 0, 1),
    ],
    [
        situation("permuted_small", False, True, 2, -0.50, (0.70, 0.0, 0.0), 1, 0, 1),
    ],
    [
        situation("switched_small old regime", True, True, 0, 0.20, (0.75, 0.0, 0.0), 0, 0, 1),
        situation("switched_small new regime", False, True, 1, -0.40, (0.70, 0.0, 0.0), 1, 0, 1),
    ],
    [
        situation("noisy_small", True, True, 1, 0.0, (0.60, 0.0, 0.0), 0, 0, 1),
    ],
    [
        situation("random_small", False, False, 4, -0.10, (0.20, 0.0, 0.0), 2, 2, 1),
    ],
    [
        situation("distinct64", False, True, 3, -0.20, (0.10, 0.0, 0.0), 16, 0, 1),
    ],
    [
        situation("distinct64_3layer", False, True, 3, -0.20, (0.40, 0.0, 0.0), 16, 0, 3),
        situation("distinct64_3layer", False, True, 3, -0.10, (0.55, 0.40, 0.0), 16, 0, 3),
        situation("distinct64_3layer", False, True, 2, 0.0, (0.60, 0.50, 0.0), 16, 0, 3),
    ],
    [
        situation("glyphs64", False, True, 2, -0.10, (0.45, 0.0, 0.0), 20, 3, 1),
    ],
    [
        situation("glyphs64_noise", False, False, 4, -0.30, (0.50, 0.0, 0.0), 3, 3, 1),
    ],
    [
        situation("permuted_3layer", False, True, 2, -0.40, (0.65, 0.0, 0.0), 2, 0, 3),
        situation("permuted_3layer", False, True, 2, -0.20, (0.60, 0.40, 0.0), 2, 0, 3),
        situation("permuted_3layer", False, True, 1, 0.10, (0.60, 0.50, 0.20), 2, 0, 3),
    ],
    [
        situation("aligned_small stalled", True, True, 5, 0.0, (0.90, 0.10, 0.05), 0, 0, 1),
    ],
]


def run_sequence(steps: list[Observation], sliders: Sliders | None = None) -> list[dict]:
    sliders = sliders or Sliders()
    session = RoutingSession(mode=sliders.mode)
    rows = []
    for obs in steps:
        before = session.router.route(
            src=obs.evidence_src,
            dst=obs.evidence_neuron % 8,
            layer=0,
        )[-1]
        decision = decide(obs, sliders, session.widths, session.n_layers)
        applied = session.apply(decision, obs, sliders)
        last = applied["records"][-1]
        rows.append(
            {
                "name": obs.name,
                "action": decision.action,
                "reason": decision.reason,
                "edit": None if decision.edit is None else decision.edit.detail,
                "before": before.status,
                "status": last.status,
                "trace_reason": last.reason,
                "routed": applied["metrics"]["routed"],
                "dropped": applied["metrics"]["dropped"],
                "cycles": applied["metrics"]["cycles"],
                "layers": applied["layers"],
                "widths": applied["widths"],
                "mode": applied["mode"],
            }
        )
    return rows


def run_all(sliders: Sliders | None = None) -> list[dict]:
    rows = []
    for steps in SEQUENCES:
        rows.extend(run_sequence(steps, sliders))
    return rows
