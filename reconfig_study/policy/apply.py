"""Turn one policy decision into calls on the routing module.

Hold does not stage anything. Change stages a single edit and commit()s it,
which is when the routing module latches the new connections. The sample is
then routed so the trace writer and the metrics (routed, dropped, cycles)
record what happened.
"""

from __future__ import annotations

import sys
from pathlib import Path

from .engine import Decision, Edit, Observation, Sliders

_ROUTING_SRC = Path(__file__).resolve().parents[2] / "routing-module" / "src"


def load_routing_module():
    if not _ROUTING_SRC.is_dir():
        raise FileNotFoundError(
            f"Clone https://github.com/Vania-R/routing-module into {_ROUTING_SRC.parent}"
        )
    src = str(_ROUTING_SRC)
    if src not in sys.path:
        sys.path.insert(0, src)
    import routing_module

    return routing_module


class RoutingSession:
    """Reset identity routing, then accept hold or change commands."""

    def __init__(self, mode: int = 1, width: int = 8, layers: int = 1):
        rm = load_routing_module()
        self.rm = rm
        self.router = rm.RoutingModule()
        self.widths = [8, 0, 0]
        self.n_layers = 1
        self.commands: list[tuple] = []
        self._reset(mode, width, layers)

    def _check(self, code: int, what: str) -> None:
        if int(code) != int(self.rm.ErrorCode.SUCCESS):
            raise RuntimeError(f"{what} returned {code}")

    def _call(self, name: str, *args: int) -> None:
        router = self.router
        if name == "set_routing_mode":
            code = router.set_routing_mode(args[0])
        elif name == "set_active_layers":
            code = router.set_active_layers(args[0])
        elif name == "set_active_neurons":
            code = router.set_active_neurons(args[0], args[1])
        elif name == "load_route_table":
            code = router.load_route_table(args[0], args[1])
        elif name == "set_tdm_schedule":
            code = router.set_tdm_schedule(args[0], args[1])
        elif name == "set_layer_bypass":
            code = router.set_layer_bypass(args[0], bool(args[1]))
        elif name == "commit":
            code = router.commit()
        else:
            raise ValueError(name)
        self._check(code, name)
        self.commands.append((name, args))

    def _reset(self, mode: int, width: int = 8, layers: int = 1) -> None:
        width = max(2, min(8, width))
        layers = max(1, min(3, layers))
        self._call("set_routing_mode", mode)
        self._call("set_active_layers", layers)
        for layer in range(3):
            self._call("set_active_neurons", layer, width if layer < layers else 0)
        for src in range(8):
            self._call("load_route_table", src, (1 << src) if src < width else 0)
        for src in (16, 20):
            self._call("load_route_table", src, 0)
        self._call("commit")
        self.widths = [width if layer < layers else 0 for layer in range(3)]
        self.n_layers = layers

    def apply(self, decision: Decision, obs: Observation, sliders: Sliders) -> dict:
        staged = False
        if decision.action == "change" and decision.edit is not None:
            self._stage(decision.edit, sliders)
            self._call("commit")
            staged = True
        records = self.router.route(
            src=obs.evidence_src,
            dst=obs.evidence_neuron % 8,
            layer=0,
        )
        summary = self.router.metrics.get_summary()
        return {
            "committed": staged,
            "records": records,
            "metrics": summary,
            "layers": self.n_layers,
            "widths": list(self.widths),
            "mode": self.router.active_mode,
        }

    def _stage(self, edit: Edit, sliders: Sliders) -> None:
        self._call("set_routing_mode", sliders.mode)
        if edit.kind == "retarget":
            self._stage_retarget(edit, sliders.mode)
        elif edit.kind == "width":
            self._call("set_active_neurons", edit.layer, edit.k)
            self.widths[edit.layer] = edit.k
        elif edit.kind == "depth":
            self._call("set_active_layers", edit.n_layers)
            self._call("set_active_neurons", edit.layer, edit.k)
            self.n_layers = edit.n_layers
            self.widths[edit.layer] = edit.k
        else:
            raise ValueError(f"unknown edit {edit.kind}")

    def _stage_retarget(self, edit: Edit, mode: int) -> None:
        rm = self.rm
        if mode == rm.MODE_AER:
            self._call("load_route_table", edit.src, edit.dst_mask)
        elif mode == rm.MODE_STATIC_CROSSBAR:
            neuron = (edit.dst_mask.bit_length() - 1) if edit.dst_mask else 0
            k = max(self.widths[0], neuron + 1, 2)
            self._call("set_active_neurons", 0, min(8, k))
            self.widths[0] = min(8, k)
        elif mode == rm.MODE_TDM:
            self._call("set_tdm_schedule", edit.slot, edit.layer)
            for slot, layer in ((1, 1), (2, 2)):
                self._call("set_tdm_schedule", slot, layer)
        elif mode == rm.MODE_BYPASS:
            self._call("set_layer_bypass", edit.layer, 0)
        else:
            raise ValueError(f"unknown routing mode {mode}")

    def enable_step(self, step: dict) -> None:
        """Turn one abstract step into this router's own enables."""
        op = step["op"]
        layer = int(step["layer"])
        if op == "layer":
            count = max(int(self.widths[layer]) if layer < len(self.widths) else 1, 1)
            self._call("set_active_layers", min(3, layer + 1))
            self._call("set_active_neurons", layer, min(8, count))
            self.n_layers = max(self.n_layers, layer + 1)
            self.widths[layer] = min(8, count)
        elif op == "neuron":
            count = min(8, int(step["index"]) + 1)
            self._call("set_active_neurons", layer, count)
            self.widths[layer] = count
            self.n_layers = max(self.n_layers, layer + 1)
        elif op == "connect" and layer == 0 and int(step["dst"]) < 8:
            self._call("load_route_table", int(step["src"]) % 64, 1 << int(step["dst"]))
        self._call("commit")
