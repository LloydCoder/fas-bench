import pytest

from fas_bench.phase12 import (
    EvaluationRow,
    benchmark_accuracy,
    bootstrap_accuracy_interval,
    calibration_error,
    phase12_report,
    wilson_interval,
)


def _rows():
    return [
        EvaluationRow("system-a", "FAS-001", "CORRECT", "L1", 0.9),
        EvaluationRow("system-a", "FAS-002", "INCORRECT", "L2", 0.6),
        EvaluationRow("system-a", "FAS-003", "CORRECT", "L2", 0.8),
        EvaluationRow("system-a", "FAS-004", "CORRECT", "L3", 0.7),
    ]


def test_wilson_interval_is_bounded():
    low, high = wilson_interval(3, 4)
    assert 0 <= low <= high <= 1


def test_bootstrap_is_deterministic():
    rows = _rows()
    first = bootstrap_accuracy_interval(rows, iterations=100, seed=7)
    second = bootstrap_accuracy_interval(rows, iterations=100, seed=7)
    assert first == second


def test_calibration_error_is_bounded():
    value = calibration_error(_rows())
    assert 0 <= value <= 1



def test_numeric_validation_handles_values_beyond_float_range():
    row = EvaluationRow("system", "FAS-001", "CORRECT", confidence=10**1000)
    assert row.validate()
    with pytest.raises(ValueError):
        wilson_interval(1, 10, z=10**1000)
    with pytest.raises(ValueError):
        bootstrap_accuracy_interval(_rows(), confidence=10**1000)


def test_calibration_error_rejects_invalid_confidence_rows():
    invalid = EvaluationRow("system", "FAS-001", "CORRECT", confidence=float("nan"))
    with pytest.raises(ValueError):
        calibration_error([invalid])

def test_phase12_report_does_not_claim_scientific_validation():
    result = phase12_report(_rows())
    assert result["status"] == "PASS"
    assert result["scientific_validation_claim"] is False
    assert benchmark_accuracy(_rows()) == 0.75


@pytest.mark.parametrize("confidence", [float("nan"), float("inf"), True, "0.5"])
def test_evaluation_row_rejects_non_finite_or_non_numeric_confidence(confidence):
    row = EvaluationRow("system", "FAS-001", "CORRECT", confidence=confidence)
    assert row.validate()


@pytest.mark.parametrize(
    ("successes", "trials", "z"),
    [
        (True, 10, 1.96),
        (1, False, 1.96),
        (1.5, 10, 1.96),
        (1, 10, float("nan")),
        (1, 10, float("inf")),
        (1, 10, True),
    ],
)
def test_wilson_rejects_invalid_counts_and_z(successes, trials, z):
    with pytest.raises(ValueError):
        wilson_interval(successes, trials, z)


@pytest.mark.parametrize(
    ("iterations", "seed", "confidence"),
    [
        (1.5, 0, 0.95),
        (True, 0, 0.95),
        (10, True, 0.95),
        (10, 0, float("nan")),
        (10, 0, float("inf")),
    ],
)
def test_bootstrap_rejects_invalid_control_parameters(iterations, seed, confidence):
    with pytest.raises(ValueError):
        bootstrap_accuracy_interval(
            _rows(), iterations=iterations, seed=seed, confidence=confidence
        )
