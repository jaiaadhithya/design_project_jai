# Policy engine

A small standalone model of the policy engine. It is not the FPGA demo.

An earlier study looks at what an n by n grid can look like, and which hidden-layer shape did better on each kind of grid. A live input is matched to one of those data cases. The engine then turns the knobs the way that case did: one step at a time, from an empty hidden network. A step is only "add a hidden layer", "add one neuron in a named layer", or "enable one connection". The step does not name a mesh address, a crossbar coordinate, or a packet route.

A step that raises the score stays. A step that does not is undone, and the engine stays on that same case. It does not settle there. After three steps that do not raise the score, or when that case's steps are used up, the active hidden network is cleared and a different data case supplies the next knob order. The best candidate seen so far stays in memory. When every data case has been tried, the engine takes random legal steps inside the built maximum.

The core used here is a small tanh network, so the package runs with numpy only. The engine never reads its weights. The same steps would be handed to a feedforward, convolutional, recurrent, or spiking core, and that core's router would turn them into its own enables.

## Run

```
pip install numpy
python generate_cases.py
python study.py
python run_demo.py
python test_policy.py
```

`generate_cases.py` writes `data_cases.json`. `study.py` scores every topology and writes `study_memory.json`. Those two files are already in this folder, so `run_demo.py` and `test_policy.py` work before a rebuild. Running the first two scripts again replaces them.

n is 4 and each cell has three levels, so the sweep can finish. Depths are 1, 2, and 3, and each layer's width runs from 1 to 4. That is 84 shapes.

## What the study found

Grids with the mass in one region, a rearrangement of that pattern, or a smooth ramp are a "where is the mass" task. The best shape was one hidden layer of 3 neurons.

Shuffled grids and sparse grids are an interaction task: the label is the exclusive-or of two quadrant comparisons. The best shape was three hidden layers.

A single frozen picture does not prefer a shape, because every topology can memorize it. Each grid is scored on fresh draws of its task. Ties go to the smaller shape.

## Files

- `generate_cases.py` builds the grids.
- `study.py` sweeps the shapes, groups grids that share a best shape, and stores the ordered steps.
- `engine.py` is the live policy. It does not import the core.
- `core.py` applies a step and returns a score. Any other core with the same two operations can replace it.
- `run_demo.py` prints one live trace.
- `test_policy.py` checks a missed step, a large change, the random phase, and the retained best candidate.
