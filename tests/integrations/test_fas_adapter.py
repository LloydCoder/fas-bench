import hashlib
import json
from pathlib import Path

import pytest

from fas_bench.integrations.fas_adapter import FASAdapterError, adapt_fas_output
from fas_bench.validation import validate


FAS_COMMIT = "a" * 40
FAS_BENCH_COMMIT = "b" * 40


def _artifact(
    *,
    status="PARTIAL",
    schema_version="1.0",
    producer_commit=FAS_COMMIT,
    findings=None,
    snapshot_id="snapshot-1",
    projection_snapshot_id=None,
):
    analysis = {
        "id": "analysis-1",
        "status": status,
        "snapshot_ids": [snapshot_id],
        "created_at": "2026-12-01T10:00:00Z",
    }
    snapshot = {
        "id": snapshot_id,
        "captured_at": "2026-12-01T09:59:00Z",
    }
    findings = [] if findings is None else findings
    return {
        "analysis": analysis,
        "snapshot": snapshot,
        "findings": findings,
        "benchmark_projection": {
            "schema_version": schema_version,
            "analysis_id": "analysis-1",
            "analysis_status": status,
            "snapshot_id": projection_snapshot_id or snapshot_id,
            "findings": findings,
            "verification": None,
            "provenance": {
                "producer": "fas",
                "producer_version": "0.6.0",
                "producer_commit": producer_commit,
                "mode": "deterministic",
            },
        },
    }


def _raw(**kwargs):
    return json.dumps(_artifact(**kwargs), sort_keys=True).encode()


def test_real_partial_fas_output_maps_to_explicit_unknown_without_fabrication():
    raw = _raw()
    submission = adapt_fas_output(
        raw,
        case_id="FAS-001",
        fas_bench_commit=FAS_BENCH_COMMIT,
    )
    assert submission["verdict"]["verdict"] == "UNKNOWN"
    assert submission["verdict"]["reason_code"] == "INSUFFICIENT_EVIDENCE"
    assert submission["findings"] == []
    assert submission["claims"] == []
    assert submission["evidence"] == []
    assert submission["attack_paths"] == []
    assert (
        submission["metadata"]["fas_output_sha256"] == hashlib.sha256(raw).hexdigest()
    )
    assert submission["metadata"]["fas_repository_commit"] == FAS_COMMIT
    assert validate(submission, "submission").status == "VALID"


def test_incompatible_projection_schema_is_rejected():
    with pytest.raises(
        FASAdapterError, match="unsupported FAS benchmark projection schema"
    ):
        adapt_fas_output(
            _raw(schema_version="2.0"),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


@pytest.mark.parametrize("status", ["FAILED", "CANCELLED", "COMPLETE", "UNKNOWN", ""])
def test_unsupported_fas_analysis_states_are_rejected(status):
    with pytest.raises(FASAdapterError, match="unsupported FAS analysis status"):
        adapt_fas_output(
            _raw(status=status), case_id="FAS-001", fas_bench_commit=FAS_BENCH_COMMIT
        )


def test_missing_fas_commit_provenance_is_rejected():
    with pytest.raises(FASAdapterError, match="producer_commit"):
        adapt_fas_output(
            _raw(producer_commit=None),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


def test_snapshot_mismatch_is_rejected():
    with pytest.raises(FASAdapterError, match="snapshot_id does not match"):
        adapt_fas_output(
            _raw(projection_snapshot_id="different-snapshot"),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


def test_nonempty_fas_finding_without_evidence_is_rejected():
    finding = {"id": "finding-1", "title": "Example"}
    with pytest.raises(FASAdapterError, match="missing supporting evidence"):
        adapt_fas_output(
            _raw(findings=[finding]),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


def test_duplicate_fas_finding_ids_are_rejected():
    findings = [
        {"id": "finding-1", "supporting_evidence_ids": ["evidence-1"]},
        {"id": "finding-1", "supporting_evidence_ids": ["evidence-2"]},
    ]
    with pytest.raises(FASAdapterError, match="duplicate FAS finding ID"):
        adapt_fas_output(
            _raw(findings=findings),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


def test_fas_findings_with_evidence_refs_are_not_lossily_mapped():
    finding = {"id": "finding-1", "supporting_evidence_ids": ["evidence-1"]}
    with pytest.raises(FASAdapterError, match="cannot be mapped losslessly"):
        adapt_fas_output(
            _raw(findings=[finding]),
            case_id="FAS-001",
            fas_bench_commit=FAS_BENCH_COMMIT,
        )


def test_incompatible_case_and_bench_commit_are_rejected():
    with pytest.raises(FASAdapterError, match="case_id"):
        adapt_fas_output(_raw(), case_id="FAS-999", fas_bench_commit=FAS_BENCH_COMMIT)
    with pytest.raises(FASAdapterError, match="fas_bench_commit"):
        adapt_fas_output(_raw(), case_id="FAS-001", fas_bench_commit="not-a-commit")


def test_non_json_artifact_is_rejected():
    with pytest.raises(FASAdapterError, match="valid UTF-8 JSON"):
        adapt_fas_output(
            b"{broken", case_id="FAS-001", fas_bench_commit=FAS_BENCH_COMMIT
        )


def test_adapter_has_no_runtime_fas_dependency():
    source = Path(__file__).parents[2] / "src/fas_bench/integrations/fas_adapter.py"
    content = source.read_text(encoding="utf-8").lower()
    assert "import fas" not in content
    assert "from fas" not in content
