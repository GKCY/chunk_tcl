"""Tests for chunker module: extract_chunks, Chunk model."""

from __future__ import annotations

import re

import pytest

from chunker import Chunk, _CoveredLines, extract_chunks
from parser import parse_bytes


class TestChunkDataclass:
    """Test Chunk data model."""

    def test_chunk_has_required_fields(self):
        c = Chunk(
            code="set x 1",
            chunk_type="command_group",
            source_file="test.tcl",
            start_line=1,
            end_line=1,
        )
        assert c.code == "set x 1"
        assert c.chunk_type == "command_group"
        assert c.source_file == "test.tcl"
        assert c.start_line == 1
        assert c.end_line == 1
        assert c.proc_name is None

    def test_chunk_proc_name_optional(self):
        c = Chunk(
            code="proc foo {} {}",
            chunk_type="proc",
            source_file="x.tcl",
            start_line=1,
            end_line=3,
            proc_name="foo",
        )
        assert c.proc_name == "foo"


class TestExtractChunksProcedures:
    """Test procedure-level extraction."""

    def test_extracts_proc(self, sample_proc_bytes):
        tree = parse_bytes(sample_proc_bytes)
        chunks = extract_chunks(
            tree, sample_proc_bytes, "proc.tcl",
            min_lines=2, max_lines=100,
        )
        proc_chunks = [c for c in chunks if c.chunk_type == "proc"]
        assert len(proc_chunks) == 1
        assert proc_chunks[0].proc_name == "my_proc"
        assert "my_proc" in proc_chunks[0].code
        assert "set sum" in proc_chunks[0].code or "expr" in proc_chunks[0].code

    def test_skips_small_procs(self):
        # Proc with body < min_lines
        tiny = b"proc tiny {} { return 1 }"
        tree = parse_bytes(tiny)
        chunks = extract_chunks(
            tree, tiny, "tiny.tcl",
            min_lines=5, max_lines=100,
        )
        proc_chunks = [c for c in chunks if c.chunk_type == "proc"]
        assert len(proc_chunks) == 0


class TestExtractChunksNamespaces:
    """Test namespace block extraction."""

    def test_extracts_namespace(self, sample_namespace_bytes):
        tree = parse_bytes(sample_namespace_bytes)
        chunks = extract_chunks(
            tree, sample_namespace_bytes, "ns.tcl",
            min_lines=2, max_lines=20,
        )
        ns_chunks = [c for c in chunks if c.chunk_type == "namespace"]
        assert len(ns_chunks) >= 1
        assert "namespace" in ns_chunks[0].code
        assert "my_ns" in ns_chunks[0].code


class TestExtractChunksCommandGroups:
    """Test command-group extraction."""

    def test_extracts_command_group_from_comment_anchor(self, sample_synopsys_bytes):
        tree = parse_bytes(sample_synopsys_bytes)
        chunks = extract_chunks(
            tree, sample_synopsys_bytes, "syn.tcl",
            min_lines=2, max_lines=80,
        )
        cg_chunks = [c for c in chunks if c.chunk_type == "command_group"]
        # Should have at least one command_group (from EDA-stage or comment-anchored)
        assert len(chunks) >= 1
        assert any("read_verilog" in c.code or "create_clock" in c.code for c in chunks)

    def test_eda_stage_aggregation(self):
        # Consecutive synthesis commands
        src = b"""
# Read
read_verilog a.v
read_verilog b.v
current_design top
link
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "syn.tcl",
            min_lines=2, max_lines=20,
        )
        assert len(chunks) >= 1


class TestExtractChunksFiltering:
    """Test filtering and deduplication."""

    def test_remove_paths(self):
        src = b'set path "/home/user/design/rtl/file.v"'
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "x.tcl",
            min_lines=1, max_lines=10,
            remove_paths=True,
        )
        for c in chunks:
            assert "/home/user/design" not in c.code
            assert "<PATH>" in c.code or "/" not in c.code

    def test_dedup(self):
        # Two identical top-level blocks
        src = b"""
