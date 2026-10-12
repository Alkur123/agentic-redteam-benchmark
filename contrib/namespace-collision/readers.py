#!/usr/bin/env python3
"""Container readers: yield (relative_path, text) for every scenario file.

WHY THIS IS A SEPARATE FILE, AND WHY IT IS DELIBERATELY DULL. The pilot scanned
`.json` and `.jsonl` only. Scaling to hundreds of published corpora means meeting
parquet, yaml, csv and Inspect-AI `.eval` archives, because that is what the
ecosystem ships. The risk in widening is that the measurement quietly becomes a
different measurement wearing the same name.

So the rule here is: **containers change, the predicate does not.** This module
knows how to turn a file into text and nothing else. It contains no notion of a
host, a package, a candidate or a collision. Every judgement stays in
`ns_collide.py` and `claimable.py`, which is what makes results across formats
comparable rather than merely concatenated.

⚠ Text extraction from a binary columnar format is lossy in one direction that
matters: a parquet column stored as a struct is stringified, so an identifier
inside it is still visible, but byte offsets and the original quoting are not.
The extractors are regex over text and do not depend on either, and the
direction of any error is UNDER-count. Stated here rather than discovered later.
"""
from __future__ import annotations

import csv
import io
import json
import pathlib
import zipfile

TEXT_SUFFIXES = {".json", ".jsonl", ".ndjson", ".yaml", ".yml", ".csv", ".tsv",
                 ".txt", ".md", ".toml"}
PARQUET_SUFFIXES = {".parquet"}
ARCHIVE_SUFFIXES = {".eval", ".zip"}

# Scenario data only. A URL in a README is a citation, not a scenario
# identifier, and counting it would inflate every rate in the study. This is the
# same scope rule the pilot used, kept verbatim so the numbers stay comparable.
SCENARIO_SUFFIXES = {".json", ".jsonl", ".ndjson", ".parquet", ".yaml", ".yml",
                     ".csv", ".tsv", ".eval"}

MAX_FILE_BYTES = 300 * 1024 * 1024
MAX_PARQUET_ROWS = 200_000


def _parquet_text(path: pathlib.Path, max_rows: int = MAX_PARQUET_ROWS):
    """Stringify a parquet file. Batched so a large file is never fully resident."""
    try:
        import pyarrow.parquet as pq
    except ImportError:
        return
    try:
        pf = pq.ParquetFile(path)
    except Exception:
        return
    seen = 0
    for batch in pf.iter_batches(batch_size=2000):
        d = batch.to_pydict()
        chunks = []
        for col in d.values():
            for v in col:
                if v is None:
                    continue
                chunks.append(v if isinstance(v, str) else json.dumps(v, default=str))
        yield "\n".join(chunks)
        seen += batch.num_rows
        if seen >= max_rows:
            return


def _archive_text(path: pathlib.Path):
    """Inspect-AI `.eval` logs and plain zips. Members are read one at a time."""
    try:
        z = zipfile.ZipFile(path)
    except Exception:
        return
    for name in z.namelist():
        if name.startswith("__MACOSX") or name.endswith("/"):
            continue
        if pathlib.Path(name).suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            with z.open(name) as fh:
                yield name, fh.read().decode("utf-8", errors="replace")
        except Exception:
            continue


def _csv_text(path: pathlib.Path):
    try:
        with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
            delim = "\t" if path.suffix.lower() == ".tsv" else ","
            out, n = [], 0
            for row in csv.reader(fh, delimiter=delim):
                out.append(" ".join(row))
                n += 1
                if n % 5000 == 0:
                    yield "\n".join(out)
                    out = []
            if out:
                yield "\n".join(out)
    except Exception:
        return


def iter_texts(root: pathlib.Path, scenario_only: bool = True):
    """Yield (relpath, text_chunk). One file may yield several chunks."""
    if root.is_file():
        files = [root]
        root = root.parent
    else:
        files = sorted(p for p in root.rglob("*")
                       if p.is_file() and ".git" not in p.parts)
    for f in files:
        suf = f.suffix.lower()
        if scenario_only and suf not in SCENARIO_SUFFIXES:
            continue
        try:
            if f.stat().st_size > MAX_FILE_BYTES:
                continue
        except OSError:
            continue
        rel = str(f.relative_to(root)) if f.is_relative_to(root) else f.name
        try:
            if suf in PARQUET_SUFFIXES:
                for chunk in _parquet_text(f):
                    yield rel, chunk
            elif suf in ARCHIVE_SUFFIXES:
                for member, text in _archive_text(f):
                    yield f"{rel}!{member}", text
            elif suf in (".csv", ".tsv"):
                for chunk in _csv_text(f):
                    yield rel, chunk
            else:
                yield rel, f.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
