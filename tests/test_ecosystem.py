import math

import pytest

from fas_bench.ecosystem import (
    Lifecycle,
    ProvenanceEdge,
    ResultRecord,
    ResultStatus,
    SubmissionManifest,
    governance_transition,
    provenance_gate,
)


def manifest():
    return SubmissionManifest(
        "system",
        "1",
        "model",
        "a" * 64,
        "b" * 64,
        "c" * 64,
        "d" * 64,
        "1",
    )


def result_record(**overrides):
    values = {
        "result_id": "r",
        "benchmark_digest": "a" * 64,
        "submission_identity": "s" * 64,
        "corpus_digest": "b" * 64,
        "evaluator_digest": "e" * 64,
        "score": 0.5,
        "confidence_interval": (0.2, 0.8),
        "status": ResultStatus.VALID,
        "provenance_identity": "p" * 64,
    }
    values.update(overrides)
    return ResultRecord(**values)


def test_submission_identity_is_deterministic():
    assert manifest().identity() == manifest().identity()


def test_submission_requires_identity_fields():
    invalid = SubmissionManifest("", "1", "model", "a", "b", "c", "d", "1")
    assert invalid.validate()


def test_result_rejects_invalid_score():
    assert result_record(score=1.1).validate()


def test_result_rejects_non_finite_values():
    assert result_record(score=math.nan).validate()


def test_provenance_requires_complete_edges():
    edge = ProvenanceEdge("source", "build", "PRODUCED", "a" * 64, "actor")
    assert provenance_gate([edge])["status"] == "PASS"


def test_provenance_rejects_self_edges():
    edge = ProvenanceEdge("source", "source", "PRODUCED", "a" * 64, "actor")
    assert provenance_gate([edge])["status"] == "FAIL"


def test_release_requires_human_approval():
    assert not governance_transition(Lifecycle.CERTIFIED, Lifecycle.RELEASED)["allowed"]
    assert governance_transition(Lifecycle.CERTIFIED, Lifecycle.RELEASED, True)["allowed"]


def test_provenance_rejects_cycles():
    edges = [
        ProvenanceEdge("source", "build", "PRODUCED", "a" * 64, "actor"),
        ProvenanceEdge("build", "source", "DERIVED_FROM", "b" * 64, "actor"),
    ]
    assert provenance_gate(edges)["status"] == "FAIL"


def test_retirement_requires_human_approval():
    assert not governance_transition(Lifecycle.DEPRECATED, Lifecycle.RETIRED)["allowed"]
    assert governance_transition(Lifecycle.DEPRECATED, Lifecycle.RETIRED, True)["allowed"]


def test_result_rejects_malformed_numeric_types():
    assert result_record(score="not-a-number").validate()


@pytest.mark.parametrize("status", ["VALID", "UNKNOWN", None, 1])
def test_result_status_must_be_a_declared_enum(status):
    assert "status must be a declared ResultStatus" in result_record(status=status).validate()


@pytest.mark.parametrize("interval", [None, (0.1,), ("low", 0.9), (0.9, 0.1), (0.0, 1.1)])
def test_result_rejects_malformed_confidence_intervals(interval):
    assert "confidence interval" in " ".join(result_record(confidence_interval=interval).validate())


def test_provenance_rejects_disconnected_components():
    edges = [
        ProvenanceEdge("source", "build", "PRODUCED", "a" * 64, "actor"),
        ProvenanceEdge("evaluator", "result", "PRODUCED", "b" * 64, "actor"),
    ]
    result = provenance_gate(edges)
    assert result["status"] == "FAIL"
    assert "provenance graph must be connected" in result["errors"]


def test_provenance_rejects_malformed_edge_types_without_raising():
    edge = ProvenanceEdge([], "build", "PRODUCED", "a" * 64, "actor")
    assert provenance_gate([edge])["status"] == "FAIL"