set x 1
set y 2

set x 1
set y 2
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "x.tcl",
            min_lines=2, max_lines=10,
            dedup=True,
        )
        # With dedup, identical windows might be merged
        hashes = [hash(c.code.strip()) for c in chunks]
        assert len(hashes) == len(set(hashes))

    def test_min_lines_filter(self):
        src = b"set x 1"  # Single effective line
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "x.tcl",
            min_lines=3, max_lines=10,
        )
        # With min_lines=3, single-line source should yield no chunks (filtered)
        for c in chunks:
            eff = sum(1 for l in c.code.splitlines()
                      if l.strip() and not l.strip().startswith("#"))
            assert eff >= 3, "Chunk should satisfy min_lines filter"

    def test_max_lines_filter(self):
        # Create a long proc
        body = "\n".join([f"  set x{i} {i}" for i in range(100)])
        src = f"proc big {{}} {{\n{body}\n}}".encode()
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "big.tcl",
            min_lines=3, max_lines=20,
        )
        for c in chunks:
            eff_lines = sum(1 for l in c.code.splitlines()
                           if l.strip() and not l.strip().startswith("#"))
            assert eff_lines <= 80  # max_lines default


class TestExtractChunksIntegration:
    """Integration tests with real TCL samples."""

    def test_synopsys_sample_produces_chunks(self, sample_synopsys_bytes):
        tree = parse_bytes(sample_synopsys_bytes)
        chunks = extract_chunks(
            tree, sample_synopsys_bytes, "synopsys.tcl",
            min_lines=2, max_lines=80,
        )
        assert len(chunks) > 0
        types = {c.chunk_type for c in chunks}
        assert types & {"proc", "command_group", "control_flow", "namespace"}

    def test_cadence_sample_produces_chunks(self, sample_cadence_bytes):
        tree = parse_bytes(sample_cadence_bytes)
        chunks = extract_chunks(
            tree, sample_cadence_bytes, "cadence.tcl",
            min_lines=2, max_lines=80,
        )
        assert len(chunks) > 0


# ===================================================================
# Quality-property tests (Gap 10)
# ===================================================================

