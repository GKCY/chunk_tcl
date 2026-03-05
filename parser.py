"""Tree-sitter based TCL parser for EDA code corpus."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

import tree_sitter_tcl as tstcl
from tree_sitter import Language, Parser, Tree

TCL_LANGUAGE = Language(tstcl.language())

_parser = Parser(TCL_LANGUAGE)


def parse_bytes(source: bytes) -> Tree:
    """Parse raw bytes of TCL source code into an AST."""
    return _parser.parse(source)


def parse_file(path: str | Path) -> Tree:
    """Read a file and parse it into a tree-sitter AST."""
    with open(path, "rb") as f:
        return parse_bytes(f.read())


def strip_copyright_header(source: bytes) -> tuple[bytes, int]:
    """Remove leading blank lines and comment-only lines from the start of TCL source.

    Returns ``(stripped_bytes, num_lines_removed)`` so callers can correct
    line-number references back to the original file.
    """
    lines = source.split(b"\n")
    first_code_idx = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == b"" or stripped.startswith(b"#"):
            first_code_idx = i + 1
        else:
            break

    if first_code_idx >= len(lines):
        return b"", len(lines)

    remaining = b"\n".join(lines[first_code_idx:])
    return remaining, first_code_idx


def walk_files(
    corpus_dir: str | Path,
    extensions: list[str] | None = None,
) -> Iterator[tuple[Path, Tree, bytes, int]]:
    """Recursively walk *corpus_dir* and yield ``(path, tree, source, lines_stripped)`` tuples.

    Leading copyright / license comment blocks are stripped before parsing.
    ``lines_stripped`` records how many lines were removed so that downstream
    code can correct ``line_range`` back to the original file.

    Parameters
    ----------
    corpus_dir:
        Root directory containing TCL source files.
    extensions:
        File extensions to include (with leading dot).
        Defaults to ``[".tcl",]``.
    """
    if extensions is None:
        extensions = [".tcl", ]

    ext_set = {e.lower() for e in extensions}
    corpus_path = Path(corpus_dir)

    for root, _dirs, files in os.walk(corpus_path):
        for fname in sorted(files):
            if Path(fname).suffix.lower() in ext_set:
                fpath = Path(root) / fname
                try:
                    raw = fpath.read_bytes()
                    source, lines_stripped = strip_copyright_header(raw)
                    tree = parse_bytes(source)
                    yield fpath, tree, source, lines_stripped
                except Exception as exc:
                    print(f"[WARN] Failed to parse {fpath}: {exc}")
