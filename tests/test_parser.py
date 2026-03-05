"""Tests for parser module: parse_bytes, parse_file, walk_files."""

from __future__ import annotations

from pathlib import Path

import pytest

from parser import parse_bytes, parse_file, strip_copyright_header, walk_files
from tree_sitter import Tree


class TestParseBytes:
    """Test parse_bytes()."""

    def test_returns_tree(self, sample_proc_bytes):
        tree = parse_bytes(sample_proc_bytes)
        assert isinstance(tree, Tree)
        assert tree.root_node.type == "source_file"

    def test_empty_input(self):
        tree = parse_bytes(b"")
        assert tree.root_node.type == "source_file"
        assert tree.root_node.child_count == 0

    def test_simple_commands(self):
        tree = parse_bytes(b"set x 1\nputs hello")
        assert tree.root_node.type == "source_file"
        assert tree.root_node.child_count >= 2

    def test_proc_parsed(self, sample_proc_bytes):
        tree = parse_bytes(sample_proc_bytes)
        text = sample_proc_bytes.decode()
        assert "proc" in text
        # AST should have procedure node
        def has_procedure(node):
            if node.type == "procedure":
                return True
            for c in node.children:
                if has_procedure(c):
                    return True
            return False
        assert has_procedure(tree.root_node)


class TestParseFile:
    """Test parse_file()."""

    def test_parses_from_path(self, tmp_corpus_dir):
        path = tmp_corpus_dir / "simple.tcl"
        tree = parse_file(path)
        assert isinstance(tree, Tree)
        assert tree.root_node.type == "source_file"

    def test_parses_string_path(self, tmp_corpus_dir):
        path = str(tmp_corpus_dir / "simple.tcl")
        tree = parse_file(path)
        assert isinstance(tree, Tree)


class TestWalkFiles:
    """Test walk_files()."""

    def test_yields_path_and_tree(self, tmp_corpus_dir):
        results = list(walk_files(tmp_corpus_dir))
        assert len(results) == 3  # simple.tcl, proc.tcl, synopsys.tcl
        for fpath, tree, source, lines_stripped in results:
            assert isinstance(fpath, Path)
            assert tree.root_node.type == "source_file"
            assert fpath.suffix.lower() == ".tcl"
            assert isinstance(source, bytes)
            assert isinstance(lines_stripped, int)

    def test_default_extensions_tcl(self, tmp_corpus_dir):
        results = list(walk_files(tmp_corpus_dir))
        for fpath, *_ in results:
            assert fpath.suffix.lower() == ".tcl"

    def test_custom_extensions(self, tmp_corpus_dir):
        (tmp_corpus_dir / "other.xyz").write_text("foo")
        results = list(walk_files(tmp_corpus_dir, extensions=[".xyz"]))
        assert len(results) == 1
        assert results[0][0].name == "other.xyz"

    def test_extensions_case_insensitive(self, tmp_corpus_dir):
        (tmp_corpus_dir / "upper.TCL").write_text("set x 1")
        results = list(walk_files(tmp_corpus_dir, extensions=[".tcl"]))
        names = [r[0].name for r in results]
        assert "upper.TCL" in names

    def test_walk_files_strips_copyright(self, tmp_corpus_dir):
        (tmp_corpus_dir / "copyright.tcl").write_bytes(
            b"# Copyright 2024 ACME\n# All rights reserved.\n\nset x 1\n"
        )
        results = {r[0].name: r for r in walk_files(tmp_corpus_dir)}
        fpath, tree, source, lines_stripped = results["copyright.tcl"]
        assert lines_stripped == 3
        assert source == b"set x 1\n"


class TestStripCopyrightHeader:
    """Test strip_copyright_header()."""

    def test_strips_comment_block(self):
        raw = b"# Copyright 2024\n# License: MIT\n\nset x 1\nputs hello\n"
        stripped, n = strip_copyright_header(raw)
        assert n == 3
        assert stripped == b"set x 1\nputs hello\n"

    def test_no_header_returns_unchanged(self):
        raw = b"set x 1\nputs hello\n"
        stripped, n = strip_copyright_header(raw)
        assert n == 0
        assert stripped == raw

    def test_blank_lines_only(self):
        raw = b"\n\n\nset x 1\n"
        stripped, n = strip_copyright_header(raw)
        assert n == 3
        assert stripped == b"set x 1\n"

    def test_shebang_plus_copyright(self):
        raw = b"#!/usr/bin/tclsh\n# Copyright 2024\n#\nset x 1\n"
        stripped, n = strip_copyright_header(raw)
        assert n == 3
        assert stripped == b"set x 1\n"

    def test_all_comments_returns_empty(self):
        raw = b"# just a comment\n# another\n"
        stripped, n = strip_copyright_header(raw)
        assert stripped == b""
        assert n == 3  # trailing newline produces an empty line that's also stripped

    def test_empty_input(self):
        stripped, n = strip_copyright_header(b"")
        assert stripped == b""
        assert n == 1

    def test_preserves_inline_comments_after_code(self):
        raw = b"# header\nset x 1  ;# inline comment\nputs $x\n"
        stripped, n = strip_copyright_header(raw)
        assert n == 1
        assert stripped.startswith(b"set x 1")
