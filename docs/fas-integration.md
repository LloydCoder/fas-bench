# Pinned FAS integration

FAS-Bench consumes FAS output only through the versioned, independent adapter in
`fas_bench.integrations.fas_adapter`. The adapter has no FAS runtime import and
treats the CLI artifact as untrusted candidate input.

## Pinned execution

The `Pinned FAS Integration` workflow checks out the exact FAS commit recorded
in `.github/workflows/pinned-fas-integration.yml`, runs the real
`fas analyze --format json` CLI against a deterministic fixture, captures the
raw JSON bytes, and passes those bytes to the adapter. The FAS CLI emits a
`benchmark_projection` containing its projection schema version, analysis and
snapshot identifiers, status, findings, package version, and exact build
commit.

## Lossless adaptation policy

The currently supported FAS output state is `PARTIAL` with no findings and no
verification result. The adapter maps that state to a FAS-Bench submission
whose verdict is `UNKNOWN` with reason `INSUFFICIENT_EVIDENCE`. Claims,
findings, evidence, attack paths, and impact remain empty. The adapter records
the raw artifact SHA-256 and both repository commits.

The adapter does not infer or synthesize security conclusions. It rejects
unsupported analysis states, incompatible projection versions, missing or
mismatched provenance, duplicate finding identifiers, findings without
supporting evidence, and any non-empty finding set that cannot be mapped with
the referenced evidence objects and structured claims. Such artifacts require
a richer FAS export contract before they can be adapted losslessly.

## Independent evaluation

The adapted submission is validated using the FAS-Bench submission schema and
semantic validator, then evaluated by the independent FAS-Bench evaluator.
An explicit abstention is evaluated as `NO_FINDING_SUBMITTED` /
`FINDING_MISSING`; the evaluator never fabricates a finding. The submitted
`UNKNOWN` verdict is compared against the authoritative case verdict and is
not automatically treated as correct or supported.

This integration therefore verifies real pinned execution, artifact
provenance, lossless adaptation, independent schema validation, and independent
evaluation without creating a runtime dependency from FAS-Bench to FAS.
