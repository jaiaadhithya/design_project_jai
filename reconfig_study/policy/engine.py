"""Three tests, in order, then at most one edit.

Test 1. If the sample's evidence is unstable, hold. A new connection would
follow a bit that is gone on the next sample.
Test 2. If the current routing cannot see the class, change. Add a layer when
the evidence has to cross one that is still off. Otherwise retarget one source.
Test 3. If the routing matches and the score is still inside the stall limit,
hold. Once the stall limit is passed, grow a strong layer, shrink a quiet one,
or add a layer. One edit only.
"""

from __future__ import annotations

from dataclasses import dataclass


WIDTHS = (2, 4, 6, 8)
MIN_WIDTH = 2
MAX_WIDTH = 8
MAX_LAYERS = 3


@dataclass(frozen=True)
class Sliders:
    stall_limit: int = 3
    step: int = 2
    strong: float = 0.55
    quiet: float = 0.20
    mode: int = 1


@dataclass(frozen=True)
class Observation:
    """What the policy sees in parallel with the network."""

    name: str
    routing_matches: bool
    evidence_stable: bool
    stalled_for: int
    score_delta: float
    layer_strength: tuple[float, float, float]
    evidence_src: int
    evidence_neuron: int
    layers_needed: int


@dataclass(frozen=True)
class Edit:
    kind: str
    layer: int = 0
    k: int = 0
    src: int = 0
    dst_mask: int = 0
    n_layers: int = 1
    slot: int = 0
    bypass: bool = False
    detail: str = ""


@dataclass(frozen=True)
class Decision:
    action: str
    reason: str
    edit: Edit | None = None


def _clamp_width(k: int) -> int:
    return max(MIN_WIDTH, min(MAX_WIDTH, k))


def retarget_edit(obs: Observation) -> Edit:
    neuron = obs.evidence_neuron % MAX_WIDTH
    return Edit(
        kind="retarget",
        layer=0,
        src=obs.evidence_src,
        dst_mask=1 << neuron,
        detail=f"point source {obs.evidence_src} at neuron {neuron}",
    )


def depth_edit(n_layers: int) -> Edit:
    nxt = min(MAX_LAYERS, n_layers + 1)
    return Edit(
        kind="depth",
        n_layers=nxt,
        k=MIN_WIDTH,
        layer=nxt - 1,
        detail=f"open layer {nxt - 1} with {MIN_WIDTH} neurons",
    )


def stall_edit(obs: Observation, sliders: Sliders, widths: list[int], n_layers: int) -> Edit:
    """One bounded edit from the strong and quiet sliders."""
    live = list(obs.layer_strength[:n_layers])
    if live:
        strong_i = max(range(n_layers), key=lambda i: live[i])
        if live[strong_i] >= sliders.strong and widths[strong_i] < MAX_WIDTH:
            k = _clamp_width(widths[strong_i] + sliders.step)
            return Edit(
                kind="width",
                layer=strong_i,
                k=k,
                detail=f"grow layer {strong_i} from {widths[strong_i]} to {k}",
            )
        quiet_i = min(range(n_layers), key=lambda i: live[i])
        if live[quiet_i] <= sliders.quiet and widths[quiet_i] > MIN_WIDTH:
            k = _clamp_width(widths[quiet_i] - sliders.step)
            return Edit(
                kind="width",
                layer=quiet_i,
                k=k,
                detail=f"shrink layer {quiet_i} from {widths[quiet_i]} to {k}",
            )
    if n_layers < MAX_LAYERS and n_layers < obs.layers_needed:
        return depth_edit(n_layers)
    return retarget_edit(obs)


def decide(obs: Observation, sliders: Sliders, widths: list[int], n_layers: int) -> Decision:
    if not obs.evidence_stable:
        return Decision(
            "hold",
            "The evidence changes from sample to sample, so the routing stays put.",
        )
    if not obs.routing_matches:
        if obs.layers_needed > n_layers:
            return Decision(
                "change",
                "The class evidence has to cross a layer that is still off.",
                depth_edit(n_layers),
            )
        return Decision(
            "change",
            "The current routing cannot see the class evidence.",
            retarget_edit(obs),
        )
    if obs.stalled_for < sliders.stall_limit:
        return Decision(
            "hold",
            "The routing matches and the score is still inside the stall limit.",
        )
    return Decision(
        "change",
        "The score has stalled on a matching routing.",
        stall_edit(obs, sliders, widths, n_layers),
    )
