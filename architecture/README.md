# Light SNN Car — Reconfigurable FPGA v1 (DE10-Lite)

On-chip reconfigurable spiking neural network for autonomous light-following car control. Runs on **Terasic DE10-Lite** (Intel MAX 10), with **Arduino Mega** sensors and optional **Streamlit** PC dashboard.

**Summer 2026 update:** Mosaic-style hidden mesh, **VTEAM memristor crossbars**, runtime architecture mutation, DE10-Lite TCL build scripts.

---

## System overview

```
Arduino Mega (4 LDRs + 5 buttons)
        │  UART 115200  AA 55 09 ...
        ▼
DE10-Lite FPGA
  frame_rx → arch_manager → snn_core → uart_tx
                 │              │
                 │         mosaic_mesh (32 LIF tiles)
                 │         XBAR_IO  4×4  (trained; not summed into the output)
                 │         XBAR_HO 32×4  (hidden → output)
                 ▼
        dir_bits → motor / LEDR[0:2,8]
        0xBB telemetry → PC UI
```

| Layer | Role |
|-------|------|
| **Arduino** | Reads LDRs A0–A3, buttons D9–D13; sends ~100 Hz frames |
| **FPGA** | Parses frames, runs SNN, mutates architecture when TRAIN held |
| **PC UI** | Streamlit dashboard in `dashboard/` (or legacy `snn_dashboard.py`) |

---

## RTL module map

| Module | File | Role |
|--------|------|------|
| **`snn_car`** | `rtl/snn_car.v` | Top: UART, frame parser, arch manager, SNN, telemetry TX |
| **`frame_rx`** | `rtl/frame_rx.v` | Ingress packet parser + checksum |
| **`arch_manager`** | `rtl/arch_manager.v` | Runtime `n_h1`, `n_h2`, `fanout`, `timesteps`, routing masks |
| **`snn_core`** | `rtl/snn_core.v` | Crossbars, output LIF, learning, conductance stats |
| **`mosaic_mesh`** | `rtl/mosaic_mesh.v` | 4×8 hidden neuron grid + routing links |
| **`neuron_tile`** | `rtl/neuron_tile.v` | LIF neuron (N-tile) |
| **`routing_tile_link`** | `rtl/routing_tile_link.v` | Spike → current on mesh edges (R-tile) |
| **`crossbar`** | `rtl/crossbar.v` | N×M VTEAM memristor array, column MAC |
| **`memristor_cell`** | `rtl/memristor_cell.v` | Single VTEAM synapse (1T1R) |
| **`uart_rx` / `uart_tx`** | `rtl/uart_*.v` | 115200 8N1 @ 50 MHz |

Testbench: `tb/reconfSNN_tb.v` · Arduino bridge: `arduino/mega_snn_bridge/mega_snn_bridge.ino`

---

## Memristor model (VTEAM)

Analog reference: `cadence/memristor_vteam.va` (Voltage ThrEshold Adaptive Memristor).

| VTEAM (physical) | Digital RTL (`memristor_cell.v`) |
|------------------|----------------------------------|
| State `w` ∈ [w_on, w_off] | `w` register 0…255 |
| `w → w_on` → Ron → **high G** | `w = 0` → `G_MAX` (250) |
| `w → w_off` → Roff → **low G** | `w = 255` → `G_MIN` (1) |
| `v > v_off` → depression | `depress_en` → `w` increases |
| `v < v_on` → potentiation | `potentiate_en` → `w` decreases |
| `I = V / R(w)` | Graded: `I ∝ row_val × G`; Spike: `I ∝ G >> 4` |

Conductance: **`G(w) = G_MAX − w × (G_MAX − G_MIN) / 255`**

SPICE collateral: `cadence/memristor_model.sp`, `cadence/learning_tb.sp`

---

## Crossbars (2 fixed arrays)

| Instance | Size | Rows | Cols | Mode | Architecture control |
|----------|------|------|------|------|----------------------|
| **XBAR_IO** | 4×4 | 4 sensors | 4 outputs | Graded current × G | All cells always on; **trained** on TRAIN |
| **XBAR_HO** | 32×4 | 32 hidden | 4 outputs | Spike × G | `cfg_out_en` from **fanout**; rows active via mesh spikes |

**144 memristor cells total** (16 + 128). Crossbar dimensions are fixed at synthesis; runtime params gate which junctions conduct.

Each output LIF integrates only the matching 32×4 column current, then winner-take-all → `dir_bits` (Forward / Back / Left / Right). The 4×4 column current is not added.

---

## Architecture parameters (`arch_manager`)

| Parameter | Reset | Min | Max | Effect |
|-----------|-------|-----|-----|--------|
| **`n_h1`** | 16 | 4 | 32 | Sensor-border / stage-1 hidden pool |
| **`n_h2`** | 8 | 0 | 32 | Stage-2 hidden count |
| **`fanout`** | 4 | 1 | 16 | Max output links per hidden row (mod 4 outputs) |
| **`timesteps`** | 8 | 2 | 32 | SNN integration cycles per sensor frame |

