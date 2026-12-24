from fas_bench.phase11_1 import dynamic_oracle_gate, validate_observation


def _observation(**overrides):
    value = {
        "oracle_id": "oracle-v1",
        "case_id": "FAS-001",
        "observation_type": "REACHABILITY",
        "status": "PASS",
        "run_id": "run-1",
        "input_digest": "a" * 64,
        "artifact_manifest_digest": "b" * 64,
        "policy_digest": "c" * 64,
        "environment_digest": "d" * 64,
        "observed_at": "2026-10-01T00:00:00Z",
        "evidence": [{"path": "stdout.txt", "sha256": "e" * 64}],
    }
    value.update(overrides)
    return value


def test_dynamic_oracle_requires_inspectable_evidence():
    errors = validate_observation(_observation(evidence=[]))
    assert "PASS/FAIL observations require independently inspectable evidence" in errors


def test_dynamic_oracle_rejects_invalid_status():
    errors = validate_observation(_observation(status="VERDICT"))
    assert "invalid oracle status" in errors


def test_dynamic_oracle_gate_is_not_ground_truth_authority():
    result = dynamic_oracle_gate([_observation()])
    assert result["status"] == "PASS"
    assert result["oracle_self_certifies_ground_truth"] is False
    assert result["requires_secure_execution_provider"] is True


def test_dynamic_oracle_requires_sha256_digests():
    errors = validate_observation(_observation(input_digest="not-a-digest"))
    assert "input_digest must be a lowercase SHA-256 digest" in errors


def test_dynamic_oracle_requires_timezone_aware_timestamp():
    errors = validate_observation(_observation(observed_at="2026-10-01T00:00:00"))
    assert "observed_at must be an ISO-8601 timestamp with timezone" in errors


def test_dynamic_oracle_requires_evidence_path_and_digest():
    errors = validate_observation(_observation(evidence=[{"path": "", "sha256": "bad"}]))
    assert "evidence[0].path must be a safe relative artifact path" in errors
    assert "evidence[0].sha256 must be a lowercase SHA-256 digest" in errors


def test_dynamic_oracle_rejects_unhashable_status_without_raising():
    errors = validate_observation(_observation(status=[]))
    assert "invalid oracle status" in errors


def test_dynamic_oracle_gate_rejects_non_mapping_record():
    result = dynamic_oracle_gate([None])
    assert result["status"] == "FAIL"
    assert any("oracle observation must be an object" in error for error in result["errors"])


def test_dynamic_oracle_rejects_absolute_and_traversal_evidence_paths():
    for path in ("/etc/passwd", "../secret.txt", "C:\\Windows\\system.ini"):
        errors = validate_observation(_observation(evidence=[{"path": path, "sha256": "e" * 64}]))
        assert any(
            "evidence[0].path must be a safe relative artifact path" in error for error in errors
        )
