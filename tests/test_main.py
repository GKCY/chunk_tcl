"""Tests for main module: load_config and pipeline integration."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest
import yaml

from main import load_config


class TestLoadConfig:
    """Test load_config()."""

    def test_loads_yaml(self):
        cfg = {
            "corpus_dir": "./corpus",
            "output_path": "./output/chunks.jsonl",
            "chunking": {"min_lines": 3, "max_lines": 80},
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(cfg, f)
            path = f.name
        try:
            loaded = load_config(path)
            assert loaded["corpus_dir"] == "./corpus"
            assert loaded["output_path"] == "./output/chunks.jsonl"
            assert loaded["chunking"]["min_lines"] == 3
        finally:
            Path(path).unlink(missing_ok=True)

    def test_loads_path_object(self):
        cfg = {"corpus_dir": "/tmp/corpus"}
        with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
            yaml.dump(cfg, f)
            path = Path(f.name)
        try:
            loaded = load_config(path)
            assert loaded["corpus_dir"] == "/tmp/corpus"
        finally:
            path.unlink(missing_ok=True)


class TestPipelineIntegration:
    """Integration test: full extract → tag → jsonl flow."""

    def test_full_pipeline(self, tmp_corpus_dir):
        """Run extract_chunks + tag_chunks on temp corpus and verify output format."""
        from chunker import extract_chunks
        from parser import walk_files
        from tagger import tag_chunks

        chunks_all = []
        for fpath, tree in walk_files(tmp_corpus_dir):
            source = fpath.read_bytes()
            rel = str(fpath.relative_to(tmp_corpus_dir))
            chunks = extract_chunks(
                tree, source, rel,
                min_lines=1, max_lines=80,
            )
            tagged = tag_chunks(chunks)
            chunks_all.extend(tagged)

        assert len(chunks_all) > 0

        for tc in chunks_all:
            d = tc.to_dict()
            assert "code" in d
            assert "metadata" in d
            meta = d["metadata"]
            assert "chunk_type" in meta
            assert "eda_tool" in meta
            assert "eda_stage" in meta
            assert "line_range" in meta
            # JSON-serializable
            json_str = json.dumps(d, ensure_ascii=False)
            assert isinstance(json_str, str)


# ===================================================================
# End-to-end JSONL validation (Gap 12)
# ===================================================================

class TestJsonlOutput:
    """Verify JSONL output format and metadata completeness."""

    EXPECTED_META_KEYS = {
        "chunk_type", "proc_name", "eda_tool", "eda_stage",
        "complexity", "has_comment", "source_file", "line_range",
    }

    def test_output_jsonl_records_valid(self, tmp_corpus_dir):
        from chunker import extract_chunks
        from parser import walk_files
        from tagger import tag_chunks

        records = []
        for fpath, tree in walk_files(tmp_corpus_dir):
            source = fpath.read_bytes()
            rel = str(fpath.relative_to(tmp_corpus_dir))
            chunks = extract_chunks(tree, source, rel, min_lines=1, max_lines=80)
            for tc in tag_chunks(chunks):
                record = tc.to_dict()
                json_str = json.dumps(record, ensure_ascii=False)
                parsed = json.loads(json_str)
                records.append(parsed)

        assert len(records) > 0
        for r in records:
            assert "code" in r and isinstance(r["code"], str)
            assert "metadata" in r and isinstance(r["metadata"], dict)

    def test_output_metadata_fields_complete(self, tmp_corpus_dir):
        from chunker import extract_chunks
        from parser import walk_files
        from tagger import tag_chunks

        for fpath, tree in walk_files(tmp_corpus_dir):
            source = fpath.read_bytes()
            rel = str(fpath.relative_to(tmp_corpus_dir))
            chunks = extract_chunks(tree, source, rel, min_lines=1, max_lines=80)
            for tc in tag_chunks(chunks):
                d = tc.to_dict()
                meta = d["metadata"]
                missing = self.EXPECTED_META_KEYS - set(meta.keys())
                assert not missing, f"Missing metadata keys: {missing}"
                assert isinstance(meta["line_range"], list)
                assert len(meta["line_range"]) == 2
                assert isinstance(meta["complexity"], int)
                assert isinstance(meta["has_comment"], bool)
