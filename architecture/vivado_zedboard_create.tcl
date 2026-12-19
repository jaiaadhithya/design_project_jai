# Vivado TCL — create PL-only project for ZedBoard (xc7z020clg484-1)
# Run from project root:
#   vivado -mode batch -source vivado_zedboard_create.tcl
# Or in Vivado Tcl Console: source vivado_zedboard_create.tcl

set script_dir [file normalize [file dirname [info script]]]
set proj_name  snn_car_zedboard
set part       xc7z020clg484-1

set rtl_files [list \
  [file join $script_dir rtl snn_car_zedboard.v] \
  [file join $script_dir rtl mcp3208_spi.v] \
  [file join $script_dir rtl snn_core.v] \
  [file join $script_dir rtl arch_manager.v] \
  [file join $script_dir rtl mosaic_mesh.v] \
  [file join $script_dir rtl neuron_tile.v] \
  [file join $script_dir rtl routing_tile_link.v] \
  [file join $script_dir rtl crossbar.v] \
  [file join $script_dir rtl dir_col_write.v] \
  [file join $script_dir rtl memristor_cell.v] \
]

set xdc_file [file join $script_dir constraints zedboard_snn_car.xdc]

if {[file exists $proj_name]} {
  file delete -force $proj_name
}

create_project $proj_name $script_dir/$proj_name -part $part -force
set_property target_language Verilog [current_project]

add_files -norecurse $rtl_files
add_files -fileset constrs_1 -norecurse $xdc_file

set_property top snn_car_zedboard [current_fileset]

update_compile_order -fileset sources_1

puts "Project created: $script_dir/$proj_name"
puts "Next: open_project $script_dir/$proj_name/$proj_name.xpr"
puts "       launch_runs synth_1 -jobs 4"
puts "       launch_runs impl_1 -to_step write_bitstream -jobs 4"
puts "       Program .bit via Hardware Manager (JTAG)"
