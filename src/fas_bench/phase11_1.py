"""Phase 11.1 dynamic and agentic oracle contract."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any

ORACLE_STATUSES = frozenset(
    {"PASS", "FAIL", "INCONCLUSIVE", "INFRASTRUCTURE_FAILURE", "POLICY_VIOLATION"}
)
OBSERVATION_TYPES = frozenset(
    {"REACHABILITY", "EXPLOITABILITY", "BOUNDARY", "REMEDIATION", "REGRESSION", "AGENTIC"}
)
REQUIRED_FIELDS = frozenset(
    {
        "oracle_id",
        "case_id",
        "observation_type",
        "status",
        "run_id",
        "input_digest",
        "artifact_manifest_digest",
        "policy_digest",
        "environment_digest",
        "observed_at",
    }
)


def _safe_relative_path(value: object) -> bool:
    if not isinstance(value, str) or not value.strip() or "\\x00" in value:
        return False
    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)
    return (
        not posix_path.is_absolute()
        and not windows_path.is_absolute()
        and not windows_path.drive
        and ".." not in posix_path.parts
        and ".." not in windows_path.parts
        and "." not in posix_path.parts
        and "." not in windows_path.parts
    )


def _valid_digest(value: object) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and value == value.lower()
        and all(character in "0123456789abcdef" for character in value)
    )


@dataclass(frozen=True)
class OracleObservation:
    oracle_id: str
    case_id: str
    observation_type: str
    status: str
    run_id: str
    input_digest: str
    artifact_manifest_digest: str
    policy_digest: str
    environment_digest: str
    observed_at: str
    evidence: tuple[dict[str, Any], ...] = ()

    def canonical_bytes(self) -> bytes:
        payload = {
            "oracle_id": self.oracle_id,
            "case_id": self.case_id,
            "observation_type": self.observation_type,
            "status": self.status,
            "run_id": self.run_id,
            "input_digest": self.input_digest,
            "artifact_manifest_digest": self.artifact_manifest_digest,
            "policy_digest": self.policy_digest,
            "environment_digest": self.environment_digest,
            "observed_at": self.observed_at,
            "evidence": list(self.evidence),
        }
        return json.dumps(
            payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")

    @property
    def observation_digest(self) -> str:
        return hashlib.sha256(self.canonical_bytes()).hexdigest()


def validate_observation(record: dict[str, Any]) -> list[str]:
    if not isinstance(record, Mapping):
        return ["oracle observation must be an object"]
    errors = [
        f"missing required oracle field: {field}"
        for field in sorted(REQUIRED_FIELDS - record.keys())
    ]
    observation_type = record.get("observation_type")
    if not isinstance(observation_type, str) or observation_type not in OBSERVATION_TYPES:
        errors.append("invalid observation type")
    status = record.get("status")
    if not isinstance(status, str) or status not in ORACLE_STATUSES:
        errors.append("invalid oracle status")
    for field in ("oracle_id", "case_id", "run_id"):
        value = record.get(field)
        if not isinstance(value, str) or not value.strip():
            errors.append(f"{field} must be a non-empty string")
    for field in (
        "input_digest",
        "artifact_manifest_digest",
        "policy_digest",
        "environment_digest",
    ):
        if not _valid_digest(record.get(field)):
            errors.append(f"{field} must be a lowercase SHA-256 digest")

    observed_at = record.get("observed_at")
    if not isinstance(observed_at, str) or not observed_at.strip():
        errors.append("observed_at must be an ISO-8601 timestamp with timezone")
    else:
        try:
            timestamp = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                errors.append("observed_at must be an ISO-8601 timestamp with timezone")
        except ValueError:
            errors.append("observed_at must be an ISO-8601 timestamp with timezone")

    evidence = record.get("evidence", [])
    if not isinstance(evidence, list) or any(not isinstance(item, Mapping) for item in evidence):
        errors.append("evidence must be a list of objects")
    else:
        for index, item in enumerate(evidence):
            if not _safe_relative_path(item.get("path")):
                errors.append(
                    f"evidence[{index}].path must be a safe relative artifact path"
                )
            if not _valid_digest(item.get("sha256")):
                errors.append(f"evidence[{index}].sha256 must be a lowercase SHA-256 digest")
    if isinstance(status, str) and status in {"PASS", "FAIL"} and not evidence:
        errors.append("PASS/FAIL observations require independently inspectable evidence")
    return sorted(set(errors))


def dynamic_oracle_gate(records: list[dict[str, Any]]) -> dict[str, Any]:
    errors = [
        f"{record.get('case_id') if isinstance(record, Mapping) else 'INVALID_RECORD'}: {error}"
        for record in records
        for error in validate_observation(record)
    ]
    return {
        "phase": "11.1",
        "status": "PASS" if not errors else "FAIL",
        "observation_count": len(records),
        "errors": sorted(set(errors)),
        "oracle_self_certifies_ground_truth": False,
        "requires_secure_execution_provider": True,
    }
