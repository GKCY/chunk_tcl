"""EDA domain metadata tagger for extracted TCL chunks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from chunker import Chunk
from eda_keywords import classify_stage, classify_tool
from parser import TCL_LANGUAGE, parse_bytes

from tree_sitter import Node


@dataclass
class TaggedChunk:
    code: str
    chunk_type: str
    source_file: str
    start_line: int
    end_line: int
    proc_name: str | None

    eda_tool: str
    eda_stage: str
    complexity: int
    has_comment: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "metadata": {
                "chunk_type": self.chunk_type,
                "proc_name": self.proc_name,
                "eda_tool": self.eda_tool,
                "eda_stage": self.eda_stage,
                "complexity": self.complexity,
                "has_comment": self.has_comment,
                "source_file": self.source_file,
                "line_range": [self.start_line, self.end_line],
            },
        }


# ---------------------------------------------------------------------------
# Complexity scoring
# ---------------------------------------------------------------------------

def _count_nodes(node: Node) -> int:
    count = 1
    for child in node.children:
        count += _count_nodes(child)
    return count


def _max_depth(node: Node) -> int:
    if not node.children:
        return 1
    return 1 + max(_max_depth(c) for c in node.children)


def compute_complexity(code: str) -> int:
    """Simple complexity score = ceil(node_count / 20) + depth_penalty.

    Returns an integer between 1 and 10.
    """
    tree = parse_bytes(code.encode("utf-8"))
    root = tree.root_node
    node_count = _count_nodes(root)
    depth = _max_depth(root)

    score = (node_count // 20) + max(0, depth - 3)
    return max(1, min(10, score))


# ---------------------------------------------------------------------------
# Comment detection
# ---------------------------------------------------------------------------

def _has_comment(code: str) -> bool:
    for line in code.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") and not stripped.startswith("#!"):
            return True
    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def tag_chunk(chunk: Chunk) -> TaggedChunk:
    """Annotate a raw Chunk with EDA domain metadata."""
    return TaggedChunk(
        code=chunk.code,
        chunk_type=chunk.chunk_type,
        source_file=chunk.source_file,
        start_line=chunk.start_line,
        end_line=chunk.end_line,
        proc_name=chunk.proc_name,
        eda_tool=classify_tool(chunk.code),
        eda_stage=classify_stage(chunk.code),
        complexity=compute_complexity(chunk.code),
        has_comment=_has_comment(chunk.code),
    )


def tag_chunks(chunks: list[Chunk]) -> list[TaggedChunk]:
    """Tag a batch of chunks."""
    return [tag_chunk(c) for c in chunks]
