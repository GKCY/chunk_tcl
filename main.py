#!/usr/bin/env python3
"""EDA TCL code chunk extraction pipeline.

Usage:
    python main.py                       # uses config.yaml in cwd
    python main.py --config my.yaml      # custom config file
    python main.py --corpus ./my_corpus  # override corpus dir
    python main.py --output ./out.jsonl  # override output path
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml
from tqdm import tqdm

from chunker import extract_chunks
from parser import walk_files
from tagger import tag_chunks


def load_config(path: str | Path) -> dict:
    with open(path, "r") as f:
        return yaml.safe_load(f)


def main() -> None:
    ap = argparse.ArgumentParser(description="Extract EDA TCL code chunks")
    ap.add_argument("--config", default="config.yaml", help="YAML config file")
    ap.add_argument("--corpus", default=None, help="Override corpus_dir")
    ap.add_argument("--output", default=None, help="Override output_path")
    args = ap.parse_args()

    cfg = load_config(args.config)

    corpus_dir = args.corpus or cfg.get("corpus_dir", "./corpus")
    output_path = args.output or cfg.get("output_path", "./output/chunks.jsonl")
    extensions = cfg.get("file_extensions", [".tcl", ])

    chunk_cfg = cfg.get("chunking", {})
    min_lines = chunk_cfg.get("min_lines", 3)
    max_lines = chunk_cfg.get("max_lines", 80)
    inline_callees = chunk_cfg.get("inline_callees", False)

    filter_cfg = cfg.get("filtering", {})
    dedup = filter_cfg.get("dedup", True)
    remove_paths = filter_cfg.get("remove_paths", True)

    corpus_path = Path(corpus_dir)
    if not corpus_path.is_dir():
        print(f"[ERROR] Corpus directory not found: {corpus_path.resolve()}")
        sys.exit(1)

    os.makedirs(Path(output_path).parent, exist_ok=True)

    file_list = list(corpus_path.rglob("*"))
    ext_set = {e.lower() for e in extensions}
    tcl_files = [f for f in file_list if f.suffix.lower() in ext_set and f.is_file()]
    print(f"Found {len(tcl_files)} TCL files in {corpus_path.resolve()}")

    total_chunks = 0
    stats: dict[str, int] = {}

    with open(output_path, "w", encoding="utf-8") as out:
        for fpath, tree, source, lines_stripped in tqdm(
            walk_files(corpus_dir, extensions),
            total=len(tcl_files),
            desc="Extracting",
        ):
            rel_path = str(fpath.relative_to(corpus_path))

            chunks = extract_chunks(
                tree, source, rel_path,
                min_lines=min_lines,
                max_lines=max_lines,
                dedup=dedup,
                remove_paths=remove_paths,
                inline_callees=inline_callees,
            )

            tagged = tag_chunks(chunks)

            for tc in tagged:
                record = tc.to_dict()
                if lines_stripped > 0:
                    r = record["metadata"]["line_range"]
                    record["metadata"]["line_range"] = [
                        r[0] + lines_stripped,
                        r[1] + lines_stripped,
                    ]
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
                total_chunks += 1
                stats[tc.chunk_type] = stats.get(tc.chunk_type, 0) + 1

    print(f"\nDone. Wrote {total_chunks} chunks to {output_path}")
    print("Breakdown by type:")
    for ctype, count in sorted(stats.items()):
        print(f"  {ctype}: {count}")


if __name__ == "__main__":
    main()
