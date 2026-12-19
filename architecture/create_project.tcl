# create_project.tcl — Create Quartus project for Terasic DE10-Lite
# Run in Quartus Tcl Console: source create_project.tcl
# Or: quartus_sh -t create_project.tcl

set script_path [info script]
if {$script_path eq ""} {
    post_message "ERROR: Run via: source <full_path>/create_project.tcl"
    return
}
set script_dir [file normalize [file dirname $script_path]]
cd $script_dir

set project_name "light_snn_car"
set revision_name "light_snn_car"
set de10_lite_top_entity "snn_car"

post_message "Using script directory: $script_dir"

if {[is_project_open]} {
    if {[catch {project_close} err]} {
        post_message "WARNING: Could not close project: $err"
    }
}

foreach f {light_snn_car.qpf light_snn_car.qsf db incremental_db} {
    if {[file exists $f]} {
        post_message "Deleting old '$f'..."
        if {[catch {file delete -force -- $f} err]} {
            post_message "ERROR: Could not delete '$f'. Close Quartus and retry."
            return
        }
    }
}

project_new ${project_name} -revision ${revision_name} -overwrite
project_open -current_revision ${revision_name}

source [file join $script_dir de10_lite_assignments.tcl]
de10_lite_apply_assignments

if {[llength [info commands project_save]]} {
    project_save
}

post_message "--------------------------------------------------------"
post_message "PROJECT CREATED — DE10-Lite (10M50DAF484C7G), top snn_car"
post_message "Next: source de10_lite_build_program.tcl  (compile + program)"
post_message "  or: quartus_sh -t de10_lite_build_program.tcl --compile-only"
post_message "--------------------------------------------------------"
