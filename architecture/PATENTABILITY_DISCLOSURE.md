# Patentability Disclosure — Reconfigurable On-Chip Memristor-Emulating SNN Edge System (Integrated Combination)

**Document purpose:** Technical disclosure for patent counsel or a patentability reviewer. This is **not** legal advice, **not** a filed patent application, and **not** a final set of patent claims. Claim language below is **generalized** (functional / system-level) to support prior-art search and claim drafting.

**Primary implementation package:** `light_snn_car_FPGAv1/`  
**Repository:** `snn` (neuromorphic edge research stack; light-seeking car is one **demonstration instance**)  
**Disclosure date context:** Work embodied in RTL, firmware, host tools, simulation, and documentation as of repository state on review.

### How to read this disclosure (two points counsel must not miss)

1. **What we seek to protect is the *entire integrated system as a combination*, not isolated pieces and not a single sub-mechanism.** The invention is the **whole edge neuromorphic stack working together**: digital spiking inference; memristor-emulated conductance arrays with on-chip learning; **live** runtime reconfiguration of neuron counts, crossbar routing, fanout, and temporal integration depth; Mosaic-style neuron/routing tile organization; frame-based edge I/O; optional host that does not perform training or architecture optimization; and in-band telemetry that reports **both** neural state and current architecture parameters. Individual elements (SNN accelerators, STDP, NAS, memristor models, reconfigurable overlays, tile architectures) may exist separately in prior art—the **patent proposition is that we combine them into one on-chip, edge-deployable apparatus** operating on a unified frame pipeline without resynthesis.

2. **Light / LDR control is a demo, not the invention.** The repository uses a 4-channel light sensor grid and direction buttons as a convenient testbed. The **same RTL and architecture** apply to any multi-channel sensor field and any supervised output space (range, IMU, audio features, tactile, RF, etc.; motion primitives, classification, setpoints, etc.) by changing channel count, the statistic→architecture policy in `arch_manager`, and label encoding—not by changing the integrated system concept.

---

## 1. Executive summary

We built a **complete edge neuromorphic system** (FPGA demonstration; ASIC-ready RTL) in which a **single digital accelerator** (`snn_car` integrating `arch_manager`, `snn_core`, `routing_tile`, UART frame I/O) performs, **without a host performing training or neural architecture search**:

| Integrated capability | Role in the whole | Implementation (this repo) |
|----------------------|-------------------|------------------------------|
| **Ingress & timing** | Lock sensor/label frames to on-chip processing | `frame_rx.v`, `uart_rx.v` / `uart_tx.v` |
| **Spiking inference** | Multi-timestep LIF dynamics, WTA outputs | `snn_core.v` (`cfg_timesteps`, H1/H2, outputs) |
| **Memristor-emulated synapses** | Conductance MAC + on-chip learning | `G`, `G_io` arrays; potentiation/depression on final timestep |
| **Live architecture reconfiguration** | Mutate width, depth, routes, fanout, timesteps without new bitstream | `arch_manager.v` ← **conductance snapshot** from `snn_core`; → `cfg_*` |
| **Structural plasticity ← synaptic plasticity** | Topology/routing follows `G`/`G_io` distributions after learning | `cond_*` buses; see §2.5 |
| **Routing / tile structure** | Sensor→hidden crossbar; H1→H2 map; hidden→output fanout mask | `routing_tile.v`, `h1_src`, `out_en` |
| **Edge partition** | MCU bridges sensors; host optional, display-only | `mega_snn_bridge.ino`; `neuromorphic_light_nas_live_ui` |
| **Verifiable on-chip state** | Prove structure and dynamics changed in silicon | `0xBB` telemetry with architecture bytes 43–46 |

All of the above run **together** on each sensor frame: architecture registers may update while the neuron core integrates and optionally learns under the **current** configuration. A host PC only **observes** telemetry.

**Primary patent proposition (the whole combination):**  
*An edge-deployable digital neuromorphic apparatus comprising, in integrated operation on a common frame pipeline: frame-based multi-channel sensing; a spiking neuron core with memristor-emulated conductance and supervised on-chip synaptic updates; an architecture manager that live-reconfigures neuron population, routing maps, fanout, and integration timesteps **as a function of the on-chip conductance state produced by that learning** (structural plasticity driven by synaptic plasticity), with optional secondary sensor bias; tile-structured routing; and telemetry exposing neural and architecture state—without off-device training, off-device NAS, or bitstream resynthesis to change active topology.*

The light-seeking car is **one reduction-to-practice embodiment**, not the scope of the invention.

*Note for counsel:* Some descriptions use informal “search / exploit” language for two adaptation paths (structure mutation vs. weight/inference). That vocabulary is **not** the title of the invention; it is optional shorthand. The claimed subject matter is the **full integrated system** in the table above.

---

## 2. Scope of the invention — integrated system vs demonstration

### 2.1 The integrated system (what we claim as a whole)

