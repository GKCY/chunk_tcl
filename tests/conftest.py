"""Shared pytest fixtures and sample data."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Sample TCL snippets for unit tests (valid syntax for tree-sitter)
# ---------------------------------------------------------------------------

SAMPLE_MINIMAL_TCL = b"""
set x 1
puts "hello"
"""

SAMPLE_PROC = b"""
proc my_proc {a b} {
    set sum [expr {$a + $b}]
    return $sum
}
"""

SAMPLE_NAMESPACE = b"""
namespace eval my_ns {
    proc internal {} { return 42 }
    set value 10
}
"""

SAMPLE_CONTROL_FLOW = b"""
if {$x > 0} {
    puts "positive"
} else {
    puts "non-positive"
}
foreach item $list {
    puts $item
}
"""

SAMPLE_SYNOPSYS_COMMANDS = b"""
read_verilog top.v
read_sverilog pkg.sv
create_clock -period 10 -name clk [get_ports clk]
compile_ultra
report_timing
"""

SAMPLE_CADENCE_COMMANDS = b"""
read_hdl top.v
floorPlan -site CoreSite -r 0.7 0.8
addRing -type core_rings -nets {VDD VSS}
place_opt_design
"""

SAMPLE_COMMAND_GROUP = b"""
# Setup
set search_path [list . /libs]
set target_library "slow.db"

# Read design
read_verilog ../rtl/top.v
current_design top
link
"""


@pytest.fixture
def tmp_corpus_dir():
    """Create a temporary directory with sample TCL files."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d)
        (path / "simple.tcl").write_bytes(SAMPLE_MINIMAL_TCL)
        (path / "proc.tcl").write_bytes(SAMPLE_PROC)
        (path / "synopsys.tcl").write_bytes(SAMPLE_SYNOPSYS_COMMANDS)
        yield path


@pytest.fixture
def sample_proc_bytes():
    """Raw bytes of a simple proc definition."""
    return SAMPLE_PROC


@pytest.fixture
def sample_namespace_bytes():
    """Raw bytes of a namespace block."""
    return SAMPLE_NAMESPACE


@pytest.fixture
def sample_synopsys_bytes():
    """Raw bytes of Synopsys-style TCL."""
    return SAMPLE_SYNOPSYS_COMMANDS


@pytest.fixture
def sample_cadence_bytes():
    """Raw bytes of Cadence-style TCL."""
    return SAMPLE_CADENCE_COMMANDS


# ---------------------------------------------------------------------------
# Additional sample TCL for extended tests
# ---------------------------------------------------------------------------

SAMPLE_CALL_GRAPH = b"""
proc helper {x} {
    set result [expr {$x * 2}]
    return $result
}
proc caller {a b} {
    set val [helper $a]
    set val2 [helper $b]
    return [expr {$val + $val2}]
}
"""

SAMPLE_CALL_GRAPH_TRANSITIVE = b"""
proc base {} {
    set x 1
    return $x
}
proc middle {} {
    set val [base]
    return [expr {$val + 1}]
}
proc top_caller {} {
    set result [middle]
    puts "result: $result"
    return $result
}
"""

SAMPLE_CALL_GRAPH_CYCLE = b"""
proc ping {n} {
    if {$n <= 0} { return 0 }
    puts "ping $n"
    return [pong [expr {$n - 1}]]
}
proc pong {n} {
    if {$n <= 0} { return 0 }
    puts "pong $n"
    return [ping [expr {$n - 1}]]
}
"""

SAMPLE_CONTROL_FLOW_WITH_CONTEXT = b"""
set threshold 10
# Check if threshold exceeded
if {$value > $threshold} {
    puts "exceeded"
    set alert 1
} else {
    puts "ok"
    set alert 0
}
"""

SAMPLE_CONTROL_FLOW_IN_PROC = b"""
proc check_mode {mode} {
    if {$mode eq "debug"} {
        puts "Debug mode"
        return 1
    }
    return 0
}
"""

SAMPLE_FOREACH_WITH_CONTEXT = b"""
set items [list a b c d e]
# Process each item
foreach item $items {
    puts "Processing: $item"
    set result [string toupper $item]
    puts "Result: $result"
}
"""

SAMPLE_COMMENT_GROUPS_TWO_SECTIONS = b"""
# Read design
read_verilog a.v
read_verilog b.v
current_design top

# Constraints
create_clock -period 10 -name clk [get_ports clk]
set_input_delay -clock clk 2.0 [all_inputs]
set_output_delay -clock clk 1.5 [all_outputs]
"""

SAMPLE_LEADING_COMMENTS_PROC = b"""
# This is a utility proc
# It computes the sum
proc compute_sum {a b} {
    set result [expr {$a + $b}]
    return $result
}
"""

_ns_vars = "\n".join(f"    set var_{i} {i}" for i in range(20))
SAMPLE_OVERSIZED_NAMESPACE = (
    "namespace eval ::big_ns {\n"
    "    proc inner_proc {x} {\n"
    "        set a [expr {$x + 1}]\n"
    "        set b [expr {$x * 2}]\n"
    "        return [expr {$a + $b}]\n"
    "    }\n"
    + _ns_vars + "\n"
    "}"
).encode()


@pytest.fixture
def sample_call_graph_bytes():
    return SAMPLE_CALL_GRAPH


@pytest.fixture
def sample_call_graph_transitive_bytes():
    return SAMPLE_CALL_GRAPH_TRANSITIVE


@pytest.fixture
def sample_call_graph_cycle_bytes():
    return SAMPLE_CALL_GRAPH_CYCLE


@pytest.fixture
def sample_control_flow_context_bytes():
    return SAMPLE_CONTROL_FLOW_WITH_CONTEXT


@pytest.fixture
def sample_control_flow_in_proc_bytes():
    return SAMPLE_CONTROL_FLOW_IN_PROC


@pytest.fixture
def sample_foreach_context_bytes():
    return SAMPLE_FOREACH_WITH_CONTEXT


@pytest.fixture
def sample_synopsys_file_bytes():
    """Load the full Synopsys corpus file."""
    path = Path(__file__).resolve().parent.parent / "corpus" / "sample_synopsys.tcl"
    if path.exists():
        return path.read_bytes()
    pytest.skip("Corpus file not found")


@pytest.fixture
def sample_cadence_file_bytes():
    """Load the full Cadence corpus file."""
    path = Path(__file__).resolve().parent.parent / "corpus" / "sample_cadence.tcl"
    if path.exists():
        return path.read_bytes()
    pytest.skip("Corpus file not found")
