"""EDA tool command keyword database and stage mapping.

Each mapping goes from a command name (or prefix) to the EDA stage it belongs
to.  The ``classify_*`` helpers return best-effort labels based on keyword
matching against the text of a code chunk.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Synopsys (Design Compiler, PrimeTime, IC Compiler II, Formality, …)
# ---------------------------------------------------------------------------
SYNOPSYS_COMMANDS: dict[str, str] = {
    # Synthesis
    "read_verilog": "synthesis",
    "read_sverilog": "synthesis",
    "read_vhdl": "synthesis",
    "read_ddc": "synthesis",
    "read_db": "synthesis",
    "read_file": "synthesis",
    "analyze": "synthesis",
    "elaborate": "synthesis",
    "compile": "synthesis",
    "compile_ultra": "synthesis",
    "uniquify": "synthesis",
    "link": "synthesis",
    "check_design": "synthesis",
    "set_dont_touch": "synthesis",
    "set_dont_use": "synthesis",
    "set_size_only": "synthesis",
    "set_fix_hold": "synthesis",
    "write_file": "synthesis",
    "write": "synthesis",
    "remove_design": "synthesis",
    "current_design": "synthesis",
    "change_names": "synthesis",
    "define_design_lib": "synthesis",
    "set_wire_load_model": "synthesis",
    "set_wire_load_mode": "synthesis",
    "set_operating_conditions": "synthesis",
    "group_path": "synthesis",
    "set_ideal_network": "synthesis",
    "set_ideal_latency": "synthesis",
    "ungroup": "synthesis",
    "set_flatten": "synthesis",
    "set_structure": "synthesis",
    "set_boundary_optimization": "synthesis",
    "balance_buffer": "synthesis",
    "insert_dft": "synthesis",
    "set_dft_signal": "synthesis",
    "create_test_protocol": "synthesis",
    "preview_dft": "synthesis",
    "set_clock_gating_style": "synthesis",
    "insert_clock_gating": "synthesis",
    "report_clock_gating": "synthesis",

    # Timing / Constraints (SDC)
    "create_clock": "constraint",
    "create_generated_clock": "constraint",
    "set_clock_uncertainty": "constraint",
    "set_clock_latency": "constraint",
    "set_clock_transition": "constraint",
    "set_clock_groups": "constraint",
    "set_false_path": "constraint",
    "set_multicycle_path": "constraint",
    "set_max_delay": "constraint",
    "set_min_delay": "constraint",
    "set_input_delay": "constraint",
    "set_output_delay": "constraint",
    "set_load": "constraint",
    "set_driving_cell": "constraint",
    "set_input_transition": "constraint",
    "set_max_fanout": "constraint",
    "set_max_capacitance": "constraint",
    "set_max_transition": "constraint",
    "set_max_area": "constraint",
    "set_disable_timing": "constraint",
    "set_case_analysis": "constraint",
    "set_propagated_clocks": "constraint",
    "set_units": "constraint",
    "all_clocks": "constraint",
    "all_inputs": "constraint",
    "all_outputs": "constraint",
    "all_registers": "constraint",
    "get_clocks": "constraint",
    "get_ports": "constraint",
    "get_pins": "constraint",
    "get_nets": "constraint",
    "get_cells": "constraint",
    "get_lib_cells": "constraint",
    "get_lib_pins": "constraint",

    # Timing analysis
    "report_timing": "timing",
    "report_constraint": "timing",
    "report_area": "timing",
    "report_power": "timing",
    "report_qor": "timing",
    "report_clock": "timing",
    "report_clock_timing": "timing",
    "report_design": "timing",
    "report_hierarchy": "timing",
    "report_net": "timing",
    "report_cell": "timing",
    "report_port": "timing",
    "report_reference": "timing",
    "report_resources": "timing",
    "report_transitive_fanin": "timing",
    "report_transitive_fanout": "timing",
    "check_timing": "timing",
    "update_timing": "timing",
    "get_timing_paths": "timing",
    "sizeof_collection": "timing",
    "get_attribute": "timing",
    "index_collection": "timing",

    # PrimeTime specific
    "read_parasitics": "timing",
    "set_analysis_type": "timing",
    "report_bottleneck": "timing",
    "report_delay_calculation": "timing",

    # Power
    "report_power": "power",
    "set_switching_activity": "power",
    "read_saif": "power",
    "propagate_switching_activity": "power",
    "set_power_prediction": "power",

    # ICC2 / Physical
    "read_def": "pnr",
    "write_def": "pnr",
    "read_lef": "pnr",
    "initialize_floorplan": "floorplan",
    "create_floorplan": "floorplan",
    "create_placement": "pnr",
    "legalize_placement": "pnr",
    "place_opt": "pnr",
    "clock_opt": "pnr",
    "route_auto": "pnr",
    "route_opt": "pnr",
    "create_power_straps": "power",
    "create_pg_ring": "power",
    "connect_pg_net": "power",
}

# ---------------------------------------------------------------------------
# Cadence (Innovus, Genus, Tempus, …)
# ---------------------------------------------------------------------------
CADENCE_COMMANDS: dict[str, str] = {
    # Genus / Synthesis
    "read_hdl": "synthesis",
    "read_lib": "synthesis",
    "set_db": "synthesis",
    "syn_generic": "synthesis",
    "syn_map": "synthesis",
    "syn_opt": "synthesis",
    "write_hdl": "synthesis",
    "write_sdc": "synthesis",
    "write_do_lec": "synthesis",
    "write_snapshot": "synthesis",

    # Innovus / PnR
    "init_design": "pnr",
    "setDesignMode": "pnr",
    "setAnalysisMode": "timing",
    "setOptMode": "pnr",
    "setNanoRouteMode": "pnr",
    "setPlaceMode": "pnr",
    "setRouteMode": "pnr",
    "floorPlan": "floorplan",
    "planDesign": "floorplan",
    "create_floorplan": "floorplan",
    "snapFPlan": "floorplan",
    "addHaloToBlock": "floorplan",
    "place_opt_design": "pnr",
    "place_design": "pnr",
    "refine_place": "pnr",
    "ccopt_design": "pnr",
    "route_design": "pnr",
    "opt_design": "pnr",
    "eco_design": "pnr",
    "defIn": "pnr",
    "defOut": "pnr",
    "lefIn": "pnr",
    "loadDefFile": "pnr",
    "saveDesign": "pnr",
    "restoreDesign": "pnr",
    "verify_drc": "pnr",
    "verify_connectivity": "pnr",
    "ecoRoute": "pnr",

    # MMMC
    "create_library_set": "constraint",
    "create_constraint_mode": "constraint",
    "create_rc_corner": "constraint",
    "create_delay_corner": "constraint",
    "create_analysis_view": "constraint",
    "set_analysis_view": "constraint",

    # Power
    "globalNetConnect": "power",
    "addRing": "power",
    "addStripe": "power",
    "sroute": "power",
    "addIoFiller": "power",
    "setSrouteMode": "power",
    "set_power_analysis_mode": "power",
    "report_power": "power",

    # Timing
    "timeDesign": "timing",
    "optDesign": "timing",
    "report_timing": "timing",
    "report_constraint": "timing",
    "setExtractRCMode": "timing",
    "extractRC": "timing",
    "write_sdf": "timing",
}

# ---------------------------------------------------------------------------
# General / tool-agnostic TCL utilities
# ---------------------------------------------------------------------------
GENERAL_COMMANDS: dict[str, str] = {
    "source": "utility",
    "package": "utility",
    "puts": "utility",
    "open": "utility",
    "close": "utility",
    "file": "utility",
    "glob": "utility",
    "exec": "utility",
    "eval": "utility",
    "uplevel": "utility",
    "upvar": "utility",
    "info": "utility",
    "lappend": "utility",
    "lindex": "utility",
    "llength": "utility",
    "lrange": "utility",
    "lsearch": "utility",
    "lsort": "utility",
    "lreplace": "utility",
    "list": "utility",
    "join": "utility",
    "split": "utility",
    "string": "utility",
    "regexp": "utility",
    "regsub": "utility",
    "format": "utility",
    "scan": "utility",
    "dict": "utility",
    "array": "utility",
    "return": "utility",
    "error": "utility",
    "after": "utility",
    "clock": "utility",
}


def _build_lookup() -> dict[str, tuple[str, str]]:
    """Build a unified lookup: command -> (eda_tool, eda_stage)."""
    table: dict[str, tuple[str, str]] = {}
    for cmd, stage in SYNOPSYS_COMMANDS.items():
        table[cmd] = ("synopsys", stage)
    for cmd, stage in CADENCE_COMMANDS.items():
        table[cmd] = ("cadence", stage)
    for cmd, stage in GENERAL_COMMANDS.items():
        table.setdefault(cmd, ("general", stage))
    return table


COMMAND_LOOKUP: dict[str, tuple[str, str]] = _build_lookup()


def classify_tool(code: str) -> str:
    """Return the most likely EDA tool for a code snippet.

    Scores each tool by counting keyword hits and returns the winner.
    """
    scores: dict[str, int] = {"synopsys": 0, "cadence": 0, "general": 0}
    words = set(code.split())

    for word in words:
        clean = word.strip("$[]{}();\"'\\")
        entry = COMMAND_LOOKUP.get(clean)
        if entry is not None:
            scores[entry[0]] += 1

    best = max(scores, key=lambda k: scores[k])
    if scores[best] == 0:
        return "unknown"
    if best == "general":
        non_general = {k: v for k, v in scores.items() if k != "general"}
        if max(non_general.values()) > 0:
            return max(non_general, key=lambda k: non_general[k])
    return best


def classify_stage(code: str) -> str:
    """Return the most likely EDA stage for a code snippet."""
    scores: dict[str, int] = {}
    words = set(code.split())

    for word in words:
        clean = word.strip("$[]{}();\"'\\")
        entry = COMMAND_LOOKUP.get(clean)
        if entry is not None:
            stage = entry[1]
            scores[stage] = scores.get(stage, 0) + 1

    if not scores:
        return "unknown"
    return max(scores, key=lambda k: scores[k])
