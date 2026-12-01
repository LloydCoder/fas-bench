from fas_bench.intelligence import (
    benchmark_health,
    detect_distribution_drift,
    distribution,
    total_variation_distance,
)


def test_total_variation_distance_is_zero_for_equal_distributions():
    assert total_variation_distance({"A": 5, "B": 5}, {"A": 5, "B": 5}) == 0


def test_drift_detection_is_explicit():
    result = detect_distribution_drift({"A": 9, "B": 1}, {"A": 1, "B": 9})
    assert result["drift_detected"] is True


def test_distribution_is_deterministic():
    assert distribution(["B", "A", "B"]) == {"A": 1, "B": 2}


def test_health_never_grants_automatic_release_authority():
    result = benchmark_health(
        categories={"C1": 10},
        difficulties={"L1": 10},
        validation_types={"DYNAMIC": 10},
        contamination_status="PASS",
        corpus_digest="a" * 64,
    )
    assert result["status"] == "PASS"
    assert result["automatic_release_authority"] is False


def test_drift_rejects_negative_or_boolean_counts():
    import pytest

    with pytest.raises(ValueError):
        total_variation_distance({"A": -1, "B": 2}, {"A": 1})
    with pytest.raises(ValueError):
        total_variation_distance({"A": True}, {"A": 1})


def test_drift_rejects_non_finite_or_boolean_thresholds():
    import pytest

    for threshold in (float("nan"), float("inf"), True, -0.1, 1.1):
        with pytest.raises(ValueError):
            detect_distribution_drift({"A": 1}, {"A": 1}, threshold=threshold)


def test_health_rejects_malformed_population_counts_and_digest():
    result = benchmark_health(
        categories={"C1": -1, "C2": 2},
        difficulties={"L1": True},
        validation_types={"DYNAMIC": 1},
        contamination_status="PASS",
        corpus_digest="not-a-digest",
    )
    assert result["status"] == "FAIL"
    assert any("categories" in error for error in result["errors"])
    assert any("difficulties" in error for error in result["errors"])
    assert any("corpus_digest" in error for error in result["errors"])


def test_health_rejects_unknown_contamination_state():
    result = benchmark_health(
        categories={"C1": 1},
        difficulties={"L1": 1},
        validation_types={"DYNAMIC": 1},
        contamination_status="CLEANISH",
        corpus_digest="a" * 64,
    )
    assert result["status"] == "FAIL"


def test_distribution_rejects_empty_or_non_string_labels():
    import pytest

    with pytest.raises(ValueError):
        distribution(["A", ""])
    with pytest.raises(ValueError):
        distribution(["A", 1])


def test_health_does_not_pass_without_contamination_assessment():
    result = benchmark_health(
        categories={"C1": 1},
        difficulties={"L1": 1},
        validation_types={"DYNAMIC": 1},
        contamination_status="NOT_ASSESSED",
        corpus_digest="a" * 64,
    )
    assert result["status"] == "FAIL"
