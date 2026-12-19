# reconfSNN / snn_car — CDC constraints for Catalyzer (Compcarta)
# Upload this file in the project "CDC Constraints" field before cdc.run.
#
# Design: single clock domain only (clk @ 50 MHz). No generated clocks.
# uart_rx is an async serial pin but is oversampled in uart_rx on clk.
# frame_valid is a one-cycle pulse in clk — not a second clock.

set clk_period 20.0

create_clock -name clk -period $clk_period [get_ports clk]

# Async reset (active high) — not a clock domain
set_false_path -from [get_ports rst]
set_false_path -from [get_ports rst] -to [all_registers]

# Slow external UART bit stream — bound I/O into the clk domain (not a CDC clock)
set_input_delay  -max 2.0 -clock clk [get_ports uart_rx]
set_output_delay -max 2.0 -clock clk [get_ports uart_tx]
set_output_delay -max 2.0 -clock clk [get_ports leds*]