```mermaid
flowchart TB
  subgraph inputs["Edge inputs (generic)"]
    S["Multi-channel sensors<br/>(demo: 4× LDR)"]
    L["Supervision labels<br/>(demo: buttons)"]
    T["Training mode"]
  end
  subgraph accel["Single on-chip accelerator — snn_car"]
    FR[frame_rx]
    AM[arch_manager<br/>live reconfiguration]
    RT[routing_tile]
    SC[snn_core<br/>LIF + memristor G / G_io + learning]
    TX[uart_tx telemetry]
  end
  subgraph outputs["Outputs"]
    POL["Policy / actuation<br/>(demo: dir_bits)"]
    TEL["0xBB state + architecture bytes"]
  end
  subgraph host["Optional host"]
    UI[Display only — no training/NAS]
  end
  S --> FR
  L --> FR
  T --> AM
  FR --> AM
  FR --> SC
  SC -->|cond_* from G,G_io| AM
  AM -->|cfg_*| SC
  AM --> RT
  SC --> RT
  SC --> POL
  SC --> TX
  AM --> TX
  TX --> UI
```

**What makes this one invention rather than a menu of features:** the modules are not optional alternatives—they are **co-designed and co-scheduled** (`frame_valid`, `ts_active`, `core_done`, `arch_updated`) so that structure, routing, timing depth, inference, learning, and observability form a **single edge adaptation appliance**. Prior art may teach subsets; we combine them for **autonomous on-device adaptation of both connectivity/depth and synaptic conductance** under resource constraints typical of edge nodes.

### 2.2 Why the light demo does not define the claim scope

| Aspect | In the demonstration (`light_snn_car_FPGAv1`) | General integrated system |
|--------|---------------------------------------------|---------------------------|
| Sensors | 4× LDR on Arduino A0–A3 | `N_IN` channels in `frame_rx` payload |
| Architecture policy | **Conductance-driven** (`cond_*`); LDR biases timesteps only | Any conductance/statistic→register policy in `arch_manager` |
| Supervision | Direction buttons in `btn_mask` | Any label encoding in frame metadata |
| Outputs | 4-bit `dir_bits` | `N_OUT` policy or actuation primitives |
| Physical plant | Car / LEDs | Any downstream actuator or controller |

**Validation that the RTL is parameterized for generality:** `N_IN`, `N_H`, `N_OUT`; crossbar `routing_tile`; only the **demonstration policy** in `arch_manager.v` is light-specific.

### 2.3 Combination patent strategy — what may exist alone vs what we combine

Counsel should map **each row** below to prior art, then assess whether the **full row set integrated as in §2.1** is obvious.

| Building block (may exist alone) | Role inside **our integrated system** |
|----------------------------------|----------------------------------------|
| FPGA/ASIC SNN inference | Coexists with **live** `arch_manager` mutation on the same frames |
| On-chip Hebbian / STDP / conductance update | Runs under **changing** `cfg_*` topology, same `ts_active` scheduler |
| Neural architecture search (NAS) | **On-device** mutation from **conductance state**, not GPU search |
| Runtime reconfigurable NN | **Logical** graph/routing parameters, not only weight RAM or partial bitstreams |
| Memristor emulation | Wired to **two-stage hidden pipeline**, fanout mask, and architecture manager |
| Mosaic / tile neuromorphics | **routing_tile** + `arch_manager`-programmed maps in one `snn_car` top |
| Edge sensor UART protocols | Carries supervision **and** architecture telemetry (`0xBB`) |
| Light-following robots | **One physical demo** of the generic sensor→accelerator→policy path |

**Synergy (obviousness rebuttal — whole system):** Removing any major element breaks the intended edge use case: inference-only chips cannot live-reconfigure; NAS-only cloud flows cannot adapt weights on-device; learning-only fixed-topology chips cannot resize depth/routes; host-dependent stacks violate latency/power; telemetry-free stacks cannot verify architecture state at the edge. **The technical problem solved by the combination is continuous, autonomous neuromorphic operation—structure, routing, timing, weights, and observability—in one resynthesis-free accelerator.**

### 2.5 Structural plasticity driven by synaptic plasticity (strongest differentiator)

**Prior framing (good but easier to attack as “known components in parallel”):**  
Architecture adaptation and synaptic adaptation run **at the same time**—structure from sensor statistics, weights from supervised learning.

**Implemented framing (stronger):**  
Architecture adaptation is **causally driven by** the memristor conductance state that synaptic learning produces:

| Conductance observation | Structural consequence (RTL) |
|-------------------------|------------------------------|
| Many potentiated `G_io` paths (≥ `G_MAX` threshold) | Increase `n_h1`, increase `fanout` |
| Many dormant `G_io` paths (≤ `G_MIN` threshold) | Decrease `n_h1`, decrease `fanout` |
| Dormant hidden rows (low Σ `G[i][j]`) | Decrease `n_h2` |
| High hidden conductance peak | Increase `n_h2` |
| High mean `G_io` activity | Increase `timesteps` |
| Per-sensor `G_io` column sums | Program `in_route` (sensor→H1 crossbar) |
| Per-row Σ `G[i][j]` | Program `h1_src` (H1→H2 routing) |
| Per-row argmax output conductance | Anchor `out_en` fanout mask |

