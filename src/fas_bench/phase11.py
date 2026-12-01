"""Phase 11 corpus-quality and mutation-integrity gates."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from .contract import CASE_IDS
from .mutations import SEMANTIC_CLASSES

SECURITY_CHANGING = frozenset(SEMANTIC_CLASSES) - {
    "SEMANTICALLY_EQUIVALENT",
    "INVALID",
}
REQUIRED_CASE_FIELDS = frozenset(
    {"case_id", "category", "difficulty", "provenance", "validation_type"}
)


@dataclass(frozen=True)
class CorpusProfile:
    case_count: int
    categories: dict[str, int]
    difficulties: dict[str, int]
    validation_types: dict[str, int]
    provenance: dict[str, int]
    lifecycle: dict[str, int]
    public_case_ids: tuple[str, ...]

    @property
    def engineering_ready(self) -> bool:
        return (
            self.case_count > 0
            and bool(self.categories)
            and bool(self.difficulties)
            and bool(self.validation_types)
            and bool(self.provenance)
        )


def _counts(records: Iterable[dict], key: str) -> dict[str, int]:
    out = {}
    for record in records:
        value = str(record.get(key, "MISSING"))
        out[value] = out.get(value, 0) + 1
    return dict(sorted(out.items()))


def profile_cases(records: Iterable[dict]) -> CorpusProfile:
    rows = tuple(records)
    valid_rows = tuple(row for row in rows if isinstance(row, Mapping))
    return CorpusProfile(
        len(rows),
        _counts(valid_rows, "category"),
        _counts(valid_rows, "difficulty"),
        _counts(valid_rows, "validation_type"),
        _counts(valid_rows, "provenance"),
        _counts(valid_rows, "phase10_lifecycle"),
        tuple(sorted(str(row.get("case_id", "")) for row in valid_rows)),
    )


def validate_case_record_shape(record: dict) -> list[str]:
    if not isinstance(record, Mapping):
        return ["case record must be a mapping"]
    errors = [
        f"missing required corpus field: {field}"
        for field in sorted(REQUIRED_CASE_FIELDS - record.keys())
    ]
    case_id = record.get("case_id")
    if not isinstance(case_id, str) or case_id not in CASE_IDS:
        errors.append(f"case outside canonical corpus: {case_id!r}")
    for field in ("category", "provenance", "validation_type"):
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} must be a non-empty string")
    difficulty = record.get("difficulty")
    if not isinstance(difficulty, str) or difficulty not in {
        "L1_LOCAL",
        "L2_MULTI_FUNCTION",
        "L3_MULTI_COMPONENT",
        "L4_AGENTIC",
        "L5_CROSS_SYSTEM",
    }:
        errors.append("invalid difficulty level")
    return errors


def validate_mutation_semantics(
    *,
    semantic_class: str,
    source_before: bytes,
    source_after: bytes,
    oracle: Callable[[bytes, bytes], bool] | None,
) -> tuple[bool, str]:
    if semantic_class not in SEMANTIC_CLASSES:
        return False, "unknown semantic class"
    if semantic_class == "INVALID":
        return False, "INVALID mutations cannot enter an evaluation corpus"
    if not source_after:
        return False, "empty mutation artifact"
    if oracle is None:
        return False, "mutation requires an authoritative oracle"
    try:
        oracle_result = oracle(source_before, source_after)
    except Exception:
        return False, "oracle execution failed closed"
    if oracle_result is not True:
        return False, "authoritative oracle did not return literal True"
    return True, "validated"


def phase11_gate(records: Iterable[dict]) -> dict:
    rows = tuple(records)
    errors = [
        f"{r.get('case_id') if isinstance(r, Mapping) else 'INVALID_RECORD'}: {e}"
        for r in rows
        for e in validate_case_record_shape(r)
    ]
    profile = profile_cases(rows)
    if not profile.engineering_ready:
        errors.append("corpus profile is not engineering-ready")
    return {
        "phase": "11",
        "status": "PASS" if not errors else "FAIL",
        "case_count": profile.case_count,
        "profile": {
            "categories": profile.categories,
            "difficulties": profile.difficulties,
            "validation_types": profile.validation_types,
            "provenance": profile.provenance,
            "lifecycle": profile.lifecycle,
        },
        "errors": sorted(set(errors)),
        "statistical_representativeness_claim": False,
    }
