import pytest

from fas_bench.platform import EvaluationJob, platform_gate


def _job(seed=0, **overrides):
    values = {
        "benchmark_digest": "a" * 64,
        "corpus_digest": "b" * 64,
        "evaluator_digest": "c" * 64,
        "scoring_digest": "d" * 64,
        "submission_digest": "e" * 64,
        "environment_digest": "f" * 64,
        "policy_digest": "1" * 64,
        "seed": seed,
    }
    values.update(overrides)
    return EvaluationJob(**values)


def test_job_identity_is_deterministic():
    assert _job().identity() == _job().identity()


def test_distinct_seed_changes_identity():
    assert _job(0).identity() != _job(1).identity()


def test_platform_gate_rejects_duplicate_jobs():
    result = platform_gate([_job(), _job()])
    assert result["status"] == "FAIL"


def test_platform_gate_keeps_execution_outside_platform_layer():
    result = platform_gate([_job()])
    assert result["status"] == "PASS"
    assert result["execution_provider"] == "PHASE9_SECURE_EVAL"
    assert result["host_execution"] is False


@pytest.mark.parametrize(
    "field",
    [
        "benchmark_digest",
        "corpus_digest",
        "evaluator_digest",
        "scoring_digest",
        "submission_digest",
        "environment_digest",
        "policy_digest",
    ],
)
def test_platform_gate_rejects_non_sha256_job_digests(field):
    result = platform_gate([_job(**{field: "not-a-digest"})])
    assert result["status"] == "FAIL"
    assert any(f"{field} must be a lowercase SHA-256 digest" in error for error in result["errors"])


@pytest.mark.parametrize("seed", [True, -1, 1.5, "1", None])
def test_platform_gate_requires_non_negative_integer_seed(seed):
    result = platform_gate([_job(seed=seed)])
    assert result["status"] == "FAIL"
    assert any("seed must be a non-negative integer" in error for error in result["errors"])
