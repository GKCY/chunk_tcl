"""Multi-strategy TCL code chunk extractor backed by tree-sitter ASTs.

Strategies (applied in priority order):
    1. Procedure-level extraction  (P0)
    2. Namespace block extraction  (P0)
    3. Control-flow block extraction (P1)
    4. Logical command-group extraction (P1) — comment-anchored, EDA-stage
       aggregation, and sliding-window fallback
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Sequence

from tree_sitter import Node, Tree

from eda_keywords import COMMAND_LOOKUP

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Chunk:
    code: str
    chunk_type: str  # proc | namespace | command_group | control_flow
    source_file: str
    start_line: int
    end_line: int
    proc_name: str | None = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _node_text(node: Node, source: bytes) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def _effective_code_lines(text: str) -> int:
    """Count non-blank, non-comment-only lines."""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            count += 1
    return count


def _content_hash(text: str) -> str:
    normalized = re.sub(r"\s+", " ", text.strip())
    return hashlib.sha256(normalized.encode()).hexdigest()


def _prev_sibling(node: Node) -> Node | None:
    return node.prev_named_sibling


def _collect_leading_comments(node: Node, source: bytes) -> list[Node]:
    """Walk backwards through siblings to collect contiguous comment nodes."""
    comments: list[Node] = []
    cur = _prev_sibling(node)
    while cur is not None and cur.type == "comment":
        comments.append(cur)
        cur = _prev_sibling(cur)
    comments.reverse()
    return comments


def _span_text(nodes: Sequence[Node], source: bytes) -> str:
    if not nodes:
        return ""
    start = nodes[0].start_byte
    end = nodes[-1].end_byte
    return source[start:end].decode("utf-8", errors="replace")


def _is_top_level(node: Node) -> bool:
    """True if the node's parent is the source_file root."""
    return node.parent is not None and node.parent.type == "source_file"


def _get_command_name(node: Node, source: bytes) -> str | None:
    """Extract the leading command name from a ``command`` or built-in node."""
    if node.type == "command":
        name_node = node.child_by_field_name("name")
        if name_node is not None:
            return _node_text(name_node, source).strip()
    if node.type == "set":
        return "set"
    if node.type in ("if", "while", "foreach", "try", "catch", "namespace",
                      "procedure", "global", "expr_cmd", "regexp"):
        return node.type
    return None


def _stage_of_command(cmd_name: str) -> str | None:
    entry = COMMAND_LOOKUP.get(cmd_name)
    return entry[1] if entry else None


# ---------------------------------------------------------------------------
# Covered-line tracker (avoids overlapping chunks)
# ---------------------------------------------------------------------------

class _CoveredLines:
    """Track which source lines are already covered by a higher-priority chunk."""

    def __init__(self) -> None:
        self._intervals: list[tuple[int, int]] = []

    def mark(self, start: int, end: int) -> None:
        self._intervals.append((start, end))

    def is_covered(self, start: int, end: int) -> bool:
        for s, e in self._intervals:
            if start >= s and end <= e:
                return True
        return False

    def overlap_ratio(self, start: int, end: int) -> float:
        if end <= start:
            return 1.0
        covered = 0
        for s, e in self._intervals:
            ov_start = max(s, start)
            ov_end = min(e, end)
            if ov_start < ov_end:
                covered += ov_end - ov_start
        return covered / (end - start)


# ---------------------------------------------------------------------------
# Call-graph helpers (for inline_callees)
# ---------------------------------------------------------------------------

@dataclass
class _ProcInfo:
    """Metadata about a single proc collected during the first pass."""
    name: str
    node: Node
    text: str  # source text including leading comments
    start_line: int
    end_line: int
    body_lines: int


