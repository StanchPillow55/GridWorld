from backend.app.lab.counterfactual import chronic0003_line7_noop_swap, judge_swap


def test_zero_loading_delta_does_not_hide_a_survival_change():
    outcome, delta, survival_changed = judge_swap(
        original_steps=8,
        substituted_steps=3,
        original_survived=True,
        substituted_survived=False,
        original_peak=1.0282,
        substituted_peak=1.0282,
    )
    assert delta == 0.0
    assert survival_changed is True
    assert outcome == "causal_candidate"


def test_ineffective_swap_is_not_called_exogenous_collapse():
    outcome, _delta, survival_changed = judge_swap(
        original_steps=3,
        substituted_steps=3,
        original_survived=False,
        substituted_survived=False,
        original_peak=1.1,
        substituted_peak=1.1,
    )
    assert survival_changed is False
    assert outcome == "unexplained_by_single_action"


def test_chronic0003_line7_noop_swap_causes_failure():
    result = chronic0003_line7_noop_swap()
    assert result.is_positive_control is True
    assert result.original_action_id == "A4"
    assert result.substituted_action_id == "A0"
    assert result.original_survival_steps == 8
    assert result.substituted_survival_steps < result.original_survival_steps
    assert result.survival_changed is True
    assert result.outcome == "causal_candidate"
    assert result.later_actions_invalid == 0
