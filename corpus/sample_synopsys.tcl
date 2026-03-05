# ============================================================
# Synopsys Design Compiler synthesis script
# ============================================================

# Setup library paths
set search_path [list . ../lib /eda/libs/std]
set target_library "slow_vth.db"
set link_library "* $target_library"

# Read design
read_verilog ../rtl/top.v
read_verilog ../rtl/sub_block.v
current_design top
link
uniquify

# Apply timing constraints
source ./constraints/timing.sdc
create_clock -period 10 -name clk [get_ports clk]
set_clock_uncertainty 0.2 [get_clocks clk]
set_clock_transition 0.1 [get_clocks clk]
set_input_delay -clock clk -max 2.0 [all_inputs]
set_output_delay -clock clk -max 1.5 [all_outputs]
set_max_fanout 20 [current_design]
set_max_transition 0.3 [current_design]
set_max_capacitance 0.5 [current_design]

# Set false paths between async clock domains
set_false_path -from [get_clocks clk_a] -to [get_clocks clk_b]
set_false_path -from [get_clocks clk_b] -to [get_clocks clk_a]
set_multicycle_path 2 -setup -from [get_pins reg_a/Q] -to [get_pins reg_b/D]

# Compile the design
compile_ultra -no_autoungroup -retime
set_dont_touch [get_cells u_pll]

# Incremental compile for timing closure
if {[sizeof_collection [get_timing_paths -slack_lesser_than 0]] > 0} {
    puts "WARNING: Negative slack detected, running incremental compile"
    compile_ultra -incremental
    report_timing -max_paths 10
}

# Reports
report_timing -max_paths 20 -sort_by slack
report_area -hierarchy
report_power -analysis_effort high
report_qor
check_design

# Write outputs
change_names -rules verilog -hierarchy
write_file -format verilog -hierarchy -output ../output/top_syn.v
write_file -format ddc -hierarchy -output ../output/top_syn.ddc
write -format sdc -output ../output/top_syn.sdc

# ============================================================
# Utility procedures
# ============================================================

# Get the worst negative slack in the current design
proc get_worst_slack {} {
    set paths [get_timing_paths -max_paths 1 -sort_by slack]
    if {[sizeof_collection $paths] > 0} {
        set slack [get_attribute [index_collection $paths 0] slack]
        return $slack
    }
    return 0.0
}

# Apply clock gating on registers with enable signals
proc insert_clock_gating {threshold} {
    set_clock_gating_style -minimum_bitwidth $threshold
    foreach clk [all_clocks] {
        set regs [all_registers -clock $clk]
        if {[sizeof_collection $regs] > $threshold} {
            insert_clock_gating -global
            puts "Inserted clock gating for clock: $clk"
        }
    }
    report_clock_gating -summary
}

# Report timing for all clock domains with WNS summary
proc report_all_clock_timing {} {
    foreach clk [all_clocks] {
        puts "========================================"
        puts "Clock: [get_attribute $clk full_name]"
        puts "Period: [get_attribute $clk period]"
        puts "========================================"
        report_timing -from $clk -max_paths 5
    }
}

# Create multicycle path constraints between two registers
proc set_multicycle_between {from_reg to_reg cycles} {
    set_multicycle_path $cycles -setup \
        -from [get_pins ${from_reg}/Q] \
        -to [get_pins ${to_reg}/D]
    set_multicycle_path [expr {$cycles - 1}] -hold \
        -from [get_pins ${from_reg}/Q] \
        -to [get_pins ${to_reg}/D]
    puts "Set multicycle path ($cycles cycles) from $from_reg to $to_reg"
}

# Run full timing closure analysis and report
proc run_timing_closure {} {
    set wns [get_worst_slack]
    if {$wns < 0} {
        puts "WNS = $wns, running incremental compile..."
        compile_ultra -incremental
        set wns [get_worst_slack]
        puts "After incremental: WNS = $wns"
    }
    report_all_clock_timing
    puts "Timing closure analysis complete"
}

namespace eval ::dc_utils {
    variable verbose 0

    proc log {msg} {
        variable verbose
        if {$verbose} {
            puts "\[DC_UTILS\] $msg"
        }
    }

    proc set_verbose {val} {
        variable verbose
        set verbose $val
    }
}
