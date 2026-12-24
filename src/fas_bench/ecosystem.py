"""Phase 21 submission, results, provenance, and governance contracts."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from enum import StrEnum


def _valid_digest(value: str) -> bool:
    return (
        isinstance(value, str)
        and len(value) == 64
        and value == value.lower()
        and all(character in "0123456789abcdef" for character in value)
    )


class ResultStatus(StrEnum):
    VALID = "VALID"
    INVALID = "INVALID"
    INFRASTRUCTURE_FAILURE = "INFRASTRUCTURE_FAILURE"


class Lifecycle(StrEnum):
    PROPOSED = "PROPOSED"
    DRAFT = "DRAFT"
    REVIEW = "REVIEW"
    VALIDATED = "VALIDATED"
    CALIBRATED = "CALIBRATED"
    CERTIFIED = "CERTIFIED"
    RELEASED = "RELEASED"
    MONITORED = "MONITORED"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


_ALLOWED_TRANSITIONS = {
    Lifecycle.PROPOSED: {Lifecycle.DRAFT},
    Lifecycle.DRAFT: {Lifecycle.REVIEW},
    Lifecycle.REVIEW: {Lifecycle.VALIDATED, Lifecycle.DRAFT},
    Lifecycle.VALIDATED: {Lifecycle.CALIBRATED, Lifecycle.REVIEW},
    Lifecycle.CALIBRATED: {Lifecycle.CERTIFIED, Lifecycle.REVIEW},
    Lifecycle.CERTIFIED: {Lifecycle.RELEASED, Lifecycle.REVIEW},
    Lifecycle.RELEASED: {Lifecycle.MONITORED, Lifecycle.DEPRECATED},
    Lifecycle.MONITORED: {Lifecycle.DEPRECATED, Lifecycle.RETIRED},
    Lifecycle.DEPRECATED: {Lifecycle.RETIRED},
    Lifecycle.RETIRED: set(),
}


@dataclass(frozen=True)
class SubmissionManifest:
    system_id: str
    system_version: str
    model_id: str
    configuration_digest: str
    toolchain_digest: str
    environment_digest: str
    submission_digest: str
    adapter_version: str

    def identity(self) -> str:
        return hashlib.sha256(
            json.dumps(self.__dict__, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def validate(self) -> list[str]:
        errors = []
        for name in (
            "system_id",
            "system_version",
            "model_id",
            "configuration_digest",
            "toolchain_digest",
            "environment_digest",
            "submission_digest",
            "adapter_version",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{name} is required")
        for name in (
            "configuration_digest",
            "toolchain_digest",
            "environment_digest",
            "submission_digest",
        ):
            if not _valid_digest(getattr(self, name)):
                errors.append(f"{name} must be a lowercase SHA-256 digest")
        return sorted(set(errors))


@dataclass(frozen=True)
class ResultRecord:
    result_id: str
    benchmark_digest: str
    submission_identity: str
    corpus_digest: str
    evaluator_digest: str
    score: float
    confidence_interval: tuple[float, float]
    status: ResultStatus
    provenance_identity: str
    cost: float | None = None
    latency_ms: float | None = None

    def validate(self) -> list[str]:
        errors: list[str] = []
        for name in (
            "result_id",
            "benchmark_digest",
            "submission_identity",
            "corpus_digest",
            "evaluator_digest",
            "provenance_identity",
        ):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{name} is required")
        for name in (
            "benchmark_digest",
            "corpus_digest",
            "evaluator_digest",
        ):
            if not _valid_digest(getattr(self, name)):
                errors.append(f"{name} must be a lowercase SHA-256 digest")
        if not _valid_digest(self.submission_identity):
            errors.append("submission_identity must be a lowercase SHA-256 digest")
        if not _valid_digest(self.provenance_identity):
            errors.append("provenance_identity must be a lowercase SHA-256 digest")
        if not isinstance(self.status, ResultStatus):
            errors.append("status must be a declared ResultStatus")
        if (
            not isinstance(self.score, (int, float))
            or isinstance(self.score, bool)
            or not math.isfinite(self.score)
            or not 0.0 <= self.score <= 1.0
        ):
            errors.append("score must be a finite numeric value within [0,1]")

        interval = self.confidence_interval
        if not isinstance(interval, (tuple, list)) or len(interval) != 2:
            errors.append("confidence interval must contain two finite numeric values")
        elif any(
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            for value in interval
        ):
            errors.append("confidence interval must contain two finite numeric values")
        else:
            low, high = interval
            if not 0.0 <= low <= high <= 1.0:
                errors.append("confidence interval must be ordered and within [0,1]")

        if self.cost is not None and (
            not isinstance(self.cost, (int, float))
            or isinstance(self.cost, bool)
            or not math.isfinite(self.cost)
            or self.cost < 0
        ):
            errors.append("cost must be a finite non-negative value")
        if self.latency_ms is not None and (
            not isinstance(self.latency_ms, (int, float))
            or isinstance(self.latency_ms, bool)
            or not math.isfinite(self.latency_ms)
            or self.latency_ms < 0
        ):
            errors.append("latency_ms must be a finite non-negative value")
        return sorted(set(errors))


@dataclass(frozen=True)
class ProvenanceEdge:
    source: str
    target: str
    relation: str
    digest: str
    actor: str


def provenance_gate(edges: list[ProvenanceEdge]) -> dict:
    errors: list[str] = []
    if not isinstance(edges, list) or not edges:
        return {
            "phase": "21",
            "status": "FAIL",
            "edge_count": 0 if not isinstance(edges, list) else len(edges),
            "errors": ["provenance graph must contain at least one edge"],
            "attestation_model": "content-addressed",
            "automatic_release_authority": False,
        }

    valid_edges: list[ProvenanceEdge] = []
    for index, edge in enumerate(edges, start=1):
        if not isinstance(edge, ProvenanceEdge):
            errors.append(f"edge-{index}: provenance edge must be a ProvenanceEdge")
            continue
        if not all(
            isinstance(value, str) and value.strip()
            for value in (edge.source, edge.target, edge.relation, edge.actor)
        ):
            errors.append("provenance edges require non-empty source, target, relation, and actor")
            continue
        if not _valid_digest(edge.digest):
            errors.append("provenance edge digest must be a lowercase SHA-256 digest")
            continue
        if edge.source == edge.target:
            errors.append("provenance edge source and target must differ")
            continue
        valid_edges.append(edge)

    keys = {(edge.source, edge.target, edge.relation) for edge in valid_edges}
    if len(keys) != len(valid_edges):
        errors.append("duplicate provenance edge")

    adjacency: dict[str, set[str]] = {}
    undirected: dict[str, set[str]] = {}
    for edge in valid_edges:
        adjacency.setdefault(edge.source, set()).add(edge.target)
        undirected.setdefault(edge.source, set()).add(edge.target)
        undirected.setdefault(edge.target, set()).add(edge.source)

    visiting: set[str] = set()
    visited: set[str] = set()

    def has_cycle(node: str) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        if any(has_cycle(target) for target in adjacency.get(node, set())):
            return True
        visiting.remove(node)
        visited.add(node)
        return False

    if any(has_cycle(node) for node in adjacency):
        errors.append("provenance graph must be acyclic")

    if undirected:
        start = next(iter(undirected))
        connected: set[str] = set()
        pending = [start]
        while pending:
            node = pending.pop()
            if node in connected:
                continue
            connected.add(node)
            pending.extend(undirected.get(node, set()) - connected)
        if connected != set(undirected):
            errors.append("provenance graph must be connected")

    return {
        "phase": "21",
        "status": "PASS" if valid_edges and not errors else "FAIL",
        "edge_count": len(edges),
        "errors": sorted(set(errors)),
        "attestation_model": "content-addressed",
        "automatic_release_authority": False,
    }


def transition_allowed(current: Lifecycle, target: Lifecycle) -> bool:
    return target in _ALLOWED_TRANSITIONS[current]


def governance_transition(
    current: Lifecycle,
    target: Lifecycle,
    human_approved: bool = False,
) -> dict:
    allowed = transition_allowed(current, target)
    approval_targets = {
        Lifecycle.CERTIFIED,
        Lifecycle.RELEASED,
        Lifecycle.DEPRECATED,
        Lifecycle.RETIRED,
    }
    if target in approval_targets and not human_approved:
        allowed = False
    return {
        "from": current.value,
        "to": target.value,
        "allowed": allowed,
        "human_approval_required": target in approval_targets,
    }