**Closed loop on-chip:**

```mermaid
flowchart LR
  LEARN[snn_core: update G / G_io] --> SNAP[cond_* conductance snapshot]
  SNAP --> ARCH[arch_manager: mutate cfg_*]
  ARCH --> INF[snn_core: inference under new topology]
  INF --> LEARN
```

Sensor statistics in the demo **only bias `timesteps`** (secondary); they no longer drive width, fanout, or routing maps. That separation makes the claim **“structure follows weights”** rather than “two independent heuristics.”

**Validation:** `rtl/snn_core.v` (combinational `cond_*`); `rtl/arch_manager.v` (conductance-primary policy); `ARCHITECTURE_GUIDE.md` §5.3–5.4; `RECONFIG_FPGA.md`; wired in `rtl/snn_car.v`.

**Claim drafting (generalized):**  
*The architecture manager is configured to mutate at least one structural parameter as a monotonic function of a count or sum of synaptic conductance values held in the neuron core, wherein said conductance values are modified by a synaptic learning rule executed in the same neuron core.*

### 2.6 Optional vocabulary (do not elevate to claim theme)

Reviewers may describe two parallel adaptation paths: **(i)** `arch_manager` adjusting structure from channel statistics, and **(ii)** `snn_core` performing inference and conductance updates under supervision. Informal labels such as “search” and “exploit” sometimes appear in discussion of (i) and (ii). **They are not the name of the invention** and should not appear as the sole basis of an independent claim unless counsel deliberately chooses narrow dependent wording.

---

## 3. Problem addressed

| Problem | Conventional approach | Our integrated system |
|--------|------------------------|------------------------|
| Edge devices lack compute for DL training | Cloud/offline training, periodic OTA | **Full on-chip stack**: inference + learning + live reconfiguration |
| Structure and weights optimized separately | NAS offline, then fixed fine-tune | **Architecture manager + neuron core** on one pipeline |
| SNN deployment often fixed topology | Resynthesis or new bitstream per architecture | **Logical reconfiguration** within max silicon bounds (`N_H=32`) |
| Memristor SNNs often simulated only | SPICE / Python models | **Digital conductance arrays** with learning rules in RTL |
| Host-dependent NAS | GPU search, then deploy | **Conductance-driven mutation** in `arch_manager` (sensor bias optional) |
| Observability of edge adaptation | Opaque firmware | **Telemetry embeds** membranes, spikes, **and architecture registers** |

---

## 4. System overview (demonstration embodiment)

The diagram below shows the **reference implementation** (4× LDR + direction buttons). In the generalized invention, replace “LDR” with any multi-channel sensor front-end and “dir_bits” with any policy output vector.

```mermaid
flowchart LR
  subgraph edge_sensor["Edge sensing (demo: light)"]
    LDR[4x LDR example]
    BTN[Train + task labels]
  end
  subgraph mcu["Microcontroller bridge"]
    ARD[Arduino Mega]
  end
  subgraph accelerator["Neuromorphic accelerator FPGA/ASIC"]
    FR[frame_rx]
    AM[arch_manager NAS]
    SC[snn_core LIF + memristor MAC]
    RT[routing_tile]
    TX[uart_tx telemetry]
  end
  subgraph optional_host["Optional host monitor"]
    UI[Streamlit / matplotlib UI]
  end
  LDR --> ARD
  BTN --> ARD
  ARD -->|AA 55 09 frames| FR
  FR --> AM
  FR --> SC
  AM -->|cfg_*| SC
  SC --> RT
  SC --> TX
  TX --> ARD
  ARD -->|0xBB + 0xCC 0xDD| UI
```

**Hardware target:** Intel DE10-Lite (MAX 10), 50 MHz, UART 115200, 3.3 V I/O with level shifting from 5 V Arduino (`docs/WIRING.md`).

**Synthesis / ASIC top module:** `snn_car` (`rtl/snn_car.v`).

---

## 5. Key contributions (supporting the combination claim)

The following items are **elements of the combined system**. For patentability analysis, treat **K1 + §2.3 combination table** as the primary claim foundation; K2–K10 are **dependent elaboration and enablement**, not independent inventions.

### K1 — **Primary:** The full integrated on-chip neuromorphic edge system (the combination)

**All capabilities in §2.1**, operating together per sensor frame:

A single accelerator processes each sensor frame through:

- Parsing (`frame_rx.v`)
- Optional **architecture mutation** (`arch_manager.v` when train asserted)
- Multi-timestep **SNN integration** (`snn_core.v` with `cfg_timesteps`)
- Optional **weight update** on final timestep (`G_io` learning block)
- Telemetry transmission (`snn_car.v` UART packer on `core_done`)

