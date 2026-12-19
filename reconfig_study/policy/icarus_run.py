"""Feed the policy decisions to the routing-module Icarus testbench."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from .apply import RoutingSession, load_routing_module
from .engine import Sliders, decide
from .replay import SEQUENCES

ROOT = Path(__file__).resolve().parents[2]
ROUTER = ROOT / "routing-module"
IVERILOG = Path(r"C:\iverilog\bin\iverilog.exe")
VVP = Path(r"C:\iverilog\bin\vvp.exe")


def build_stimulus(sliders: Sliders | None = None):
    sliders = sliders or Sliders()
    rm = load_routing_module()
    gen = rm.StimulusGenerator()
    cycle = 0
    for steps in SEQUENCES:
        session = RoutingSession(mode=sliders.mode)
        for name, args in session.commands:
            gen.add_command(name, *args)
        session.commands.clear()
        for obs in steps:
            gen.add_event(cycle=cycle, src=obs.evidence_src, dst=obs.evidence_neuron % 8, layer=0)
            cycle += 1
            decision = decide(obs, sliders, session.widths, session.n_layers)
            session.apply(decision, obs, sliders)
            for name, args in session.commands:
                gen.add_command(name, *args)
            session.commands.clear()
            gen.add_event(cycle=cycle, src=obs.evidence_src, dst=obs.evidence_neuron % 8, layer=0)
            cycle += 1
    return gen


def run_icarus(sliders: Sliders | None = None) -> str:
    load_routing_module()
    if str(ROUTER) not in sys.path:
        sys.path.insert(0, str(ROUTER))
    from convert_stim import convert

    out = ROUTER / "out"
    out.mkdir(exist_ok=True)
    gen = build_stimulus(sliders)
    convert(gen, str(ROUTER / "tb" / "stimulus.hex"), str(out / "py_trace.txt"))
    iverilog = str(IVERILOG if IVERILOG.is_file() else "iverilog")
    vvp = str(VVP if VVP.is_file() else "vvp")
    compile_run = subprocess.run(
        [iverilog, "-g2001", "-o", str(ROUTER / "sim.vvp"), "rtl/router.v", "tb/tb_router.v"],
        cwd=ROUTER,
        capture_output=True,
        text=True,
    )
    if compile_run.returncode != 0:
        raise RuntimeError(compile_run.stderr or compile_run.stdout)
    sim = subprocess.run(
        [vvp, str(ROUTER / "sim.vvp")],
        cwd=ROUTER,
        capture_output=True,
        text=True,
    )
    if sim.returncode != 0:
        raise RuntimeError(sim.stderr or sim.stdout)
    trace = (out / "rtl_trace.txt").read_text(encoding="utf-8")
    py_trace = (out / "py_trace.txt").read_text(encoding="utf-8")
    if trace.replace("\r\n", "\n") != py_trace.replace("\r\n", "\n"):
        raise RuntimeError("Icarus trace does not match the Python routing model")
    return trace


def annotated_trace(sliders: Sliders | None = None) -> str:
    """Pair each Icarus event with the study situation that sent it."""
    trace = run_icarus(sliders).replace("\r\n", "\n").strip().splitlines()
    events = trace[1:]
    labels = []
    for steps in SEQUENCES:
        for obs in steps:
            labels.append(f"{obs.name} before")
            labels.append(f"{obs.name} after")
    if len(events) != len(labels):
        raise RuntimeError(f"{len(events)} trace rows, {len(labels)} labels")
    lines = [f"{'when':<32} {'status':<8} trace"]
    for label, row in zip(labels, events):
        parts = row.split(",")
        status = parts[4] if len(parts) > 4 else ""
        lines.append(f"{label:<32} {status:<8} {row}")
    return "\n".join(lines)
    load_routing_module()
    if str(ROUTER) not in sys.path:
        sys.path.insert(0, str(ROUTER))
    from convert_stim import convert

    out = ROUTER / "out"
    out.mkdir(exist_ok=True)
    gen = build_stimulus(sliders)
    convert(gen, str(ROUTER / "tb" / "stimulus.hex"), str(out / "py_trace.txt"))
    iverilog = str(IVERILOG if IVERILOG.is_file() else "iverilog")
    vvp = str(VVP if VVP.is_file() else "vvp")
    compile_run = subprocess.run(
        [iverilog, "-g2001", "-o", str(ROUTER / "sim.vvp"), "rtl/router.v", "tb/tb_router.v"],
        cwd=ROUTER,
        capture_output=True,
        text=True,
    )
    if compile_run.returncode != 0:
        raise RuntimeError(compile_run.stderr or compile_run.stdout)
    sim = subprocess.run(
        [vvp, str(ROUTER / "sim.vvp")],
        cwd=ROUTER,
        capture_output=True,
        text=True,
    )
    if sim.returncode != 0:
        raise RuntimeError(sim.stderr or sim.stdout)
    trace = (out / "rtl_trace.txt").read_text(encoding="utf-8")
    py_trace = (out / "py_trace.txt").read_text(encoding="utf-8")
    if trace.replace("\r\n", "\n") != py_trace.replace("\r\n", "\n"):
        raise RuntimeError("Icarus trace does not match the Python routing model")
    return trace


def main() -> None:
    print(annotated_trace())


if __name__ == "__main__":
    main()
