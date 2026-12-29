from fas_bench.phase13_1 import governance_gate, validate_change_record


def _approval():
    return {
        "actor_id": "release-approver-01",
        "role": "BENCHMARK_GOVERNANCE",
        "key_id": "governance-key-2026",
        "approved_at": "2026-12-01T12:00:00Z",
        "payload_digest": "a" * 64,
        "signature": "base64-ed25519-signature",
    }


def _record():
    return {
        "change_class": "RELEASE",
        "rationale": "Release a verified benchmark revision.",
        "impact_assessment": "Updates release metadata only.",
        "validation_evidence": "CI, security, release and independent checks passed.",
        "changelog_entry": "Documented in CHANGELOG.md.",
        "reviews": {
            "security_objective": True,
            "oracle_ground_truth": True,
            "security": True,
            "reproducibility_integrity": True,
        },
        "approval": _approval(),
    }


def _trusted_verifier(attestation):
    return attestation == _approval()


def test_governance_requires_all_review_dimensions():
    errors = validate_change_record(
        _record() | {"reviews": {}}, approval_verifier=_trusted_verifier
    )
    assert "required review missing: security" in errors


def test_boolean_approval_cannot_authorize_change():
    errors = validate_change_record(
        _record() | {"approval": True}, approval_verifier=_trusted_verifier
    )
    assert "approval must be a signed attestation object" in errors


def test_signed_approval_requires_trusted_verifier():
    errors = validate_change_record(_record())
    assert "trusted approval verifier is required" in errors


def test_trusted_verifier_can_authorize_complete_record():
    result = governance_gate([_record()], approval_verifier=_trusted_verifier)
    assert result["status"] == "PASS"
    assert result["requires_human_approval"] is True
    assert result["approval_verification"] == "EXTERNAL_TRUSTED_VERIFIER"


def test_rejected_approval_fails_closed():
    result = governance_gate([_record()], approval_verifier=lambda _attestation: False)
    assert result["status"] == "FAIL"
    assert any(
        "approval signature or authorization was rejected" in error for error in result["errors"]
    )


def test_approval_verifier_exception_fails_closed():
    def broken_verifier(_attestation):
        raise RuntimeError("verification unavailable")

    result = governance_gate([_record()], approval_verifier=broken_verifier)
    assert result["status"] == "FAIL"
    assert any("approval verification failed closed" in error for error in result["errors"])


def test_governance_never_self_claims_governance():
    result = governance_gate([_record()], approval_verifier=_trusted_verifier)
    assert result["governance_claim"] is False


def test_malformed_change_class_fails_without_raising():
    result = governance_gate(
        [_record() | {"change_class": []}],
        approval_verifier=_trusted_verifier,
    )
    assert result["status"] == "FAIL"
    assert any("invalid change_class" in error for error in result["errors"])


def test_non_mapping_change_record_fails_without_raising():
    result = governance_gate([None], approval_verifier=_trusted_verifier)
    assert result["status"] == "FAIL"
    assert any("change record must be a mapping" in error for error in result["errors"])