def _build_proc_map(tree: Tree, source: bytes) -> dict[str, _ProcInfo]:
    """First pass: collect every proc definition in the file."""
    procs: dict[str, _ProcInfo] = {}

    def _visit(node: Node) -> None:
        if node.type == "procedure":
            name_node = node.child_by_field_name("name")
            if name_node is None:
                return
            proc_name = _node_text(name_node, source).strip()

            leading = _collect_leading_comments(node, source)
            all_nodes = leading + [node]
            text = _span_text(all_nodes, source)

            body_node = node.child_by_field_name("body")
            body_lines = 0
            if body_node:
                body_lines = _effective_code_lines(_node_text(body_node, source))

            procs[proc_name] = _ProcInfo(
                name=proc_name,
                node=node,
                text=text,
                start_line=all_nodes[0].start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                body_lines=body_lines,
            )
            return
        for child in node.children:
            _visit(child)

    _visit(tree.root_node)
    return procs


def _find_callees(node: Node, source: bytes, known_procs: set[str]) -> set[str]:
    """Recursively scan *node* for command invocations that match *known_procs*."""
    callees: set[str] = set()

    def _scan(n: Node) -> None:
        if n.type == "command":
            name_node = n.child_by_field_name("name")
            if name_node is not None:
                cmd = _node_text(name_node, source).strip()
                if cmd in known_procs:
                    callees.add(cmd)
        for child in n.children:
            _scan(child)

    _scan(node)
    return callees


def _resolve_transitive_callees(
    proc_name: str,
    call_graph: dict[str, set[str]],
) -> list[str]:
    """Return all transitive callees in dependency-first (topological) order.

    Uses DFS with cycle detection.  The returned list does NOT include
    *proc_name* itself.
    """
    resolved: list[str] = []
    visited: set[str] = set()

    def _dfs(name: str) -> None:
        if name in visited:
            return
        visited.add(name)
        for callee in sorted(call_graph.get(name, set())):
            _dfs(callee)
        resolved.append(name)

    for callee in sorted(call_graph.get(proc_name, set())):
        _dfs(callee)

    return resolved  # callee-first order


# ---------------------------------------------------------------------------
# Strategy 1: Procedure extraction
# ---------------------------------------------------------------------------

def _extract_procedures(
    tree: Tree,
    source: bytes,
    source_file: str,
    min_lines: int,
    inline_callees: bool = False,
) -> list[Chunk]:
    proc_map = _build_proc_map(tree, source)
    known_names = set(proc_map.keys())

    # Build file-level call graph
    call_graph: dict[str, set[str]] = {}
    if inline_callees:
        for pname, pinfo in proc_map.items():
            body = pinfo.node.child_by_field_name("body")
            if body is not None:
                callees = _find_callees(body, source, known_names - {pname})
                call_graph[pname] = callees

    chunks: list[Chunk] = []
    for pname, pinfo in proc_map.items():
        if pinfo.body_lines < min_lines:
            continue

        if inline_callees:
            deps = _resolve_transitive_callees(pname, call_graph)
            dep_texts = [
                proc_map[d].text for d in deps
                if d in proc_map and d != pname
            ]
            if dep_texts:
                combined = "\n\n".join(dep_texts + [pinfo.text])
                chunks.append(Chunk(
                    code=combined,
                    chunk_type="proc",
                    source_file=source_file,
                    start_line=pinfo.start_line,
                    end_line=pinfo.end_line,
                    proc_name=pname,
                ))
                continue

        chunks.append(Chunk(
            code=pinfo.text,
            chunk_type="proc",
            source_file=source_file,
            start_line=pinfo.start_line,
            end_line=pinfo.end_line,
            proc_name=pname,
        ))

    return chunks


# ---------------------------------------------------------------------------
# Strategy 2: Namespace block extraction
# ---------------------------------------------------------------------------

def _extract_namespaces(
    tree: Tree,
    source: bytes,
    source_file: str,
    min_lines: int,
    max_lines: int,
) -> list[Chunk]:
    chunks: list[Chunk] = []

    def _visit(node: Node) -> None:
        if node.type == "namespace":
            leading = _collect_leading_comments(node, source)
            all_nodes = leading + [node]
            text = _span_text(all_nodes, source)
            line_count = _effective_code_lines(text)

            if line_count >= min_lines:
                if line_count <= max_lines:
                    chunks.append(Chunk(
                        code=text,
                        chunk_type="namespace",
                        source_file=source_file,
                        start_line=all_nodes[0].start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                    ))
                # For oversized namespaces, inner procs are already captured
                # by strategy 1.  Skip the namespace as a whole.
            return

        for child in node.children:
            _visit(child)

    _visit(tree.root_node)
    return chunks


