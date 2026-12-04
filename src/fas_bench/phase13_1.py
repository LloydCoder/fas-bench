"""Phase 13.1 governance and externally verified release-approval contract."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import datetime

CHANGE_CLASSES = frozenset(
    {
        "CASE",
        "ORACLE",
        "SCHEMA",
        "SCORING",
        "EVALUATOR",
        "HARNESS",
        "RELEASE",
        "DOCUMENTATION",
        "INFRASTRUCTURE",
    }
)
REVIEW_DIMENSIONS = (
    "security_objective",
    "oracle_ground_truth",
    "security",
    "reproducibility_integrity",
)


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and value == value.lower()
        and all(character in "0123456789abcdef" for character in value)
    )


def _validate_approval(
    approval: object,
    verifier: Callable[[Mapping[str, object]], bool] | None,
) -> list[str]:
    errors: list[str] = []
    if not isinstance(approval, Mapping):
        return ["approval must be a signed attestation object"]
    required = ("actor_id", "role", "key_id", "approved_at", "signature")
    for field in required:
        value = approval.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"approval {field} is required")
    if not _valid_digest(approval.get("payload_digest")):
        errors.append("approval payload_digest must be a lowercase SHA-256 digest")
    approved_at = approval.get("approved_at")
    if isinstance(approved_at, str) and approved_at.strip():
        try:
            timestamp = datetime.fromisoformat(approved_at.replace("Z", "+00:00"))
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                errors.append("approval approved_at must include a timezone")
        except ValueError:
            errors.append("approval approved_at must be ISO-8601")
    if errors:
        return errors
    if verifier is None:
        return ["trusted approval verifier is required"]
    try:
        verified = verifier(approval)
    except Exception:
        return ["approval verification failed closed"]
    if verified is not True:
        errors.append("approval signature or authorization was rejected")
    return errors


def validate_change_record(
    record: Mapping[str, object],
    *,
    approval_verifier: Callable[[Mapping[str, object]], bool] | None = None,
) -> list[str]:
    if not isinstance(record, Mapping):
        return ["change record must be a mapping"]
    errors: list[str] = []
    change_class = record.get("change_class")
    if not isinstance(change_class, str) or change_class not in CHANGE_CLASSES:
        errors.append("invalid change_class")
    for field in ("rationale", "impact_assessment", "validation_evidence", "changelog_entry"):
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} is required")
    reviews = record.get("reviews")
    if not isinstance(reviews, Mapping):
        errors.append("reviews must be a mapping")
    else:
        for dimension in REVIEW_DIMENSIONS:
            if reviews.get(dimension) is not True:
                errors.append(f"required review missing: {dimension}")
    errors.extend(_validate_approval(record.get("approval"), approval_verifier))
    return sorted(set(errors))


def governance_gate(
    records: Sequence[Mapping[str, object]],
    *,
    approval_verifier: Callable[[Mapping[str, object]], bool] | None = None,
) -> dict[str, object]:
    errors = [
        f"record-{index}: {error}"
        for index, record in enumerate(records, start=1)
        for error in validate_change_record(record, approval_verifier=approval_verifier)
    ]
    return {
        "phase": "13.1",
        "status": "PASS" if records and not errors else "FAIL",
        "record_count": len(records),
        "errors": sorted(set(errors)),
        "governance_claim": False,
        "requires_human_approval": True,
        "approval_verification": "EXTERNAL_TRUSTED_VERIFIER",
    }