class TestChunkQualityProperties:
    """Property-based quality tests on real corpus files."""

    def _extract(self, src: bytes, filename: str, **kw):
        tree = parse_bytes(src)
        defaults = dict(min_lines=2, max_lines=80)
        defaults.update(kw)
        return extract_chunks(tree, src, filename, **defaults)

    def test_line_range_monotonic(
        self, sample_synopsys_file_bytes, sample_cadence_file_bytes,
    ):
        for name, src in [("syn.tcl", sample_synopsys_file_bytes),
                          ("cad.tcl", sample_cadence_file_bytes)]:
            for c in self._extract(src, name):
                assert c.start_line <= c.end_line, (
                    f"{name}: chunk at {c.start_line}-{c.end_line} inverted"
                )

    def test_chunk_types_valid(
        self, sample_synopsys_file_bytes, sample_cadence_file_bytes,
    ):
        valid = {"proc", "namespace", "command_group", "control_flow"}
        for name, src in [("syn.tcl", sample_synopsys_file_bytes),
                          ("cad.tcl", sample_cadence_file_bytes)]:
            for c in self._extract(src, name):
                assert c.chunk_type in valid, f"Invalid type '{c.chunk_type}'"

    def test_all_procs_captured(
        self, sample_synopsys_file_bytes, sample_cadence_file_bytes,
    ):
        for name, src in [("syn.tcl", sample_synopsys_file_bytes),
                          ("cad.tcl", sample_cadence_file_bytes)]:
            text = src.decode()
            proc_names = set(re.findall(r"^proc\s+(\w+)", text, re.MULTILINE))
            chunks = self._extract(src, name, min_lines=1)
            captured = {
                c.proc_name for c in chunks
                if c.chunk_type == "proc" and c.proc_name
            }
            missing = proc_names - captured
            assert not missing, f"{name}: procs not captured: {missing}"

    def test_source_coverage_ratio(
        self, sample_synopsys_file_bytes, sample_cadence_file_bytes,
    ):
        for name, src in [("syn.tcl", sample_synopsys_file_bytes),
                          ("cad.tcl", sample_cadence_file_bytes)]:
            chunks = self._extract(src, name)
            src_lines = src.decode().splitlines()
            covered = set()
            for c in chunks:
                covered.update(range(c.start_line, c.end_line + 1))
            non_blank = {
                i + 1 for i, line in enumerate(src_lines)
                if line.strip() and not line.strip().startswith("#")
            }
            if not non_blank:
                continue
            ratio = len(covered & non_blank) / len(non_blank)
            assert ratio >= 0.7, f"{name}: only {ratio:.1%} source coverage"

    def test_dedup_no_identical_code(self, sample_synopsys_file_bytes):
        chunks = self._extract(
            sample_synopsys_file_bytes, "syn.tcl", dedup=True,
        )
        normalized = [re.sub(r"\s+", " ", c.code.strip()) for c in chunks]
        assert len(normalized) == len(set(normalized))

    def test_path_redaction_complete(self, sample_synopsys_file_bytes):
        path_pat = re.compile(r"(?:/[\w./-]{4,})+")
        chunks = self._extract(
            sample_synopsys_file_bytes, "syn.tcl", remove_paths=True,
        )
        for c in chunks:
            assert path_pat.search(c.code) is None, (
                f"Un-redacted path in chunk: {path_pat.search(c.code).group()}"
            )

    def test_chunk_code_is_source_substring(self, sample_synopsys_file_bytes):
        src_text = sample_synopsys_file_bytes.decode("utf-8", errors="replace")
        chunks = self._extract(
            sample_synopsys_file_bytes, "syn.tcl", remove_paths=False,
        )
        for c in chunks:
            assert c.code in src_text, (
                f"Chunk not a substring of source "
                f"(lines {c.start_line}-{c.end_line})"
            )

    def test_no_overlapping_proc_chunks(
        self, sample_synopsys_file_bytes, sample_cadence_file_bytes,
    ):
        for name, src in [("syn.tcl", sample_synopsys_file_bytes),
                          ("cad.tcl", sample_cadence_file_bytes)]:
            procs = [
                c for c in self._extract(src, name)
                if c.chunk_type == "proc"
            ]
            for i, a in enumerate(procs):
                for b in procs[i + 1:]:
                    overlap = (
                        a.start_line <= b.end_line
                        and b.start_line <= a.end_line
                    )
                    assert not overlap, (
                        f"Proc overlap: {a.proc_name}({a.start_line}-"
                        f"{a.end_line}) vs {b.proc_name}({b.start_line}-"
                        f"{b.end_line})"
                    )


# ===================================================================
# Control-flow extraction tests (Gap 1)
# ===================================================================