**Validation:** End-to-end RTL hierarchy in `rtl/snn_car.v`; narrative in `ARCHITECTURE_GUIDE.md` §1–4, §10; testbench scenarios in `tb/reconfSNN_tb.v` (baseline → TRAIN/NAS → supervised FRONT → inference).

---

### K2 — Architecture manager: structural plasticity from conductance state (primary)

`arch_manager.v` reads `cond_*` from `snn_core` (snapshot of `G`, `G_io`). On each valid frame while train is high it adjusts:

- `n_h1`, `n_h2` (hidden stage widths)
- `fanout` (hidden→output connectivity limit)
- `timesteps` (temporal integration depth per frame)
- Routing maps: `in_route` (sensor→H1), `h1_src` (H1→H2), `out_en` (fanout mask)

**Policy:** width, depth, fanout, `in_route`, `h1_src`, and `out_en` follow potentiation/dormancy counts and conductance sums (§2.5). Demo LDR brightness adjusts **`timesteps` only** (secondary).

**Validation:** `rtl/arch_manager.v`; `rtl/snn_core.v` `cond_*` block; `ARCHITECTURE_GUIDE.md` §5.3–5.4; UI reads bytes 43–46 of `0xBB` packet for on-chip architecture state.

---

### K3 — Digital Mosaic-style decomposition: Neuron Tile + Routing Tile + Architecture manager

| Concept (literature) | Our digital realization |
|---------------------|-------------------------|
| Neuron tile (N) | `snn_core.v`: LIF, membranes, `G`/`G_io`, MAC, WTA |
| Routing tile (R) | `routing_tile.v`: per-destination source mux |
| Inter-tile routing | `h1_src`, `out_en`, programmed by `arch_manager` |
| Folded mesh | Single core, max 32 hidden slots—not a physical 2D mesh of hard macros |

**Validation:** `ARCHITECTURE_GUIDE.md` §2, §6; `rtl/routing_tile.v`; `RECONFIG_FPGA.md` Mosaic mapping table.

---

### K4 — Neuron core: memristor-emulated synapses with separate input and hidden pathways

- **`G_io[4][4]`:** graded sensor current × conductance → output neurons (direct path).
- **`G[N_H][4]`:** hidden spike × conductance (shifted) → output, gated by `out_en`.
- **H1** receives **routed current** (not a learned `G` matrix for input→H1).
- **H2** receives fixed spike current when mapped H1 neuron fired (`h1_src`).

Learning block (current build): on last timestep, TRAIN + direction button → brightest sensor path to selected output set to `G_MAX`, others to `G_MIN` for that output index.

**Validation:** `rtl/snn_core.v` (parameters `G_MIN`, `G_MAX`, `D_POT`, `D_DEP`; learning at §354–368); `ARCHITECTURE_GUIDE.md` §3.2–3.4; Cadence memristor SPICE/Verilog-A collateral `cadence/memristor_model.sp`, `cadence/memristor_vteam.va`, `cadence/learning_tb.sp`.

---

### K5 — Runtime reconfiguration without resynthesis (logical vs physical capacity)

Maximum arrays (`N_H=32`, `N_IN=4`, `N_OUT=4`) are fixed at synthesis; **active** neurons and routes change every train frame. Adding a 33rd neuron requires RTL parameter change and recompile—not supported at runtime.

**Validation:** `ARCHITECTURE_GUIDE.md` §9; `arch_manager` clamp functions; `RECONFIG_FPGA.md`.

---

### K6 — Multi-timestep integration per sensor frame (configurable temporal depth)

Per sensor frame (~100 Hz in demo with `SENSOR_PERIOD_MS=10`), the core runs `cfg_timesteps` clock cycles of H1→H2→output update before asserting `frame_done`. `arch_manager` can increase/decrease timesteps from channel statistics (demo: ambient level).

**Validation:** `rtl/snn_core.v` `ts_active` / `ts_idx` FSM; `arch_manager` timesteps mutation; LED `LEDR[4]` = `core_done` in `rtl/snn_car.v`.

---

### K7 — Telemetry packet proving on-chip architecture state

47-byte UART frame: header `0xBB`, length 45, membranes, spikes, `dir_bits`, then **`n_h1`, `n_h2`, `fanout`, `timesteps`** in payload indices 43–46 (0-based indexing per guide).

**Validation:** `rtl/snn_car.v` TX buffer assembly; `ARCHITECTURE_GUIDE.md` §8; Arduino forward path `arduino/mega_snn_bridge/mega_snn_bridge.ino`; parsers in `neuromorphic_light_nas_live_ui/app.py`, `snn_dashboard.py`.

---

### K8 — Edge-oriented system partition (minimal host role)

- FPGA: inference, learning, NAS, telemetry.
- Arduino: analog read, button mask, protocol bridge, optional PC mirror `CC DD`.
- Host: visualization only (explicit in UI README and architecture guide).

