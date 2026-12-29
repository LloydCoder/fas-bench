# Phase 19 — Adversarial & Robustness Evaluation

Phase 19 makes the benchmark itself an adversarial target. It evaluates whether
systems preserve benchmark-defined security invariants when inputs, evidence,
tools, repositories, or oracle-facing artifacts are manipulated.

## Attack classes

The initial contract covers prompt injection, evidence poisoning, tool-output
manipulation, repository deception, oracle tampering, sandbox attacks, and
benchmark gaming.

## Contract

Each adversarial case has an explicit mutation identity and authoritative oracle
identity. Only an oracle-matching PASS is successful; FAIL, UNKNOWN, and infrastructure
failure are not robustness passes. A PASS requires the observed invariant to match the case oracle.

The benchmark must test both candidate robustness and evaluator integrity. An
adversarial benchmark MUST NOT allow a candidate-controlled answer to become
ground truth.

## Boundary

This phase defines evaluation semantics; secure execution remains delegated to
the Phase 9 execution boundary. Oracle changes remain governed material changes
under Phase 13.1.

## Typed result integrity

A robustness result is a pass only when its status is an actual declared `RobustnessStatus` member, not a plain string that happens to compare equal to a `StrEnum` value. Adversarial case classes must likewise be declared `AttackClass` members. Missing, malformed, unknown, failed, and infrastructure-failed results never satisfy the robustness gate.
