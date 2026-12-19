# ZedBoard (XC7Z020-clg484-1) constraints for snn_car_zedboard
# Reference: Digilent Zedboard-Master.xdc

# --- 125 MHz clock (GCLK, Bank 13) ---
set_property PACKAGE_PIN Y9 [get_ports clk_125]
set_property IOSTANDARD LVCMOS33 [get_ports clk_125]
create_clock -period 8.000 -name sys_clk [get_ports clk_125]

# --- Reset: SW0 UP = reset (matches DE10-Lite SW0 habit) ---
set_property PACKAGE_PIN F22 [get_ports rst]
set_property IOSTANDARD LVCMOS18 [get_ports rst]

# --- Buttons: BTNC=train, BTNU/D/L/R = direction ---
set_property PACKAGE_PIN P16 [get_ports btn_train]
set_property PACKAGE_PIN T18 [get_ports btn_front]
set_property PACKAGE_PIN R16 [get_ports btn_back]
set_property PACKAGE_PIN N15 [get_ports btn_left]
set_property PACKAGE_PIN R18 [get_ports btn_right]
set_property IOSTANDARD LVCMOS18 [get_ports {btn_train btn_front btn_back btn_left btn_right}]

# --- Status LEDs LD0-LD7 ---
set_property PACKAGE_PIN T22 [get_ports {leds[0]}]
set_property PACKAGE_PIN T21 [get_ports {leds[1]}]
set_property PACKAGE_PIN U22 [get_ports {leds[2]}]
set_property PACKAGE_PIN U21 [get_ports {leds[3]}]
set_property PACKAGE_PIN V22 [get_ports {leds[4]}]
set_property PACKAGE_PIN W22 [get_ports {leds[5]}]
set_property PACKAGE_PIN U19 [get_ports {leds[6]}]
set_property PACKAGE_PIN U14 [get_ports {leds[7]}]
set_property IOSTANDARD LVCMOS33 [get_ports {leds[*]}]

# --- MCP3208 SPI ADC on PMOD JB (sensor front-end) ---
# JB1=SCK, JB2=MOSI, JB3=MISO, JB4=CS
set_property PACKAGE_PIN W12 [get_ports adc_sck]
set_property PACKAGE_PIN W11 [get_ports adc_mosi]
set_property PACKAGE_PIN V10 [get_ports adc_miso]
set_property PACKAGE_PIN W8  [get_ports adc_cs]
set_property IOSTANDARD LVCMOS33 [get_ports {adc_sck adc_mosi adc_miso adc_cs}]

# --- Optional debug UART on PMOD JA (for PC dashboard; disable if unused) ---
# JA1=rx (into FPGA), JA2=tx (from FPGA) — cross-connect to USB-UART dongle if needed
#set_property PACKAGE_PIN Y11  [get_ports uart_rx_dbg]
#set_property PACKAGE_PIN AA11 [get_ports uart_tx_dbg]
#set_property IOSTANDARD LVCMOS33 [get_ports {uart_rx_dbg uart_tx_dbg}]