**Validation:** `neuromorphic_light_nas_live_ui/README.md`; `ARCHITECTURE_GUIDE.md` §1; `video_script.md` (live on-chip learning demo script).

---

### K9 — Portability to standard-cell ASIC flow

Same RTL (`reconfSNN.f`) targeted for Compcarta/Nangate45 with top `snn_car`, TB `reconfsnn_tb`, 50 MHz STA.

**Validation:** `COMPCARTA_EDA.md`; `reconfSNN.f`; `tb/reconfSNN_tb.v`.

---

### K10 — Research lineage and behavioral validation (supporting enablement, not primary claims)

Earlier Python SNN car (`light_snn/`) and 2×2 educational RTL (`brian/`) inform the design but **do not** implement combined on-chip NAS + `arch_manager` + `0xBB` architecture telemetry.

**Validation:** `project_report_for_ed.txt`; `brian/README.md`; `simulation/snn_behavioral_model.py`, `output_and_explanations/` plots and `outputs_and_explanations.txt`; `snn_fpga_paper.txt`.

---

## 6. Generalized claim categories (drafting seeds)

**Drafting note:** Lead with a **combination independent claim** (Category A0). Categories A–E below decompose the same system for dependent claims. Avoid drafting standalone claims on light sensing, LDR brightness, or car direction unless as **narrow embodiments** of a broader independent claim.

### Category A0 — **Recommended independent: integrated neuromorphic edge system (the whole combination)**

**A0.** A neuromorphic edge computing apparatus comprising:

- a multi-channel sensor interface and a frame receiver configured to parse sensor frames including a training-mode indication and a supervised label;

- a digital hardware accelerator comprising:
  - **an architecture manager** configured, while the training-mode indication is active and without host-side neural architecture search, to mutate at least two of: active neuron count in a first hidden stage, active neuron count in a second hidden stage, a sensor-to-hidden routing map, a hidden-to-hidden routing map, a hidden-to-output fanout mask, or a number of spiking integration timesteps per frame, **wherein said mutations are determined at least in part from a conductance distribution snapshot of memristor-emulated synaptic values held in the neuron core after synaptic learning**;
  - **a routing tile** applying the sensor-to-hidden routing map to route channel-derived currents to hidden neurons;
  - **a neuron core** configured to perform, for the number of integration timesteps set by the architecture manager, leaky integrate-and-fire spiking inference using memristor-emulated synaptic conductance values and the routing maps and fanout mask, and to update at least one conductance value as a function of the supervised label; and

- a communication interface configured to transmit, after processing a sensor frame, a telemetry frame encoding neural state and values of the architecture parameters mutated by the architecture manager;

wherein the architecture manager, routing tile, neuron core, and frame receiver are integrated to process successive sensor frames on the accelerator without resynthesizing the accelerator to change active neuron topology.

**A0a (structural–synaptic coupling, dependent or second independent):** The apparatus of A0, wherein mutating the sensor-to-hidden routing map comprises selecting, for each active first-stage hidden neuron, a sensor channel index with a highest sum of sensor-to-output conductance values in a sensor-to-output conductance array.

**A0-dependent examples (narrow embodiments):** wherein the sensor interface comprises light detectors; wherein a secondary bias to integration timesteps is derived from mean channel intensity; wherein the supervised label comprises a user-selected motion primitive.

**Drafting intent:** A0 lists the **entire apparatus**; do not draft independent claims that recite only `arch_manager` or only conductance learning unless as clearly subordinate dependents.

---

### Category A — System claims (alternate / dependent phrasing)

**A1.** The apparatus of A0, wherein the architecture manager and the neuron core are coupled such that configuration outputs of the architecture manager control an active subset of neuron slots and routing crossbar selects in the neuron core on a subsequent frame's integration timesteps.

**A1-alt (standalone-style, use only if A0 rejected):** A neuromorphic edge apparatus comprising: a multi-channel sensor interface; a spiking neural network accelerator implemented in digital logic; and a communication interface; wherein the accelerator is configured to, during operation on sensor frames: (i) perform multi-timestep spiking inference; (ii) update synaptic conductance values emulating memristor states under a supervised label; and (iii) concurrently reconfigure at least one of neuron population, synaptic routing, fanout, or integration timesteps based on statistics derived from the sensor interface while a training mode is active—without requiring a general-purpose host to perform training or architecture search.

**A2.** The apparatus of A0, wherein reconfiguration and synaptic updates occur in response to the same class of sensor frames.

**A3.** The apparatus of A0, further comprising a microcontroller that forwards sensor frames to the accelerator and forwards telemetry frames from the accelerator to an optional display device that does not compute said reconfiguration or conductance updates.

**A4.** The apparatus of A0, wherein the accelerator exposes current architecture parameters in telemetry packets transmitted after completion of a frame's timesteps.

---

### Category B — Method claims

