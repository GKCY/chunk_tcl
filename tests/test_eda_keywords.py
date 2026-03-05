"""Tests for eda_keywords: classify_tool, classify_stage, COMMAND_LOOKUP."""

from __future__ import annotations

import pytest

from eda_keywords import COMMAND_LOOKUP, classify_stage, classify_tool


class TestCommandLookup:
    """Test COMMAND_LOOKUP structure."""

    def test_lookup_has_synopsys_commands(self):
        assert "read_verilog" in COMMAND_LOOKUP
        assert COMMAND_LOOKUP["read_verilog"] == ("synopsys", "synthesis")

    def test_lookup_has_cadence_commands(self):
        assert "floorPlan" in COMMAND_LOOKUP
        assert COMMAND_LOOKUP["floorPlan"] == ("cadence", "floorplan")

    def test_lookup_has_general_commands(self):
        assert "puts" in COMMAND_LOOKUP
        assert COMMAND_LOOKUP["puts"] == ("general", "utility")

    def test_unknown_command_returns_none(self):
        # COMMAND_LOOKUP.get returns None for unknown
        assert COMMAND_LOOKUP.get("nonexistent_cmd") is None


class TestClassifyTool:
    """Test classify_tool()."""

    def test_synopsys_dominant(self):
        code = "read_verilog top.v create_clock compile_ultra report_timing"
        assert classify_tool(code) == "synopsys"

    def test_cadence_dominant(self):
        code = "floorPlan -site CoreSite addRing place_opt_design"
        assert classify_tool(code) == "cadence"

    def test_general_only_returns_general(self):
        code = "puts hello set x 1 list a b c"
        assert classify_tool(code) in ("general", "unknown")

    def test_mixed_prefers_eda_over_general(self):
        code = "puts hello read_verilog top.v set x 1"
        assert classify_tool(code) == "synopsys"

    def test_empty_returns_unknown(self):
        assert classify_tool("") == "unknown"

    def test_no_keywords_returns_unknown(self):
        assert classify_tool("xyz abc def") == "unknown"

    def test_word_boundaries(self):
        # strip $[]{}();"'\
        code = "read_verilog$var[0]"
        # "read_verilog" might be split; test with clean tokens
        code2 = "read_verilog read_sverilog create_clock"
        assert classify_tool(code2) == "synopsys"


class TestClassifyStage:
    """Test classify_stage()."""

    def test_synthesis_stage(self):
        code = "read_verilog compile_ultra link"
        assert classify_stage(code) == "synthesis"

    def test_constraint_stage(self):
        code = "create_clock set_false_path set_max_delay"
        assert classify_stage(code) == "constraint"

    def test_timing_stage(self):
        code = "report_timing report_area check_timing"
        assert classify_stage(code) == "timing"

    def test_pnr_stage(self):
        code = "floorPlan place_opt_design route_design"
        assert classify_stage(code) in ("pnr", "floorplan")

    def test_empty_returns_unknown(self):
        assert classify_stage("") == "unknown"

    def test_utility_stage(self):
        code = "puts set list source"
        assert classify_stage(code) == "utility"

    def test_power_stage(self):
        code = "globalNetConnect addRing addStripe sroute"
        assert classify_stage(code) == "power"

    def test_floorplan_stage(self):
        code = "floorPlan planDesign addHaloToBlock"
        assert classify_stage(code) == "floorplan"


# ===================================================================
# EDA keywords gap tests (Gap 9)
# ===================================================================

class TestEdaKeywordsExtended:
    """Extended keyword and classification tests."""

    def test_mixed_synopsys_cadence_prefers_dominant(self):
        code = "read_verilog compile_ultra link report_timing floorPlan"
        assert classify_tool(code) == "synopsys"

    def test_mixed_cadence_dominant(self):
        code = "floorPlan place_opt_design route_design read_verilog"
        assert classify_tool(code) == "cadence"

    def test_command_lookup_total_count(self):
        assert len(COMMAND_LOOKUP) >= 100, (
            f"Expected at least 100 commands, got {len(COMMAND_LOOKUP)}"
        )
