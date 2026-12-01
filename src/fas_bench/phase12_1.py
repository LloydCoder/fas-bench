"""Phase 12.1 independent-validation protocol and agreement primitives."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import mean

VALID_REVIEW_STATUSES = frozenset({"COMPLETE", "INCOMPLETE", "REJECTED"})


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and value == value.lower()
        and all(character in "0123456789abcdef" for character in value)
    )


@dataclass(frozen=True)
class ReviewRecord:
    evaluator_id: str
    independence: bool
    blinded: bool
    case_count: int
    methodology_digest: str
    environment_digest: str
    status: str
    limitations: tuple[str, ...] = ()

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not isinstance(self.evaluator_id, str) or not self.evaluator_id.strip():
            errors.append("evaluator_id is required")
        if self.independence is not True:
            errors.append("reviewer must be independent of benchmark implementation")
        if self.blinded is not True:
            errors.append("independent review must be blinded")
        if (
            not isinstance(self.case_count, int)
            or isinstance(self.case_count, bool)
            or self.case_count < 1
        ):
            errors.append("case_count must be a positive integer")
        if not _valid_digest(self.methodology_digest):
            errors.append("methodology_digest must be a lowercase SHA-256 digest")
        if not _valid_digest(self.environment_digest):
            errors.append("environment_digest must be a lowercase SHA-256 digest")
        if not isinstance(self.status, str) or self.status not in VALID_REVIEW_STATUSES:
            errors.append("invalid review status")
        if not isinstance(self.limitations, tuple) or any(
            not isinstance(item, str) or not item.strip() for item in self.limitations
        ):
            errors.append("limitations must be a tuple of non-empty strings")
        return errors


def cohens_kappa(first: Sequence[str], second: Sequence[str]) -> float:
    if (
        len(first) != len(second)
        or not first
        or any(not isinstance(label, str) or not label for label in (*first, *second))
    ):
        raise ValueError("paired non-empty string observations are required")
    agree = mean(a == b for a, b in zip(first, second, strict=True))
    labels = sorted(set(first) | set(second))
    expected = sum(
        (first.count(label) / len(first)) * (second.count(label) / len(second)) for label in labels
    )
    if expected == 1.0:
        return 1.0
    return (agree - expected) / (1.0 - expected)


def phase12_1_gate(records: Sequence[ReviewRecord]) -> dict:
    errors: list[str] = []
    complete = 0
    for index, record in enumerate(records, start=1):
        if not isinstance(record, ReviewRecord):
            errors.append(f"record-{index}: review record must be a ReviewRecord")
            continue
        errors.extend(
            f"{record.evaluator_id}: {error}" for error in record.validate()
        )
        if record.status == "COMPLETE":
            complete += 1
        else:
            errors.append(f"{record.evaluator_id}: independent review is not COMPLETE")
    return {
        "phase": "12.1",
        "status": "PASS" if records and complete == len(records) and not errors else "FAIL",
        "reviewer_count": len(records),
        "complete_reviewer_count": complete,
        "errors": sorted(set(errors)),
        "external_validation_claim": False,
        "requires_external_evidence": True,
    }