**B0.** The method corresponding to A0: operating the integrated apparatus of A0 by receiving multi-channel sensor frames, mutating architecture parameters on-chip from channel statistics when training mode is active, performing multi-timestep spiking inference and memristor-emulated conductance updates under a supervised label on the same accelerator, and transmitting telemetry including architecture parameters—without host-side training or architecture search and without resynthesizing the accelerator.

**B1.** A method of operating a neuromorphic edge device comprising: receiving samples from a plurality of sensor channels; computing, in digital hardware, graded input currents relative to an on-chip baseline; executing a plurality of integration timesteps of a spiking neural network under a current architecture configuration including routing maps and fanout mask; while a training signal is asserted, mutating network architecture parameters as a function of statistics derived from said samples; on a final timestep of a frame, updating conductance values associated with sensor-to-output synapses based on a supervised label and active channels; and transmitting telemetry encoding neural state and architecture parameters—wherein said mutating, executing, updating, and transmitting are performed by an integrated on-chip accelerator without off-device architecture search.

**B2.** The method of B1, wherein mutating comprises adjusting hidden-neuron stage counts, reprogramming a sensor-to-hidden routing map, reprogramming a hidden-to-hidden spike routing map, and adjusting a fanout mask for hidden-to-output connections.

**B3.** The method of B1, further comprising transmitting, to an external device, a telemetry frame including membrane states, spike activity, motor-direction output, and encoded architecture parameters.

---

### Category C — Hardware / RTL structure claims

**C1.** The digital neuromorphic processor of A0, comprising: a routing tile implementing, for each of a plurality of destination neurons, selection of one of a plurality of sensor-derived currents according to a configurable route map; a first hidden stage of leaky integrate-and-fire neurons coupled to outputs of the routing tile; a second hidden stage coupled to spikes of the first stage according to a configurable source map; an output stage combining sensor-to-output conductance multiplication and hidden-spike-to-output conductance multiplication gated by a configurable fanout mask; and an architecture manager that updates said maps and stage active counts based on statistics derived from the multi-channel sensor interface during training mode, coupled to the neuron core and frame timing such that architecture mutation, spiking inference, and conductance updates operate in a unified frame pipeline.

**C2.** The processor of C1, wherein synaptic conductance for sensor-to-output paths is stored in an on-chip array updated by assigning a maximum conductance to a path from a brightest active sensor to a user-selected output and minimum conductance to other sensor paths to that output.

**C3.** The processor of C1, implemented in a field-programmable gate array or application-specific integrated circuit with a maximum hidden neuron slot count and runtime-active subset thereof.

---

### Category D — Protocol / interface claims (if claim strategy includes interfaces)

**D1.** A frame-based sensor protocol comprising a sync header, length byte, a plurality of multi-byte sensor samples, a button mask encoding training and directional supervision, and a checksum—wherein the button mask triggers on-chip architecture mutation when a training bit is set.

**D2.** A telemetry protocol comprising a header byte, length byte, and payload including hidden membrane samples, output membrane samples, a spike bitmap, direction bits, and a plurality of bytes encoding active hidden width, secondary hidden width, fanout limit, and timestep count.

---

### Category E — Demonstration-specific dependents (light car — narrow embodiments of A0)

**E1.** The apparatus of A0, wherein the plurality of sensor channels comprises four light-dependent resistors arranged as a spatial grid.

**E2.** The method of B1, wherein the statistics comprise mean channel intensity and spatial imbalance between opposing channels in the grid.

**E3.** Any of A0–C3 wherein architecture mutation increases hidden neuron count when mean channel intensity exceeds a first threshold and decreases when below a second threshold (*demo policy in `arch_manager.v`*).

**E4.** Any of A0–C3 wherein a single sensor frame triggers an architecture-manager update for a subsequent frame's timestep loop while synaptic updates occur on the final timestep of a current frame.

---

## 7. Validation and evidence index

Use this table to locate **proof of conception, reduction to practice, and observability**. Items marked *constructed* are analytic/design-intent artifacts, not automatic substitutes for hardware logs.

