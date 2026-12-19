# SNN car on ZedBoard

PL-only design for the ZedBoard (XC7Z020-clg484-1). Four analog sensors are read by an MCP3208 on PMOD JB. On-board buttons are train and direction. The ARM processor is not used.

Pin-level notes are also in `docs/ZEDBOARD.md`.

## What you need

- ZedBoard
- Vivado 2020.2 or newer, with Zynq-7000 device support (WebPACK covers this part)
- Digilent USB-JTAG cable (the PROG / USB port on the board)
- MCP3208, powered at 3.3 V
- Four analog sensors, 0 V to 3.3 V at the ADC pins

PMOD JB is 3.3 V. A 5 V sensor signal must be divided before it reaches the ADC or the FPGA. A 20 kΩ series resistor and a 10 kΩ resistor to ground brings a 5 V output down to about 1.7 V.

## 1. Wire the ADC

Power the MCP3208 from PMOD 3.3 V and GND. VDD and VREF both go to 3.3 V. AGND and DGND go to GND.

| PMOD JB | FPGA pin | MCP3208 |
|---------|----------|---------|
| JB1 | W12 | CLK (SCK) |
| JB2 | W11 | DIN (MOSI) |
| JB3 | V10 | DOUT (MISO) |
| JB4 | W8 | CS |
| 3V3 | — | VDD, VREF |
| GND | — | AGND, DGND |

| Sensor | MCP3208 channel | Mosaic tile at reset |
|--------|-----------------|----------------------|
| 1 | CH0 | N0 |
| 2 | CH1 | N1 |
| 3 | CH2 | N2 |
| 4 | CH3 | N3 |

Share one ground between the ZedBoard, the ADC, and the sensors.

## 2. Set the board jumpers

1. Power the board from the barrel jack or the USB-UART/JTAG port.
2. Set **JP7** to **JTAG**.
3. Set **JP8** to **USB**.
4. Plug the PROG USB cable into the PC.
5. Leave **SW0** down. Up holds the design in reset.

## 3. Create the Vivado project

Open a Vivado command prompt, then:

```bat
cd snn_car_zedboard
vivado -mode batch -source vivado_zedboard_create.tcl
```

This creates `snn_car_zedboard/snn_car_zedboard.xpr` with top module `snn_car_zedboard` and `constraints/zedboard_snn_car.xdc`.

In the Vivado GUI the same script is **Tools → Run Tcl Script**.

## 4. Build the bitstream

In the Vivado Tcl console:

```tcl
open_project snn_car_zedboard/snn_car_zedboard.xpr
launch_runs synth_1 -jobs 4
wait_on_run synth_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
```

The bitstream is:

`snn_car_zedboard/snn_car_zedboard.runs/impl_1/snn_car_zedboard.bit`

Synthesis and implementation take several minutes. If `synth_1` fails, open the run log before launching implementation.

## 5. Program the FPGA

1. **Flow → Open Hardware Manager → Open Target → Auto Connect.**
2. **Program Device.**
3. Select the `.bit` file from step 4.
4. Program the PL only. This design has no FSBL and does not boot Linux.

SW0 must be down after programming.

## 6. Check that it is alive

| LED | Meaning |
|-----|---------|
| LD7 | Heartbeat. Blinks if the 125 MHz clock is running and SW0 is down. |
| LD6 | ADC frame. Pulses when a new set of four samples arrives (about 50 Hz). |
| LD5 | SNN frame finished. |
| LD4 | Architecture updated (train was held on a frame). |
| LD0 | Front |
| LD1 | Back |
| LD2 | Left |
| LD3 | Right |

LD7 blinking and LD6 pulsing means the clock, reset, and ADC path are working.

LD0–LD3 stay off with the weights as they are now. The output neurons integrate only the 32×4 column current, and those conductances are still at reset, so that current is about zero. Train and a direction button write the 4×4, and that current is not added into the output.

## 7. Buttons

All five are active high.

| Button | Effect |
|--------|--------|
| SW0 up | Reset. SW0 down runs. |
| BTNC (center) | Train. |
| BTNU | Front, 4×4 column 0 |
| BTND | Back, column 1 |
| BTNL | Left, column 2 |
| BTNR | Right, column 3 |

Hold **BTNC** together with one direction through the end of a sensor frame. If the strongest sensor current is at least 12, that one column of the 4×4 is overwritten. Front wins if more than one direction is held. The 32×4 is not written.

Hold **BTNC** alone, with no direction, and the mosaic enables update on the next frame. A direction button alone changes nothing.

## If something does not come up

| What you see | What to check |
|--------------|----------------|
| Hardware Manager finds no device | PROG USB cable, JP7 = JTAG, JP8 = USB, Digilent driver |
| LD7 stays off | Bitstream programmed, SW0 down |
| LD7 blinks, LD6 never pulses | MCP3208 power, CS/SCK/MOSI/MISO, common GND |
| LD0–LD3 stay off | Expected until the 32×4 weights are written |
