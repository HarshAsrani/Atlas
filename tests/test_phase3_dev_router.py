import pytest
from scripts.phase3_dev_router import band_radius, judge_cutoff
from scripts.phase3_router_policy import RouterPolicy, decide, needs_judge


def test_router_respects_band_and_strict_judge_cutoff():
    policy = RouterPolicy(0.5, 0.1, 0.5)
    assert decide(0.8, None, policy).status == "alert"
    assert decide(0.2, None, policy).status == "clear"
    assert decide(0.5, 0.5, policy).status == "clear"
    assert decide(0.5, 0.6, policy).status == "alert"
    assert needs_judge(0.5, policy)
    assert not needs_judge(0.8, policy)


def test_missing_judge_is_explicitly_unresolved():
    policy = RouterPolicy(0.5, 0.1, 0.5)
    decision = decide(0.5, None, policy)
    assert (decision.status, decision.source, decision.judge_requested) == (
        "unresolved",
        "judge_unavailable",
        True,
    )
    assert decide(0.5, float("nan"), policy).status == "unresolved"
    with pytest.raises(ValueError, match="nonnegative"):
        RouterPolicy(0.5, -0.1, 0.5)


def test_judge_budget_and_balanced_band():
    cutoff, flag_all = judge_cutoff([0.9, 0.8, 0.8, 0.1], 1)
    assert (cutoff, flag_all) == (0.8, False)
    assert sum(score > cutoff for score in [0.9, 0.8, 0.8, 0.1]) == 1
    assert judge_cutoff([0.9, 0.8], 2) == (None, True)
    assert band_radius([0.4, 0.6], [0.2, 0.8], 0.5, 0.5) == pytest.approx(0.1)
