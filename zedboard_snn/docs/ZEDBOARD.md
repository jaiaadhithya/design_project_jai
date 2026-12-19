# ZedBoard wiring — direct sensors (no Arduino)

This guide replaces the DE10-Lite + Arduino setup with a **ZedBoard Zynq-7000** and **direct analog sensors** via an SPI ADC on PMOD.

**Voltage warning**

- ZedBoard PL I/O is **3.3 V** (Bank 13 PMOD) or **1.8 V** (buttons/switches).
- Do **not** connect 5 V sensor outputs directly to FPGA pins.
- Use 3.3 V analog sensors, or scale 5 V outputs with a divider (e.g. 10 kΩ / 20 kΩ → ~3.3 V max).

---

## 1. What changes vs DE10-Lite

| Item | DE10-Lite | ZedBoard |
|------|-----------|----------|
| Tool | Quartus Prime | **Vivado** |
| Device | MAX 10 | **XC7Z020** (PL fabric) |
| Bitstream | `.sof` | `.bit` |
| Programmer | USB-Blaster | **USB-JTAG** on ZedBoard |
| Clock | 50 MHz | **125 MHz** (`Y9`) |
| Sensors | Arduino UART | **MCP3208 ADC** on PMOD JB |
| Buttons | Arduino digital | **On-board PL buttons** |
| Top module | `snn_car` | **`snn_car_zedboard`** |

**No RTL changes** are required inside `snn_core`, `crossbar`, `memristor_cell`, `mosaic_mesh`, or `arch_manager`.

---

## 2. Software you need

### Required

1. **AMD Vivado** (2020.2 or newer; 2023.x is fine)
   - Install **Vivado** (not only Vitis) with **Zynq-7000** device support.
   - License: WebPack covers XC7Z020.

2. **USB drivers** — usually installed with Vivado for Digilent JTAG.

### Optional

- **Vitis** — only if you later run Linux on the ARM (PS) side.
- **Python + dashboard** — if you add a debug UART back to the PC.

### You do **not** need

- Quartus (Intel) for ZedBoard.
- Arduino IDE for the sensor path (only if you keep a debug UART dongle).

---

## 3. Build and program (PL-only, no Linux)

This matches the DE10 “FPGA-only” flow: program the **PL** bitstream; PS does not need to boot.

### Create project

```bat
cd snn_car_zedboard
vivado -mode batch -source vivado_zedboard_create.tcl
```

Or in Vivado GUI: `Tools → Run Tcl Script` → `vivado_zedboard_create.tcl`.

### Synthesize, implement, bitstream

In Vivado Tcl Console:

```tcl
open_project snn_car_zedboard/snn_car_zedboard.xpr
launch_runs synth_1 -jobs 4
wait_on_run synth_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
```

### Program the board

1. Power ZedBoard (J18 or USB UART/JTAG port).
2. Set **JP7** to **JTAG** (not QSPI flash boot for first tests).
3. Set **JP8** to **USB** (prog from PC).
4. Connect **USB OTG** or **PROG** USB (Digilent device).
5. Vivado → **Open Hardware Manager** → **Open Target** → **Auto Connect**.
6. **Program Device** → select `snn_car_zedboard/snn_car_zedboard.runs/impl_1/snn_car_zedboard.bit`.
7. **Important:** check **“Enable end of startup action”** or program PL only; do not require FSBL for this design.

After programming, **LD7** should toggle slowly (heartbeat). **LD0–LD3** show direction when the network runs.

---

## 4. Wiring — sensors via MCP3208

Recommended: **MCP3208** (12-bit, 8-channel SPI ADC, 3.3 V or 5 V chip with 3.3 V SPI to FPGA).

### Power

| MCP3208 | Connect to |
|---------|------------|
| VDD | 3.3 V (PMOD **VCC**) |
| VREF | 3.3 V (same as sensor full-scale) |
| AGND, DGND | GND |
| CH0–CH3 | Sensor analog outputs |

### PMOD JB → MCP3208 (matches `zedboard_snn_car.xdc`)

| PMOD JB pin | FPGA pin | MCP3208 pin |
|-------------|----------|-------------|
| JB1 | W12 | CLK (SCK) |
| JB2 | W11 | DIN (MOSI) |
| JB3 | V10 | DOUT (MISO) |
| JB4 | W8 | CS |
| Pin 5/6 | GND | GND |
| Pin 11/12 | 3V3 | VDD, VREF |

Use a **standard PMOD cable** or 2×6 header; MCP3208 breakout boards are common on Adafruit/SparkFun.

### Distance sensors (example: Sharp IR analog)

| Sensor | MCP3208 | Notes |
|--------|---------|-------|
| Front-left | CH0 | 3.3 V module preferred |
| Front-right | CH1 | |
| Side-left | CH2 | |
| Side-right | CH3 | |

Sensor wiring per module:

- **VCC** → 3.3 V (or 5 V if module requires — do not tie 5 V to FPGA)
- **GND** → common GND with ZedBoard
- **Signal** → CH0–CH3

For **5 V Sharp IR** (e.g. GP2Y0A21): use divider on signal  
`Vout_sensor → 20 kΩ → CHx → 10 kΩ → GND` (ratio ≈ 1/3).

---

## 5. Wiring — buttons and reset

| Function | ZedBoard control | Notes |
|----------|------------------|-------|
| Reset | **SW0** DOWN = run, UP = reset | Same habit as DE10 SW0 |
| Train | **BTNC** (center) | `btn_mask[0]` |
| Front | **BTNU** | |
| Back | **BTND** | |
| Left | **BTNL** | |
| Right | **BTNR** | |

All buttons are **active high** when pressed.

---

## 6. LEDs

| LED | Signal |
|-----|--------|
| LD0 | Forward (`dir_bits[0]`) |
| LD1 | Back |
| LD2 | Left |
| LD3 | Right |
| LD4 | Architecture updated |
| LD5 | Frame done |
| LD6 | Sensor frame valid |
| LD7 | Heartbeat |

---

## 7. Alternative sensor options

### A. Digilent Pmod AD2 (easiest, no bare ADC wiring)

- Stack **2× Pmod AD2** on JA + JC (2 channels each) or use a 4-channel Pmod.
- Replace `mcp3208_spi` with a driver for the AD2 SPI protocol.

### B. Zynq XADC (no external ADC)

- Route analog into **AMS header J2** (VP/VN / VAUX).
- Requires Vivado **XADC Wizard** IP and PS or PL wrapper — more setup, fewer wires.

### C. Digital sensors (ultrasonic pulse)

- Need a **pulse-width capture** RTL block instead of `mcp3208_spi`.

---

## 8. Troubleshooting

| Symptom | Check |
|---------|--------|
| No heartbeat LED | Bitstream programmed? SW0 down? JP7=JTAG? |
| LEDs stuck, no direction | ADC wiring, sensor power, MCP3208 CS/SCK |
| Random directions | Sensor reference 3.3 V, common GND, noise on analog lines |
| Vivado no device | USB cable, Digilent driver, try another USB port |
| Timing failed | Re-run impl; or add Clock Wizard 125→50 MHz and set `CLK_HZ=50000000` |

---

## 9. File reference

| File | Purpose |
|------|---------|
| `rtl/snn_car_zedboard.v` | ZedBoard top |
| `rtl/mcp3208_spi.v` | Sensor ADC driver |
| `constraints/zedboard_snn_car.xdc` | Pin constraints |
| `vivado_zedboard_create.tcl` | Vivado project script |

This folder is the ZedBoard design only. The DE10-Lite sources stay in `light_snn_car_FPGAv1`.