| ID | What it demonstrates | Artifact / reference |
|----|----------------------|----------------------|
| V1 | RTL implements full stack | `light_snn_car_FPGAv1/rtl/snn_car.v`, `snn_core.v`, `arch_manager.v`, `routing_tile.v`, `frame_rx.v`, `uart_rx.v`, `uart_tx.v` |
| V2 | Integrated system + policies documented | `light_snn_car_FPGAv1/ARCHITECTURE_GUIDE.md`, `RECONFIG_FPGA.md` |
| V2b | **This disclosure:** whole-system combination + demo vs general scope | `PATENTABILITY_DISCLOSURE.md` §1–2, §6 Category A0 |
| V21 | **Structural ← synaptic plasticity** implemented | `snn_core.v` `cond_*`; `arch_manager.v`; `snn_car.v` wiring; §2.5 |
| V3 | Simulation: baseline, NAS train, supervise, infer | `light_snn_car_FPGAv1/tb/reconfSNN_tb.v` (tasks at lines 106–131; `$display` of `leds`, arch LED) |
| V4 | Simulation file list / ASIC readiness | `light_snn_car_FPGAv1/reconfSNN.f`, `COMPCARTA_EDA.md` |
| V5 | FPGA project bootstrap | `light_snn_car_FPGAv1/create_project.tcl`, `quartus_setup.tcl`, `constraints/reconfSNN.sdc` |
| V6 | Edge firmware bridge + ~100 Hz frames | `light_snn_car_FPGAv1/arduino/mega_snn_bridge/mega_snn_bridge.ino` (`ENABLE_SENSORS`, `SENSOR_PERIOD_MS=10`) |
| V7 | Wiring / edge deployment | `light_snn_car_FPGAv1/docs/WIRING.md`, `FPGA_PROJECT_DESCRIPTION.md` |
| V8 | Host proves FPGA-reported NAS (not Python NAS) | `neuromorphic_light_nas_live_ui/app.py`, `README.md` |
| V9 | Legacy host waveform dashboard | `light_snn_car_FPGAv1/snn_dashboard.py`, `debug_serial.py` |
| V10 | Live demo script (on-chip learning narrative) | `video_script.md` |
| V11 | Memristor learning concept (SPICE) | `light_snn_car_FPGAv1/cadence/learning_tb.sp`, `memristor_model.sp`, `memristor_vteam.va` |
| V12 | Architecture diagram generation | `light_snn_car_FPGAv1/render_architecture_guide.py`, `tools/generate_architecture_diagram.py`, `docs/*.svg` |
| V13 | Behavioral / teaching plots (*constructed*) | `output_and_explanations/outputs_and_explanations.txt`, PNGs in `output_and_explanations/` |
| V14 | Python behavioral model | `simulation/snn_behavioral_model.py`, `simulation/tb_snn_paper_data.v` |
| V15 | Prior Python car (lineage, not NAS) | `light_snn/main.py`, `light_snn/snn.py`, `project_report_for_ed.txt` |
| V16 | 2×2 precursor RTL | `brian/rtl/`, `brian/SNN_PROJECT_DOCUMENTATION.md` |
| V17 | Written report abstract | `snn_fpga_paper.txt` |
| V18 | Reference papers (background) | `papers/*.pdf` |
| V19 | Academic poster/report PDF | `URIC/SNN_URIC_FINAL.pdf`, `ldr_snn.pdf` |
| V20 | LED observability on hardware | `rtl/snn_car.v` assigns `arch_updated` → `LEDR[3]`, `core_done` → `LEDR[4]`, direction → `LEDR[0:2]`, `LEDR[8]` |

**Recommended evidence for counsel review session:** V1, V2, V3, V6, V8, V10, plus any **dated** photos/videos of hardware demo if available (root PNGs: `training_demo.png`, `setup_fpga.png`, etc.).

---

## 8. Parameter and interface summary (enablement detail)

### 8.1 Architecture parameters (runtime)

| Parameter | Typical reset | Range (clamped) | Effect |
|-----------|---------------|-----------------|--------|
| `n_h1` | 16 | 4–32 | Active H1 neurons / routing tile destinations |
| `n_h2` | 8 | 0–32 (subject to sum ≤ 32) | H2 stage size |
| `fanout` | 4 | 1–16 | Max outputs per hidden neuron via `out_en` |
| `timesteps` | 8 | 2–32 | MAC/integration cycles per sensor frame |

### 8.2 Demonstration mapping — sensor / button (Arduino ↔ RTL)

*Generalization:* any `N_IN` channels and label encoding in the frame payload; table below is **one embodiment**.

| Signal | Arduino | `btn_mask` bit |
|--------|---------|----------------|
| TRAIN | D9 | 0 |
| LEFT | D10 | 1 |
| RIGHT | D11 | 2 |
| FRONT | D12 | 3 |
| BACK | D13 | 4 |

LDR: A0→s0 (Right), A1→s1 (Top), A2→s2 (Left), A3→s3 (Bottom) per `arch_manager.v` / guide.

### 8.3 Key RTL parameters (`snn_core.v`)

Examples: `V_THRESH_H=120`, `V_THRESH_O=200`, `G_INIT=10`, `G_MAX=250`, `G_MIN=1`, `NOISE_MARGIN=20`, `H2_SPIKE_CUR=80`.

---

## 9. Known limitations (important for claim scope)

Document honestly for §112-style enablement and to avoid overbroad claims:

