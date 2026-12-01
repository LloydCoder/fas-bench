from fas_bench.phase12_1 import ReviewRecord, cohens_kappa, phase12_1_gate


def _reviewer(**overrides):
    value = {
        "evaluator_id": "reviewer-1",
        "independence": True,
        "blinded": True,
        "case_count": 20,
        "methodology_digest": "a" * 64,
        "environment_digest": "b" * 64,
        "status": "COMPLETE",
        "limitations": ("public corpus",),
    }
    value.update(overrides)
    return ReviewRecord(**value)


def test_cohens_kappa_perfect_agreement():
    assert cohens_kappa(["A", "B", "A"], ["A", "B", "A"]) == 1.0


def test_gate_requires_independent_review():
    result = phase12_1_gate([_reviewer(independence=False)])
    assert result["status"] == "FAIL"
    assert result["external_validation_claim"] is False


def test_gate_accepts_review_protocol_record():
    result = phase12_1_gate([_reviewer()])
    assert result["status"] == "PASS"
    assert result["requires_external_evidence"] is True


def test_review_requires_valid_sha256_methodology_and_environment():
    result = phase12_1_gate(
        [_reviewer(methodology_digest="bad", environment_digest="also-bad")]
    )
    assert result["status"] == "FAIL"


def test_incomplete_or_rejected_review_cannot_pass_gate():
    for status in ("INCOMPLETE", "REJECTED"):
        result = phase12_1_gate([_reviewer(status=status)])
        assert result["status"] == "FAIL"
        assert result["complete_reviewer_count"] == 0


def test_review_rejects_boolean_case_count_and_truthy_flags():
    result = phase12_1_gate(
        [_reviewer(case_count=True, independence="yes", blinded="yes")]
    )
    assert result["status"] == "FAIL"


def test_kappa_rejects_non_string_labels():
    import pytest

    with pytest.raises(ValueError):
        cohens_kappa(["A", []], ["A", "B"])


def test_gate_rejects_non_review_records():
    result = phase12_1_gate([None])
    assert result["status"] == "FAIL"
    assert any("review record must be a ReviewRecord" in error for error in result["errors"])
