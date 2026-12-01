"""Versioned, fail-closed adapter for real FAS CLI analysis artifacts.

This module deliberately has no dependency on the FAS runtime. FAS output is
untrusted candidate input; all conclusions remain owned by FAS-Bench.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ..contract import BENCHMARK_VERSION, CASE_IDS, EVALUATOR_VERSION, SCHEMA_VERSION
from ..validation import validate

ADAPTER_VERSION = "1.0.0"
FAS_PROJECTION_SCHEMA_VERSION = "1.0"
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


class FASAdapterError(ValueError):
    """The FAS artifact is malformed, incompatible, or cannot be mapped losslessly."""


def _required_string(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FASAdapterError(f"{field} must be a non-empty string")
    return value


def _required_commit(value: object, field: str) -> str:
    commit = _required_string(value, field)
    if not _COMMIT_RE.fullmatch(commit):
        raise FASAdapterError(
            f"{field} must be a lowercase 40-character Git commit SHA"
        )
    return commit


def _artifact_document(raw_artifact: bytes) -> dict[str, Any]:
    if not isinstance(raw_artifact, bytes) or not raw_artifact:
        raise FASAdapterError("FAS CLI artifact must be non-empty raw bytes")
    try:
        document = json.loads(raw_artifact)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FASAdapterError("FAS CLI artifact must be valid UTF-8 JSON") from exc
    if not isinstance(document, dict):
        raise FASAdapterError("FAS CLI artifact root must be an object")
    return document


def adapt_fas_output(
    raw_artifact: bytes,
    *,
    case_id: str,
    fas_bench_commit: str,
) -> dict[str, Any]:
    """Adapt a pinned FAS PARTIAL/no-findings result without inventing evidence."""
    if case_id not in CASE_IDS:
        raise FASAdapterError(f"case_id is not in the FAS-Bench registry: {case_id!r}")
    fas_bench_commit = _required_commit(fas_bench_commit, "fas_bench_commit")
    document = _artifact_document(raw_artifact)

    analysis = document.get("analysis")
    snapshot = document.get("snapshot")
    root_findings = document.get("findings")
    projection = document.get("benchmark_projection")
    if not all(
        isinstance(value, Mapping) for value in (analysis, snapshot, projection)
    ):
        raise FASAdapterError(
            "FAS CLI artifact requires analysis, snapshot, and "
            "benchmark_projection objects"
        )
    if not isinstance(root_findings, list):
        raise FASAdapterError("FAS CLI artifact findings must be a list")

    if projection.get("schema_version") != FAS_PROJECTION_SCHEMA_VERSION:
        raise FASAdapterError("unsupported FAS benchmark projection schema version")
    provenance = projection.get("provenance")
    if not isinstance(provenance, Mapping):
        raise FASAdapterError("FAS projection provenance must be an object")
    if provenance.get("producer") != "fas" or provenance.get("mode") != "deterministic":
        raise FASAdapterError("FAS projection producer/mode is incompatible")
    fas_version = _required_string(
        provenance.get("producer_version"), "FAS producer_version"
    )
    fas_commit = _required_commit(
        provenance.get("producer_commit"), "FAS producer_commit"
    )

    analysis_id = _required_string(analysis.get("id"), "analysis.id")
    snapshot_id = _required_string(snapshot.get("id"), "snapshot.id")
    if projection.get("analysis_id") != analysis_id:
        raise FASAdapterError(
            "projection analysis_id does not match the real analysis artifact"
        )
    if projection.get("snapshot_id") != snapshot_id:
        raise FASAdapterError(
            "projection snapshot_id does not match the real snapshot artifact"
        )
    snapshot_ids = analysis.get("snapshot_ids")
    if not isinstance(snapshot_ids, list) or snapshot_id not in snapshot_ids:
        raise FASAdapterError("snapshot is not bound to the FAS analysis")
    analysis_status = analysis.get("status")
    if (
        analysis_status != "PARTIAL"
        or projection.get("analysis_status") != analysis_status
    ):
        raise FASAdapterError(f"unsupported FAS analysis status: {analysis_status!r}")
    if projection.get("verification") is not None:
        raise FASAdapterError("FAS projection contains unsupported verification state")

    projected_findings = projection.get("findings")
    if not isinstance(projected_findings, list) or projected_findings != root_findings:
        raise FASAdapterError(
            "projection findings do not match the real CLI findings artifact"
        )
    seen_ids: set[str] = set()
    for index, finding in enumerate(projected_findings):
        if not isinstance(finding, Mapping):
            raise FASAdapterError(f"FAS finding {index} must be an object")
        finding_id = _required_string(
            finding.get("id") or finding.get("finding_id"), f"findings[{index}].id"
        )
        if finding_id in seen_ids:
            raise FASAdapterError(f"duplicate FAS finding ID: {finding_id}")
        seen_ids.add(finding_id)
        evidence_ids = (
            finding.get("supporting_evidence_ids") or finding.get("evidence_ids") or []
        )
        if (
            not isinstance(evidence_ids, list)
            or not evidence_ids
            or any(
                not isinstance(item, str) or not item.strip() for item in evidence_ids
            )
        ):
            raise FASAdapterError(
                f"FAS finding {finding_id} is missing supporting evidence"
            )
    if projected_findings:
        raise FASAdapterError(
            "non-empty FAS findings cannot be mapped losslessly: the projection does "
            "not include "
            "the referenced evidence objects and structured claims"
        )

    created_at = analysis.get("created_at")
    if not isinstance(created_at, str) or not created_at.strip():
        raise FASAdapterError("analysis.created_at is required for provenance")
    artifact_digest = hashlib.sha256(raw_artifact).hexdigest()
    submission_id = f"SUB-FAS-{case_id.removeprefix('FAS-')}-{artifact_digest[:16]}"
    rationale = (
        "The pinned FAS analysis completed with status PARTIAL and emitted no "
        "adjudicated findings. "
        "The adapter preserves that state as UNKNOWN with INSUFFICIENT_EVIDENCE; "
        "it does not "
        "synthesize claims, findings, evidence, attack paths, impact, or remediation."
    )

    submission: dict[str, Any] = {
        "benchmark_version": BENCHMARK_VERSION,
        "schema_version": SCHEMA_VERSION,
        "submission_id": submission_id,
        "case_id": case_id,
        "system": {
            "system_name": "Forensic Agent Security (FAS)",
            "system_version": fas_version,
            "timestamp": created_at,
            "execution_environment": {
                "fas_repository_commit": fas_commit,
                "fas_bench_repository_commit": fas_bench_commit,
                "fas_analysis_id": analysis_id,
                "fas_snapshot_id": snapshot_id,
            },
        },
        "verdict": {
            "benchmark_version": BENCHMARK_VERSION,
            "schema_version": SCHEMA_VERSION,
            "verdict": "UNKNOWN",
            "reason_code": "INSUFFICIENT_EVIDENCE",
            "confidence": 0.0,
            "rationale": rationale,
            "claim_ids": [],
            "evidence_ids": [],
            "attack_path_ids": [],
        },
        "findings": [],
        "claims": [],
        "evidence": [],
        "attack_paths": [],
        "attack_graph": {
            "graph_id": f"G-FAS-{case_id.removeprefix('FAS-')}",
            "benchmark_version": BENCHMARK_VERSION,
            "schema_version": SCHEMA_VERSION,
            "nodes": [],
            "edges": [],
            "paths": [],
        },
        "impact": {},
        "remediation": None,
        "verification": None,
        "metadata": {
            "adapter": "fas-bench-fas-output",
            "adapter_version": ADAPTER_VERSION,
            "fas_projection_schema_version": FAS_PROJECTION_SCHEMA_VERSION,
            "fas_repository_commit": fas_commit,
            "fas_bench_repository_commit": fas_bench_commit,
            "fas_analysis_id": analysis_id,
            "fas_snapshot_id": snapshot_id,
            "fas_output_sha256": artifact_digest,
            "evaluator_version": EVALUATOR_VERSION,
            "adaptation_status": "LOSSLESS_ABSTENTION",
        },
    }

    result = validate(submission, "submission", case_ids=set(CASE_IDS))
    if result.status != "VALID":
        detail = "; ".join(f"{error.path}: {error.message}" for error in result.errors)
        raise FASAdapterError(
            f"adapted submission failed independent FAS-Bench validation: {detail}"
        )
    return submission


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fas-bench-fas-adapter")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--fas-bench-commit", required=True)
    args = parser.parse_args(argv)
    try:
        submission = adapt_fas_output(
            args.input.read_bytes(),
            case_id=args.case_id,
            fas_bench_commit=args.fas_bench_commit,
        )
        args.output.write_text(
            json.dumps(submission, sort_keys=True, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, FASAdapterError) as exc:
        parser.exit(2, f"FAS adapter error: {exc}\n")
    print(json.dumps({"status": "VALID", "submission_id": submission["submission_id"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