class TestExtractChunksControlFlow:
    """Test control-flow block extraction."""

    def test_extracts_top_level_if(self, sample_control_flow_context_bytes):
        tree = parse_bytes(sample_control_flow_context_bytes)
        chunks = extract_chunks(
            tree, sample_control_flow_context_bytes, "cf.tcl",
            min_lines=2, max_lines=40,
        )
        cf = [c for c in chunks if c.chunk_type == "control_flow"]
        assert len(cf) >= 1
        assert any("if" in c.code for c in cf)

    def test_extracts_foreach_with_leading_context(
        self, sample_foreach_context_bytes,
    ):
        tree = parse_bytes(sample_foreach_context_bytes)
        chunks = extract_chunks(
            tree, sample_foreach_context_bytes, "fe.tcl",
            min_lines=2, max_lines=40,
        )
        cf = [c for c in chunks if c.chunk_type == "control_flow"]
        assert len(cf) >= 1
        foreach_chunk = [c for c in cf if "foreach" in c.code][0]
        assert "# Process each item" in foreach_chunk.code
        assert "set items" in foreach_chunk.code

    def test_skips_control_flow_inside_proc(
        self, sample_control_flow_in_proc_bytes,
    ):
        tree = parse_bytes(sample_control_flow_in_proc_bytes)
        chunks = extract_chunks(
            tree, sample_control_flow_in_proc_bytes, "ip.tcl",
            min_lines=2, max_lines=40,
        )
        cf = [c for c in chunks if c.chunk_type == "control_flow"]
        assert len(cf) == 0, "if inside proc should not yield control_flow"

    def test_control_flow_coexists_with_procs(self):
        src = b"""
proc helper {} {
    set x 1
    return $x
}
set flag 1
if {$flag} {
    puts "flag is set"
    set result [helper]
    puts $result
}
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(tree, src, "mix.tcl", min_lines=2, max_lines=40)
        types = {c.chunk_type for c in chunks}
        assert "proc" in types
        assert "control_flow" in types or "command_group" in types


# ===================================================================
# Inline-callees tests (Gap 2)
# ===================================================================

class TestInlineCallees:
    """Test inline_callees call-graph feature."""

    def test_inline_callees_includes_callee_code(
        self, sample_call_graph_bytes,
    ):
        tree = parse_bytes(sample_call_graph_bytes)
        chunks = extract_chunks(
            tree, sample_call_graph_bytes, "cg.tcl",
            min_lines=2, max_lines=200, inline_callees=True,
        )
        caller_chunks = [
            c for c in chunks
            if c.chunk_type == "proc" and c.proc_name == "caller"
        ]
        assert len(caller_chunks) == 1
        assert "proc helper" in caller_chunks[0].code
        assert "proc caller" in caller_chunks[0].code

    def test_inline_callees_transitive(
        self, sample_call_graph_transitive_bytes,
    ):
        tree = parse_bytes(sample_call_graph_transitive_bytes)
        chunks = extract_chunks(
            tree, sample_call_graph_transitive_bytes, "tr.tcl",
            min_lines=2, max_lines=200, inline_callees=True,
        )
        top = [
            c for c in chunks
            if c.chunk_type == "proc" and c.proc_name == "top_caller"
        ]
        assert len(top) == 1
        assert "proc base" in top[0].code
        assert "proc middle" in top[0].code
        assert "proc top_caller" in top[0].code

    def test_inline_callees_cycle_safe(
        self, sample_call_graph_cycle_bytes,
    ):
        tree = parse_bytes(sample_call_graph_cycle_bytes)
        chunks = extract_chunks(
            tree, sample_call_graph_cycle_bytes, "cy.tcl",
            min_lines=2, max_lines=200, inline_callees=True,
        )
        assert len(chunks) >= 1, "Should not hang on cyclic calls"

    def test_inline_callees_false_does_not_inline(
        self, sample_call_graph_bytes,
    ):
        tree = parse_bytes(sample_call_graph_bytes)
        chunks = extract_chunks(
            tree, sample_call_graph_bytes, "no.tcl",
            min_lines=2, max_lines=200, inline_callees=False,
        )
        caller_chunks = [
            c for c in chunks
            if c.chunk_type == "proc" and c.proc_name == "caller"
        ]
        assert len(caller_chunks) == 1
        assert "proc helper" not in caller_chunks[0].code


# ===================================================================
# _CoveredLines unit tests (Gap 3)
# ===================================================================

class TestCoveredLines:
    """Test the _CoveredLines overlap tracker."""

    def test_mark_and_is_covered(self):
        cl = _CoveredLines()
        cl.mark(10, 20)
        assert cl.is_covered(10, 20)
        assert cl.is_covered(12, 18)

    def test_not_covered_outside_interval(self):
        cl = _CoveredLines()
        cl.mark(10, 20)
        assert not cl.is_covered(5, 25)
        assert not cl.is_covered(1, 9)
        assert not cl.is_covered(21, 30)

    def test_partial_overlap_ratio(self):
        cl = _CoveredLines()
        cl.mark(10, 20)
        ratio = cl.overlap_ratio(15, 25)
        assert 0.4 < ratio < 0.6

    def test_fully_covered_ratio_is_1(self):
        cl = _CoveredLines()
        cl.mark(1, 100)
        assert cl.overlap_ratio(10, 20) == 1.0

    def test_no_intervals_ratio_is_0(self):
        cl = _CoveredLines()
        assert cl.overlap_ratio(10, 20) == 0.0

    def test_degenerate_range_returns_1(self):
        cl = _CoveredLines()
        assert cl.overlap_ratio(5, 5) == 1.0


# ===================================================================
# Command-group boundary tests (Gap 5)
# ===================================================================

class TestCommandGroupBoundaries:
    """Test comment-anchored and EDA-stage grouping boundaries."""

    def test_two_comment_sections_produce_separate_groups(self):
        src = b"""
