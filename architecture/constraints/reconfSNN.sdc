# reconfSNN / snn_car — timing constraints for Compcarta (Nangate45)
# 50 MHz system clock, active-high reset

set clk_name clk
set clk_period 20.0

create_clock -name $clk_name -period $clk_period [get_ports clk]

set_clock_uncertainty 0.5 [get_clocks $clk_name]

# Async reset — do not time as a clock
set_false_path -from [get_ports rst]

# UART is slow vs core clock; relax I/O to internal paths if needed
set_input_delay  2.0 -clock $clk_name [get_ports uart_rx]
set_output_delay 2.0 -clock $clk_name [get_ports uart_tx]
set_output_delay 2.0 -clock $clk_name [get_ports leds*]

# Default I/O delay for any other inputs/outputs
set_input_delay  2.0 -clock $clk_name [all_inputs]
set_output_delay 2.0 -clock $clk_name [all_outputs]

# Reset recovery/removal (tool-specific; safe default)
set_false_path -from [get_ports rst] -to [all_registers]
