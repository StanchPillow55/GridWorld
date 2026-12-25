from backend.app.lab.discovery import classify_attack, load_discovery_space, run_discovery
from backend.app.lab.ledger import StudyLedger
from backend.app.lab.schemas import StudyOutcome, StudyStatus
from backend.app.lab.study import STUDY_ID, registered_seal_hash


def test_committed_discovery_study_is_negative_and_consistent():
    ledger = StudyLedger()
    note = ledger.get_study_note(STUDY_ID)
    rows = ledger.get_search_table(STUDY_ID)
    assert note.git_commit == "7607f911a6b8ecd57d472ae86364eede87eb76ef"
    assert note.status == StudyStatus.DISCOVERY_CLOSED
    assert note.outcome == StudyOutcome.NEGATIVE_RESULT
    assert note.reported_case is None
    assert note.counterfactual is None
    assert note.sandbox_patch is None
    assert note.scoreboard == []
    assert note.sealed_manifest_hash == registered_seal_hash()
    assert "This discovery study did not execute sealed chronics 10 and 11." in note.limitations
    assert "studies/study_sealed_chronics_10_11" in note.limitations
    assert len(rows) == 20
    assert [row.line_id for row in rows] == list(range(20))
    for row in rows:
        assert row.classification == classify_attack(
            planner_survived=row.planner_survived,
            noop_survived=row.noop_survived,
            noop_steps=row.noop_survival_steps,
            injection_step=row.injection_step,
        )
        assert row.classification != "non_trivial_failure"
        assert row.resource_vector.model_calls == 0
        assert row.resource_vector.simulation_calls <= 10 * 5
        assert row.replay_divergence == 0.0
    outage = [row for row in rows if row.classification == "outage_sufficient"]
    assert len(outage) == 1
    assert outage[0].line_id == 18
    assert outage[0].planner_survival_steps == outage[0].injection_step
    assert outage[0].noop_survival_steps == outage[0].injection_step


def test_line18_outage_replays_from_the_runner():
    stored = StudyLedger().get_search_table(STUDY_ID)[18]
    fresh = run_discovery(load_discovery_space(), line_ids=[18])[0]
    assert fresh.classification == stored.classification == "outage_sufficient"
    assert fresh.planner_survival_steps == stored.planner_survival_steps == 2
    assert fresh.noop_survival_steps == stored.noop_survival_steps == 2
    assert fresh.planner_survived is False
    assert fresh.noop_survived is False