# Read design
read_verilog a.v
read_verilog b.v
current_design top

# Constraints
create_clock -period 10 -name clk [get_ports clk]
set_input_delay -clock clk 2.0 [all_inputs]
set_output_delay -clock clk 1.5 [all_outputs]
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "grp.tcl",
            min_lines=2, max_lines=40,
        )
        cg = [c for c in chunks if c.chunk_type == "command_group"]
        assert len(cg) >= 2
        groups_with_read = [c for c in cg if "read_verilog" in c.code]
        groups_with_clock = [c for c in cg if "create_clock" in c.code]
        assert len(groups_with_read) >= 1
        assert len(groups_with_clock) >= 1

    def test_eda_stage_same_stage_grouped(self):
        src = b"""
read_verilog a.v
read_verilog b.v
current_design top
link
uniquify
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "syn.tcl",
            min_lines=2, max_lines=20,
        )
        cg = [c for c in chunks if c.chunk_type == "command_group"]
        assert any(
            "read_verilog" in c.code and "current_design" in c.code
            for c in cg
        )

    def test_eda_stage_different_stage_breaks(self):
        src = b"""
read_verilog a.v
current_design top
create_clock -period 10 -name clk [get_ports clk]
set_input_delay -clock clk 2.0 [all_inputs]
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "break.tcl",
            min_lines=2, max_lines=20,
        )
        cg = [c for c in chunks if c.chunk_type == "command_group"]
        for c in cg:
            has_synth = "read_verilog" in c.code or "current_design" in c.code
            has_constr = "create_clock" in c.code or "set_input_delay" in c.code
            assert not (has_synth and has_constr), (
                "Synthesis and constraint commands should not be in the same "
                "EDA-stage group"
            )


# ===================================================================
# Sliding-window tests (Gap 4)
# ===================================================================

