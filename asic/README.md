# ASIC / Compcarta path

Next step after the ZedBoard path: convert the verified RTL toward a **GDS2** through **Compcarta / Catalyzer** (Nangate45-class flow).

## Status (as of Design Project presentation)

- RTL regressions for the FPGA / transaction / policy path: **done**
- Current focus: **CDC checks** and related signoff
- Goal: tapeout on silicon

## Files

| File | Role |
|------|------|
| `reconfSNN_cdc.tcl` | Clock-domain crossing constraint sketch (async UART RX into core clock) |

This folder is a pointer into the ASIC effort; it is not a full PDK or tapeout drop.
