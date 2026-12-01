"""Phase 15 continuous benchmark-health and drift primitives."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Iterable, Mapping


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and value == value.lower()
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_counts(name: str, values: Mapping[str, int]) -> tuple[list[str], int]:
    errors: list[str] = []
    if not isinstance(values, Mapping) or not values:
        return [f"{name} population is empty or invalid"], 0
    for key, count in values.items():
        if not isinstance(key, str) or not key.strip():
            errors.append(f"{name} keys must be non-empty strings")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            errors.append(f"{name} counts must be non-negative integers")
    if errors:
        return sorted(set(errors)), 0
    total = sum(values.values())
    if total <= 0:
        errors.append(f"{name} population is empty")
    return sorted(set(errors)), total


def total_variation_distance(baseline: Mapping[str, int], current: Mapping[str, int]) -> float:
    baseline_errors, base_total = _validate_counts("baseline", baseline)
    current_errors, current_total = _validate_counts("current", current)
    if baseline_errors or current_errors:
        raise ValueError("; ".join(baseline_errors + current_errors))
    keys = set(baseline) | set(current)
    return 0.5 * sum(
        abs(baseline.get(key, 0) / base_total - current.get(key, 0) / current_total)
        for key in keys
    )


def distribution(values: Iterable[str]) -> dict[str, int]:
    rows = list(values)
    if any(not isinstance(value, str) or not value.strip() for value in rows):
        raise ValueError("distribution labels must be non-empty strings")
    return dict(sorted(Counter(rows).items()))


def detect_distribution_drift(
    baseline: Mapping[str, int],
    current: Mapping[str, int],
    *,
    threshold: float = 0.20,
) -> dict:
    if (
        not isinstance(threshold, (int, float))
        or isinstance(threshold, bool)
        or not math.isfinite(threshold)
        or not 0.0 <= threshold <= 1.0
    ):
        raise ValueError("threshold must be a finite numeric value between 0 and 1")
    distance = total_variation_distance(baseline, current)
    return {
        "metric": "TOTAL_VARIATION_DISTANCE",
        "distance": distance,
        "threshold": threshold,
        "drift_detected": distance > threshold,
    }


def benchmark_health(
    *,
    categories: Mapping[str, int],
    difficulties: Mapping[str, int],
    validation_types: Mapping[str, int],
    contamination_status: str,
    corpus_digest: str,
) -> dict:
    errors = []
    for name, values in (
        ("categories", categories),
        ("difficulties", difficulties),
        ("validation_types", validation_types),
    ):
        population_errors, _ = _validate_counts(name, values)
        errors.extend(population_errors)
    if not isinstance(contamination_status, str) or contamination_status not in {
        "PASS",
        "NOT_ASSESSED",
    }:
        errors.append("invalid contamination status")
    if not _valid_digest(corpus_digest):
        errors.append("corpus_digest must be a lowercase SHA-256 digest")
    return {
        "status": "PASS" if not errors else "FAIL",
        "errors": sorted(set(errors)),
        "corpus_digest": corpus_digest,
        "continuous_monitoring": True,
        "automatic_release_authority": False,
    }