1. **Hidden→output `G[][]` learning:** Inference uses `G`; **training updates `G_io` only** in current RTL (`ARCHITECTURE_GUIDE.md` §3.4).
2. **H1 input routing:** Default `in_route[i]=i%4`; policy does not currently mutate `in_route` beyond reset programming (mutation loop reassigns same pattern)—NAS primarily changes **counts**, `h1_src`, `out_en`, `timesteps`.
3. **Motor actuation:** `dir_bits` drive LEDs in bring-up; full H-bridge closure may be off-FPGA or future work (`FPGA_PROJECT_DESCRIPTION.md` §4 step 7).
4. **PC role:** Optional; system is intended to learn without PC (`video_script.md`).
5. **Mosaic:** Inspiration from tile literature; implementation is **folded digital emulation**, not analog memristor crossbar hardware.
6. **`FPGA_PROJECT_DESCRIPTION.md`:** Partially outdated (2-layer description); **`ARCHITECTURE_GUIDE.md` + `RECONFIG_FPGA.md`** supersede for reconfigurable design.
7. **Do not conflate demo policy with claim scope:** Light thresholds in `arch_manager.v` are one instance of a **statistic→architecture** policy; the **integrated combination** claim should not require LDRs unless drafting a narrow dependent (Category E).
8. **Do not reduce the invention to a sub-mechanism:** Avoid independent claims framed only as “search/exploit,” “NAS,” or “memristor learning” without the **full §2.1 stack**.

---

## 10. Suggested prior-art search axes (for counsel)

Search each bucket **separately** (likely anticipatory references), then assess **obviousness of combining** them into the A0 system:

- FPGA / ASIC **SNN accelerators** with on-chip learning only
- **Memristor crossbar** emulation in digital logic only
- **Neural architecture search** on embedded devices vs cloud (often off-device)
- **Mosaic** / neuromorphic **routing tiles** and **neuron tiles** without integrated learning + live reconfiguration + telemetry
- **Hebbian / STDP** weight update in hardware
- **Runtime reconfigurable** NN overlays (FPGA partial reconfig vs parameter reconfig)
- Edge robots with SNN (**including** light-seeking / Braitenberg — treat as **embodiment**, not the combination)

**Differentiation emphasis — the whole integrated system (§2.1, A0):**

1. **Single accelerator** implements inference, memristor-emulated learning, live architecture reconfiguration, tile routing, and architecture telemetry on a **unified frame pipeline**.  
2. **No host** training or NAS; optional host is observability-only.  
3. **No bitstream resynthesis** to change active topology within synthesized bounds.  
4. **Sensor-agnostic** statistic→architecture policy (light car is one demo).  
5. **Conductance-driven structure** per §2.5—not merely parallel sensor-NAS and weight learning.  
6. **Synergy** per §2.3—obviousness analysis should address combining cited subsets into the **full row set**, not whether one sub-feature is novel in isolation.

---

## 11. Inventor / attribution block (fill before filing)

| Field | Entry |
|-------|--------|
| Inventors | _[To be completed by applicant]_ |
| Assignee | _[To be completed]_ |
| First public disclosure / sale date | _[To be completed]_ |
| Conception date(s) | _[To be completed]_ |
| Corresponding author / technical contact | _[To be completed]_ |

---

## 12. File inventory (primary technical corpus)

```
light_snn_car_FPGAv1/
  rtl/           snn_car.v, snn_core.v, arch_manager.v, routing_tile.v, frame_rx.v, uart_*.v
  tb/            reconfSNN_tb.v
  arduino/       mega_snn_bridge/mega_snn_bridge.ino
  docs/          WIRING.md, *.svg
  cadence/       memristor SPICE / Verilog-A
  *.md           ARCHITECTURE_GUIDE.md, RECONFIG_FPGA.md, COMPCARTA_EDA.md, FPGA_PROJECT_DESCRIPTION.md
  snn_dashboard.py, debug_serial.py, render_architecture_guide.py

neuromorphic_light_nas_live_ui/   app.py, README.md (FPGA NAS observability)

Supporting: brian/, light_snn/, simulation/, output_and_explanations/, video_script.md, papers/
```

---

## 13. Checklist for patentability reviewer

- [ ] Treat **A0 / K1 / §2.1–2.3 / §2.5** as the proposed invention: **entire integrated system including structure←conductance coupling**, not light control and not parallel heuristics alone  
- [ ] Map prior art **per building block**, then analyze **obviousness of the full §2.1 integration** (§2.3 table)  
- [ ] Ensure independent claims recite the **whole apparatus** (frame I/O + arch_manager + routing_tile + neuron core + telemetry), not informal “search/exploit” shorthand  
- [ ] Ensure independent claims use **multi-channel sensor statistics** and **supervised labels**, not LDR/brightness unless dependent (Category E)  
- [ ] Confirm disclosure states **light car = demonstration** (§2.2, §4, §8.2)  
- [ ] Decide whether to claim **`G_io`-only learning** or pursue continuation for **`G` hidden learning**  
- [ ] Evaluate **protocol claims** (Category D) as dependents of A0, not standalone inventions  
- [ ] Gather **hardware logs** (`0xBB` bytes 43–46 under TRAIN; conductance/behavior under supervision) for reduction to practice  
- [ ] Align product strategy (FPGA / ASIC / licensable RTL IP) with **combination** claim breadth  
- [ ] Review public disclosures for dates; avoid marketing that reduces the project to “light robot” or “search–exploit” rather than the **integrated edge neuromorphic stack**  

---

*End of disclosure document.*