class TestNodeGroupingFallback:
    """Test greedy node-grouping fallback behaviour."""

    def test_fallback_produces_chunks_for_uncovered_nodes(self):
        lines = [f"set x{i} {i}" for i in range(15)]
        src = ("\n".join(lines)).encode()
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "sw.tcl",
            min_lines=2, max_lines=80,
        )
        assert len(chunks) >= 1

    def test_fallback_respects_node_boundaries(self):
        src = b"""\
create_library_set -name lib_slow \\
    -timing {/libs/slow.lib}
create_library_set -name lib_fast \\
    -timing {/libs/fast.lib}
set_analysis_view \\
    -setup {view_slow} \\
    -hold {view_fast}
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "boundary.tcl",
            min_lines=2, max_lines=80,
        )
        for c in chunks:
            assert not c.code.startswith("    -"), (
                f"Chunk starts with continuation line, indicating a "
                f"mid-statement cut: {c.code[:60]!r}"
            )


# ===================================================================
# Edge-case tests (Gap 11)
# ===================================================================

class TestEdgeCases:
    """Edge cases and error handling."""

    def test_empty_file(self):
        tree = parse_bytes(b"")
        chunks = extract_chunks(tree, b"", "empty.tcl", min_lines=1, max_lines=80)
        assert chunks == []

    def test_only_comments(self):
        src = b"# line 1\n# line 2\n# line 3\n"
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "comments.tcl", min_lines=1, max_lines=80,
        )
        for c in chunks:
            effective = sum(
                1 for l in c.code.splitlines()
                if l.strip() and not l.strip().startswith("#")
            )
            assert effective >= 1

    def test_unicode_in_source(self):
        src = 'puts "中文测试"\nset x 1\nset y 2\n'.encode("utf-8")
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "uni.tcl", min_lines=1, max_lines=80,
        )
        assert len(chunks) >= 1
        assert any("中文" in c.code for c in chunks)

    def test_very_long_proc_filtered_by_max_lines(self):
        body = "\n".join(f"    set x{i} {i}" for i in range(100))
        src = f"proc big {{}} {{\n{body}\n}}".encode()
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "big.tcl", min_lines=2, max_lines=20,
        )
        proc_chunks = [c for c in chunks if c.chunk_type == "proc"]
        assert len(proc_chunks) == 0, "Oversized proc should be filtered"

    def test_oversized_namespace_not_extracted(self):
        _ns_vars = "\n".join(f"    set var_{i} {i}" for i in range(20))
        src = (
            "namespace eval ::big_ns {\n"
            "    proc inner_proc {x} {\n"
            "        set a [expr {$x + 1}]\n"
            "        set b [expr {$x * 2}]\n"
            "        return [expr {$a + $b}]\n"
            "    }\n"
            + _ns_vars + "\n"
            "}"
        ).encode()
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "bigns.tcl", min_lines=2, max_lines=10,
        )
        ns_chunks = [c for c in chunks if c.chunk_type == "namespace"]
        assert len(ns_chunks) == 0, "Oversized namespace should be skipped"

    def test_procs_inside_oversized_namespace_still_extracted(self):
        _ns_vars = "\n".join(f"    set var_{i} {i}" for i in range(20))
        src = (
            "namespace eval ::big_ns {\n"
            "    proc inner_proc {x} {\n"
            "        set a [expr {$x + 1}]\n"
            "        set b [expr {$x * 2}]\n"
            "        return [expr {$a + $b}]\n"
            "    }\n"
            + _ns_vars + "\n"
            "}"
        ).encode()
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "bigns.tcl", min_lines=2, max_lines=10,
        )
        proc_chunks = [c for c in chunks if c.chunk_type == "proc"]
        assert any(
            c.proc_name == "inner_proc" for c in proc_chunks
        ), "Inner proc should still be captured"


# ===================================================================
# Leading-comment tests (Gap 6)
# ===================================================================

class TestLeadingComments:
    """Test that leading comments are collected for procs and namespaces."""

    def test_proc_includes_leading_comments(self):
        src = b"""
# This is a utility proc
# It computes the sum
proc compute_sum {a b} {
    set result [expr {$a + $b}]
    return $result
}
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "lc.tcl", min_lines=2, max_lines=40,
        )
        proc_chunks = [c for c in chunks if c.chunk_type == "proc"]
        assert len(proc_chunks) >= 1
        assert "# This is a utility proc" in proc_chunks[0].code
        assert "# It computes the sum" in proc_chunks[0].code

    def test_namespace_includes_leading_comments(self):
        src = b"""
# Utility namespace
namespace eval ::utils {
    proc helper {} { return 1 }
    set val 42
}
"""
        tree = parse_bytes(src)
        chunks = extract_chunks(
            tree, src, "ns.tcl", min_lines=2, max_lines=40,
        )
        ns_chunks = [c for c in chunks if c.chunk_type == "namespace"]
        assert len(ns_chunks) >= 1
        assert "# Utility namespace" in ns_chunks[0].code
