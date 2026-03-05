# ============================================================
# Cadence Innovus Place & Route script
# ============================================================

# MMMC setup
create_library_set -name lib_slow \
    -timing {/libs/slow.lib}
create_library_set -name lib_fast \
    -timing {/libs/fast.lib}

create_constraint_mode -name func_mode \
    -sdc_files {./constraints/func.sdc}

create_rc_corner -name rc_worst \
    -qx_tech_file {/tech/qrc_worst.tch}
create_rc_corner -name rc_best \
    -qx_tech_file {/tech/qrc_best.tch}

create_delay_corner -name delay_slow \
    -library_set lib_slow \
    -rc_corner rc_worst
create_delay_corner -name delay_fast \
    -library_set lib_fast \
    -rc_corner rc_best

create_analysis_view -name view_slow \
    -constraint_mode func_mode \
    -delay_corner delay_slow
create_analysis_view -name view_fast \
    -constraint_mode func_mode \
    -delay_corner delay_fast

set_analysis_view \
    -setup {view_slow} \
    -hold {view_fast}

# Initialize design
init_design

# Floorplanning
floorPlan -site CoreSite -r 0.7 0.8 10 10 10 10
addHaloToBlock 5 5 5 5 -allBlock

# Power planning
globalNetConnect VDD -type pgpin -pin VDD -all
globalNetConnect VSS -type pgpin -pin VSS -all
addRing -type core_rings -nets {VDD VSS} \
    -width 2 -spacing 1 -layer {top M9 bottom M9 left M8 right M8}
addStripe -nets {VDD VSS} -layer M9 \
    -width 1.5 -spacing 0.5 -set_to_set_distance 20

sroute -connect {blockPin padPin corePin} \
    -layerChangeRange {M1 M8} \
    -allowJogging 1 -allowLayerChange 1

# Placement
setPlaceMode -congEffort high
place_opt_design

# CTS
ccopt_design

# Routing
setNanoRouteMode -drouteFixAntenna true
setNanoRouteMode -routeWithTimingDriven true
route_design

# Post-route optimization
setOptMode -fixFanoutLoad true
opt_design -postRoute

# Timing analysis
timeDesign -postRoute -hold
timeDesign -postRoute -setup

# Verification
verify_drc
verify_connectivity

# Write outputs
defOut -floorplan -netlist -routing ../output/top_pnr.def
saveDesign ../output/top_pnr.enc

# Utility: check and fix DRC violations iteratively
proc fix_drc_iterative {max_iter} {
    for {set i 0} {$i < $max_iter} {incr i} {
        set violations [verify_drc -limit 1000]
        if {$violations == 0} {
            puts "DRC clean after $i iterations"
            return 0
        }
        puts "Iteration $i: $violations DRC violations remaining"
        ecoRoute -fix_drc
    }
    puts "WARNING: Still has DRC violations after $max_iter iterations"
    return 1
}

# Utility: generate timing reports for all analysis views
proc report_all_views {} {
    foreach view [get_analysis_view -list] {
        puts "--- View: $view ---"
        set_analysis_view -setup $view
        timeDesign -postRoute -setup
        report_timing -max_paths 10
    }
}

# Automated ECO flow
proc run_eco_flow {eco_file} {
    puts "Loading ECO changes from $eco_file"
    source $eco_file
    place_opt_design -incremental
    ccopt_design -incremental
    route_design -globalDetail
    opt_design -postRoute
    verify_drc
    verify_connectivity
    puts "ECO flow completed"
}