**Constraint:** `n_h1 + n_h2 ≤ 32` (fixed mesh slots).

### How params connect to crossbars

| Param | XBAR_IO | XBAR_HO | Mesh |
|-------|---------|---------|------|
| `n_h1`, `n_h2` | indirect (via `g_io` stats) | rows 0…(n_h1+n_h2−1) spike; rest silent | `tile_active` |
| `fanout` | — | **`cell_en`** mask per row | — |
| `timesteps` | repeat MAC | repeat MAC | repeat LIF steps |

### Two adaptation mechanisms

1. **Synaptic (VTEAM weights)** — TRAIN + direction button writes every sensor in that column. Each conductance is an 8-level share of the strongest sensor in the frame (`G_MAX` at the peak, `G_MIN` below one eighth of it).
2. **Structural** — TRAIN + conductance stats (`cond_*` from crossbars) → `arch_manager` mutates `n_h1`, `n_h2`, `fanout`, `timesteps`, mesh links, `in_route`, `out_en`.

---

## UART protocol

### Arduino → FPGA (13 bytes)

| Bytes | Content |
|-------|---------|
| 0–1 | `AA 55` sync |
| 2 | `09` length |
| 3–10 | s0…s3 (12-bit each), btn_mask |
| 11 | XOR checksum |

**btn_mask:** bit0=TRAIN, 1=Left, 2=Right, 3=Front, 4=Back

### FPGA → host (58 bytes)

| Index | Content |
|-------|---------|
| 0–1 | `BB`, len=56 |
| 2–33 | Hidden membrane V[0…31] |
| 34–37 | Output membrane V[0…3] |
| 38–41 | Hidden spike bitmap |
| 42 | `dir_bits` |
| 43–46 | `n_h1`, `n_h2`, `fanout`, `timesteps` |
| 47–57 | `tile_active`, `mesh_h_link`, `mesh_v_link` |

---

## DE10-Lite pin map

| Signal | Pin | Board |
|--------|-----|-------|
| `clk` | P11 | 50 MHz clock |
| `rst` | C10 | SW[0] |
| `uart_rx` | V10 | Arduino GPIO0 |
| `uart_tx` | W10 | Arduino GPIO1 |
| `leds[0:9]` | A8…B11 | LEDR0–9 |

### LED debug

| LED | Signal |
|-----|--------|
| 0–2, 8 | Direction bits |
| 3 | `arch_updated` |
| 4 | `frame_done` |
| 5 | `frame_valid` |
| 6 | TRAIN |
| 7 | UART RX activity |
| 9 | Heartbeat |

Wiring details: `docs/WIRING.md`

---

## Build and program

### Quartus GUI

1. Open `light_snn_car.qpf` (or run `create_project.tcl` once).
2. **Processing → Start Compilation**
3. **Tools → Programmer** → load `output_files/light_snn_car.sof`

### TCL (recommended)

```tcl
cd .../light_snn_car_FPGAv1
source de10_lite_build_program.tcl
```

Or from command line:

```bat
set QUARTUS_ROOT=C:\intelFPGA_lite\20.1\quartus
de10_lite_build_program.bat
```

Flags: `--compile-only`, `--program-only`, `--setup-only`

### Scripts

| File | Purpose |
|------|---------|
| `create_project.tcl` | Fresh Quartus project |
| `de10_lite_assignments.tcl` | Device, RTL list, pins |
| `de10_lite_build_program.tcl` | Compile + USB-Blaster program |
| `quartus_setup.tcl` | Refresh assignments on open project |

---

## Training workflow

1. Flash `arduino/mega_snn_bridge/mega_snn_bridge.ino`
2. Program FPGA `.sof` to DE10-Lite
3. **Train:** hold TRAIN (D9) + direction button (D10–D13), shine light on desired LDR
4. **Test:** release buttons; trigger same LDR → FPGA picks learned direction (LEDR / UART `dir_bits`)

---

## Directory layout

```
light_snn_car_FPGAv1/
├── README.md                 ← this file
├── rtl/                      Verilog source
├── tb/                       Simulation testbench
├── arduino/                  Mega bridge sketch
├── cadence/                  VTEAM SPICE / Verilog-A
├── constraints/              SDC / CDC (ASIC flow)
├── docs/                     Wiring + SVG diagrams
├── dashboard/                Streamlit live UI (app.py)
├── snn_dashboard.py          Legacy matplotlib serial dashboard
├── de10_lite_*.tcl           DE10-Lite automation
├── light_snn_car.qpf         Quartus project
└── reconfSNN.f               Verilog file list
```

---

## Fixed synthesis limits

| Item | Value |
|------|-------|
| Hidden neurons | 32 (4×8 mesh) |
| Inputs / outputs | 4 / 4 |
| Crossbars | 4×4 + 32×4 |
| Conductance range | G_MIN=1, G_MAX=250 |
| VTEAM states | 256 per cell |

Increasing beyond 32 hidden neurons requires changing `N_H` / mesh parameters and resynthesizing.

---

## License

Research / educational use. Intel Quartus required for bitstream generation.