# ---------------------------------------------------------------------------
# Strategy 3: Control-flow block extraction
# ---------------------------------------------------------------------------

_CONTROL_FLOW_TYPES = {"if", "while", "foreach", "try"}


def _extract_control_flow(
    tree: Tree,
    source: bytes,
    source_file: str,
    min_lines: int,
    covered: _CoveredLines,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    root = tree.root_node

    for node in root.children:
        if node.type not in _CONTROL_FLOW_TYPES:
            continue

        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1

        if covered.overlap_ratio(start_line, end_line) > 0.5:
            continue

        # Collect leading context: comments and variable init (set)
        context_nodes: list[Node] = []
        sib = _prev_sibling(node)
        while sib is not None and sib.type in ("comment", "set"):
            context_nodes.append(sib)
            sib = _prev_sibling(sib)
        context_nodes.reverse()

        all_nodes = context_nodes + [node]
        text = _span_text(all_nodes, source)

        if _effective_code_lines(text) >= min_lines:
            chunks.append(Chunk(
                code=text,
                chunk_type="control_flow",
                source_file=source_file,
                start_line=all_nodes[0].start_point[0] + 1,
                end_line=node.end_point[0] + 1,
            ))

    return chunks


# ---------------------------------------------------------------------------
# Strategy 4: Logical command-group extraction
# ---------------------------------------------------------------------------

def _extract_command_groups(
    tree: Tree,
    source: bytes,
    source_file: str,
    min_lines: int,
    max_lines: int,
    covered: _CoveredLines,
) -> list[Chunk]:
    """Extract groups of top-level commands using three sub-strategies."""
    root = tree.root_node
    # Collect top-level command-like nodes not already covered
    top_nodes: list[Node] = []
    for child in root.children:
        if child.type in ("comment", "command", "set", "global",
                          "expr_cmd", "regexp"):
            sl = child.start_point[0] + 1
            el = child.end_point[0] + 1
            if not covered.is_covered(sl, el):
                top_nodes.append(child)

    if not top_nodes:
        return []

    chunks: list[Chunk] = []
    used_indices: set[int] = set()

    # --- Sub-strategy A: comment-anchored groups ---
    i = 0
    while i < len(top_nodes):
        node = top_nodes[i]
        if node.type == "comment":
            group = [node]
            j = i + 1
            while j < len(top_nodes):
                nxt = top_nodes[j]
                if nxt.type == "comment":
                    break
                gap = nxt.start_point[0] - top_nodes[j - 1].end_point[0]
                if gap > 2:
                    break
                group.append(nxt)
                j += 1
            if len(group) > 1:
                text = _span_text(group, source)
                if min_lines <= _effective_code_lines(text) <= max_lines:
                    chunks.append(Chunk(
                        code=text,
                        chunk_type="command_group",
                        source_file=source_file,
                        start_line=group[0].start_point[0] + 1,
                        end_line=group[-1].end_point[0] + 1,
                    ))
                    for k in range(i, j):
                        used_indices.add(k)
            i = j
        else:
            i += 1

    # --- Sub-strategy B: EDA-stage aggregation ---
    remaining = [
        (idx, n) for idx, n in enumerate(top_nodes)
        if idx not in used_indices and n.type != "comment"
    ]

    i = 0
    while i < len(remaining):
        idx, node = remaining[i]
        cmd_name = _get_command_name(node, source)
        stage = _stage_of_command(cmd_name) if cmd_name else None
        if stage is None:
            i += 1
            continue

        group_indices = [i]
        j = i + 1
        while j < len(remaining):
            nidx, nnode = remaining[j]
            ncmd = _get_command_name(nnode, source)
            nstage = _stage_of_command(ncmd) if ncmd else None
            if nstage != stage:
                break
            gap = nnode.start_point[0] - remaining[j - 1][1].end_point[0]
            if gap > 2:
                break
            group_indices.append(j)
            j += 1

        if len(group_indices) >= 2:
            group_nodes = [remaining[gi][1] for gi in group_indices]
            text = _span_text(group_nodes, source)
            if min_lines <= _effective_code_lines(text) <= max_lines:
                chunks.append(Chunk(
                    code=text,
                    chunk_type="command_group",
                    source_file=source_file,
                    start_line=group_nodes[0].start_point[0] + 1,
                    end_line=group_nodes[-1].end_point[0] + 1,
                ))
                for gi in group_indices:
                    used_indices.add(remaining[gi][0])
            i = j
        else:
            i += 1

    # --- Sub-strategy C: greedy node grouping fallback ---
    still_remaining = [
        n for idx, n in enumerate(top_nodes)
        if idx not in used_indices
    ]
    i = 0
    while i < len(still_remaining):
        group = [still_remaining[i]]
        j = i + 1
        while j < len(still_remaining):
            gap = still_remaining[j].start_point[0] - group[-1].end_point[0]
            if gap > 2:
                break
            candidate = group + [still_remaining[j]]
            text = _span_text(candidate, source)
            if _effective_code_lines(text) > max_lines:
                break
            group.append(still_remaining[j])
            j += 1

        text = _span_text(group, source)
        eff = _effective_code_lines(text)
        sl = group[0].start_point[0] + 1
        el = group[-1].end_point[0] + 1

        if eff >= min_lines and not covered.is_covered(sl, el):
            if covered.overlap_ratio(sl, el) < 0.5:
                chunks.append(Chunk(
                    code=text,
                    chunk_type="command_group",
                    source_file=source_file,
                    start_line=sl,
                    end_line=el,
                ))
        i = j

    return chunks


# ---------------------------------------------------------------------------
# Filtering & deduplication
# ---------------------------------------------------------------------------

_PATH_PATTERN = re.compile(r"(?:/[\w./-]{4,})+")


def _filter_chunks(
    chunks: list[Chunk],
    min_lines: int,
    max_lines: int,
    dedup: bool,
    remove_paths: bool,
) -> list[Chunk]:
    seen: set[str] = set()
    result: list[Chunk] = []

    for c in chunks:
        eff = _effective_code_lines(c.code)
        if eff < min_lines or eff > max_lines:
            continue

        if remove_paths:
            c.code = _PATH_PATTERN.sub("<PATH>", c.code)

        if dedup:
            h = _content_hash(c.code)
            if h in seen:
                continue
            seen.add(h)

        result.append(c)

    return result


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def extract_chunks(
    tree: Tree,
    source: bytes,
    source_file: str,
    *,
    min_lines: int = 3,
    max_lines: int = 80,
    dedup: bool = True,
    remove_paths: bool = True,
    inline_callees: bool = False,
) -> list[Chunk]:
    """Run all extraction strategies on a single parsed file and return chunks."""

    covered = _CoveredLines()

    # P0 — procedures
    proc_chunks = _extract_procedures(
        tree, source, source_file, min_lines,
        inline_callees=inline_callees,
    )
    for c in proc_chunks:
        covered.mark(c.start_line, c.end_line)

    # P0 — namespaces
    ns_chunks = _extract_namespaces(tree, source, source_file, min_lines, max_lines)
    for c in ns_chunks:
        covered.mark(c.start_line, c.end_line)

    # P1 — control flow
    cf_chunks = _extract_control_flow(tree, source, source_file, min_lines, covered)
    for c in cf_chunks:
        covered.mark(c.start_line, c.end_line)

    # P1 — command groups
    cg_chunks = _extract_command_groups(
        tree, source, source_file,
        min_lines, max_lines,
        covered,
    )

    all_chunks = proc_chunks + ns_chunks + cf_chunks + cg_chunks

    return _filter_chunks(all_chunks, min_lines, max_lines, dedup, remove_paths)
