from fas_bench.scenarios import (
    EnvironmentSnapshot,
    EvaluationScenario,
    EventKind,
    InteractionEvent,
    scenario_gate,
)


def scenario(events=(), max_turns=4):
    env = EnvironmentSnapshot("env-1", "linux", "a" * 64, "b" * 64, "c" * 64, "DENY")
    return EvaluationScenario("S-1", "1.0", "d" * 64, env, tuple(events), max_turns)


def event(sequence=0, environment_id="env-1", kind=EventKind.OBSERVATION, turn=0):
    return InteractionEvent(sequence, kind, "agent", "e" * 64, environment_id, turn)


def test_scenario_identity_is_stable():
    assert scenario().identity() == scenario().identity()


def test_events_must_be_contiguous():
    assert scenario_gate([scenario((event(sequence=1),))])["status"] == "FAIL"


def test_environment_identity_is_bound_to_events():
    assert scenario_gate([scenario((event(environment_id="other"),))])["status"] == "FAIL"


def test_invalid_environment_digest_fails_closed():
    env = EnvironmentSnapshot("env-1", "linux", "sha256:image", "b" * 64, "c" * 64, "DENY")
    invalid = EvaluationScenario("S-1", "1.0", "d" * 64, env, (), 4)
    assert scenario_gate([invalid])["status"] == "FAIL"


def test_multiple_events_can_share_a_turn():
    valid = scenario(tuple(event(sequence=i) for i in range(5)))
    assert scenario_gate([valid])["status"] == "PASS"



def test_non_event_records_are_rejected_without_raising():
    outcome = scenario_gate([scenario((None,))])
    assert outcome["status"] == "FAIL"
    assert any("event record must be an InteractionEvent" in error for error in outcome["errors"])


def test_valid_scenario_passes():
    assert scenario_gate([scenario((event(),))])["status"] == "PASS"


def test_event_turn_is_bounded():
    assert scenario_gate([scenario((event(turn=4),))])["status"] == "FAIL"


def test_event_kind_must_be_declared_enum():
    outcome = scenario_gate([scenario((event(kind="OBSERVATION"),))])
    assert outcome["status"] == "FAIL"
    assert any("kind must be a declared EventKind" in error for error in outcome["errors"])


def test_max_turns_must_be_non_boolean_positive_integer():
    for value in (True, 1.5, "4", 0):
        assert scenario_gate([scenario(max_turns=value)])["status"] == "FAIL"


def test_event_sequence_and_turn_must_be_non_boolean_integers():
    for sequence, turn in ((True, 0), (0, True), (0.5, 0), (0, 0.5)):
        assert scenario_gate([scenario((event(sequence=sequence, turn=turn),))])["status"] == "FAIL"
