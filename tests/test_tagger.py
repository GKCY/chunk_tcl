"""Tests for tagger module: tag_chunk, tag_chunks, compute_complexity."""

from __future__ import annotations

import pytest

from chunker import Chunk
from tagger import TaggedChunk, compute_complexity, tag_chunk, tag_chunks


class TestComputeComplexity:
    """Test compute_complexity()."""

    def test_returns_int_1_to_10(self):
        code = "set x 1"
        score = compute_complexity(code)
        assert isinstance(score, int)
        assert 1 <= score <= 10

    def test_simple_code_low_complexity(self):
        code = "set x 1\nputs hello"
        score = compute_complexity(code)
        assert score <= 3

    def test_larger_code_higher_complexity(self):
        code = """
proc foo {a b} {
    if {$a > 0} {
        set x [expr {$a + $b}]
        return $x
    }
    return 0
}
"""
        score = compute_complexity(code)
        assert score >= 1
        assert score <= 10


class TestTagChunk:
    """Test tag_chunk()."""

    def test_tagged_has_eda_metadata(self):
        chunk = Chunk(
            code="read_verilog top.v\ncompile_ultra",
            chunk_type="command_group",
            source_file="syn.tcl",
            start_line=1,
            end_line=2,
        )
        tagged = tag_chunk(chunk)
        assert isinstance(tagged, TaggedChunk)
        assert tagged.eda_tool in ("synopsys", "cadence", "general", "unknown")
        assert tagged.eda_stage in (
            "synthesis", "constraint", "timing", "pnr", "utility", "unknown"
        )
        assert 1 <= tagged.complexity <= 10
        assert isinstance(tagged.has_comment, bool)

    def test_tagged_preserves_chunk_data(self):
        chunk = Chunk(
            code="proc foo {} { return 1 }",
            chunk_type="proc",
            source_file="x.tcl",
            start_line=1,
            end_line=1,
            proc_name="foo",
        )
        tagged = tag_chunk(chunk)
        assert tagged.code == chunk.code
        assert tagged.chunk_type == chunk.chunk_type
        assert tagged.source_file == chunk.source_file
        assert tagged.start_line == chunk.start_line
        assert tagged.end_line == chunk.end_line
        assert tagged.proc_name == chunk.proc_name

    def test_synopsys_code_tagged_as_synopsys(self):
        chunk = Chunk(
            code="read_verilog top.v create_clock compile_ultra",
            chunk_type="command_group",
            source_file="dc.tcl",
            start_line=1,
            end_line=3,
        )
        tagged = tag_chunk(chunk)
        assert tagged.eda_tool == "synopsys"
        assert tagged.eda_stage in ("synthesis", "constraint", "timing")

    def test_code_with_comment_has_has_comment_true(self):
        chunk = Chunk(
            code="# This is a comment\nset x 1",
            chunk_type="command_group",
            source_file="x.tcl",
            start_line=1,
            end_line=2,
        )
        tagged = tag_chunk(chunk)
        assert tagged.has_comment is True

    def test_code_without_comment_has_has_comment_false(self):
        chunk = Chunk(
            code="set x 1\nputs hello",
            chunk_type="command_group",
            source_file="x.tcl",
            start_line=1,
            end_line=2,
        )
        tagged = tag_chunk(chunk)
        assert tagged.has_comment is False


class TestTagChunks:
    """Test tag_chunks()."""

    def test_batch_tags_all(self):
        chunks = [
            Chunk("set x 1", "command_group", "a.tcl", 1, 1),
            Chunk("puts hi", "command_group", "a.tcl", 2, 2),
        ]
        tagged = tag_chunks(chunks)
        assert len(tagged) == 2
        assert all(isinstance(t, TaggedChunk) for t in tagged)


class TestTaggedChunkToDict:
    """Test TaggedChunk.to_dict()."""

    def test_to_dict_structure(self):
        chunk = Chunk(
            code="read_verilog top.v",
            chunk_type="command_group",
            source_file="dc.tcl",
            start_line=1,
            end_line=1,
        )
        tagged = tag_chunk(chunk)
        d = tagged.to_dict()
        assert "code" in d
        assert "metadata" in d
        assert d["metadata"]["chunk_type"] == "command_group"
        assert d["metadata"]["eda_tool"] == "synopsys"
        assert d["metadata"]["eda_stage"] in ("synthesis", "unknown")
        assert d["metadata"]["line_range"] == [1, 1]
        assert "complexity" in d["metadata"]
        assert "has_comment" in d["metadata"]


# ===================================================================
# Tagger gap tests (Gap 8)
# ===================================================================

class TestTaggerGaps:
    """Additional tagger coverage."""

    def test_cadence_code_tagged_as_cadence(self):
        chunk = Chunk(
            code="floorPlan -site CoreSite\nplace_opt_design\nroute_design",
            chunk_type="command_group",
            source_file="pnr.tcl",
            start_line=1,
            end_line=3,
        )
        tagged = tag_chunk(chunk)
        assert tagged.eda_tool == "cadence"

    def test_unknown_tool_for_no_eda_commands(self):
        chunk = Chunk(
            code="set x 1\nset y 2\nset z 3",
            chunk_type="command_group",
            source_file="plain.tcl",
            start_line=1,
            end_line=3,
        )
        tagged = tag_chunk(chunk)
        assert tagged.eda_tool in ("general", "unknown")

    def test_shebang_not_counted_as_comment(self):
        chunk = Chunk(
            code="#!/usr/bin/tclsh\nset x 1",
            chunk_type="command_group",
            source_file="sh.tcl",
            start_line=1,
            end_line=2,
        )
        tagged = tag_chunk(chunk)
        assert tagged.has_comment is False

    def test_complexity_scales_with_nesting_depth(self):
        simple = "set x 1"
        nested = """
proc foo {a} {
    if {$a > 0} {
        foreach item [list 1 2 3] {
            if {$item > 1} {
                puts $item
            }
        }
    }
    return 0
}
"""
        score_simple = compute_complexity(simple)
        score_nested = compute_complexity(nested)
        assert score_nested > score_simple

    def test_complexity_max_capped_at_10(self):
        lines = [f"    set x{i} [expr {{$x{i-1} + {i}}}]" for i in range(1, 60)]
        code = "proc huge {} {\n    set x0 0\n" + "\n".join(lines) + "\n}"
        score = compute_complexity(code)
        assert score == 10
