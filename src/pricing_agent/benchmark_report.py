"""Shared, attributable result envelope for offline benchmark diagnostics."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _mapping(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, dict) else {}


def result_envelope(
    *,
    benchmark: str,
    metrics: Mapping[str, Any],
    cases_path: Path,
    manifest_path: Path | None,
    model: str,
    model_revision: str,
    mode: str,
    native_metrics_computed: bool,
    retrieval_depth: int | None = None,
    corpus_revision: str | None = None,
    corpus_sha256: str | None = None,
) -> dict[str, Any]:
    manifest: dict[str, Any] = {}
    manifest_sha256: str | None = None
    if manifest_path is not None:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"{manifest_path}: manifest must be a JSON object")
        manifest = raw
        manifest_sha256 = file_sha256(manifest_path)
    selection = _mapping(manifest.get("selection"))
    source = _mapping(manifest.get("source"))
    corpus = _mapping(manifest.get("fixed_corpus"))
    source_revision = manifest.get("source_revision", source.get("revision"))
    source_sha256 = manifest.get(
        "source_sha256", manifest.get("local_export_sha256", source.get("local_sha256"))
    )
    return {
        "schema_version": 1,
        "benchmark": benchmark,
        "case_count": metrics.get("case_count"),
        "provenance": {
            "source_revision": source_revision,
            "source_sha256": source_sha256 or file_sha256(cases_path),
            "corpus_revision": corpus_revision or corpus.get("revision"),
            "corpus_sha256": corpus_sha256 or corpus.get("sha256") or corpus.get("local_sha256"),
            "manifest_sha256": manifest_sha256,
            "subset_seed": selection.get("seed"),
        },
        "run_config": {
            "retrieval_depth": retrieval_depth,
            "model": model,
            "model_revision": model_revision,
        },
        "score_scope": {
            "official_computed": False,
            "native_metrics_computed": native_metrics_computed,
            "mode": mode,
            "value_scale": "0..1",
        },
        "metrics": dict(metrics),
    }
