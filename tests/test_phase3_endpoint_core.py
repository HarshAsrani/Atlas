"""The live endpoint keeps D-028 active and every challenger diagnostic."""

from scripts.phase3_endpoint_core import PATHS, evaluate
from scripts.phase3_router_policy import RouterPolicy


class Screen:
    def __init__(self, score=0.8):
        self.score = score

    def screen(self, _query):
        return type("Result", (), {"score": self.score, "candidates": ("candidate",)})()


class Judge:
    calls = 0

    def score(self, _query, _candidates):
        self.calls += 1
        return 99.0


def test_challengers_never_change_active_decision():
    policy = RouterPolicy(0.8, 0.1, 4.6)
    for path in PATHS:
        judge = Judge()
        result = evaluate(path, "name", Screen(), judge, policy)
        assert result["active_status"] == (None if path == "mmbert_comparison" else "clear")
        assert result["shadow_margin"] == (99.0 if path.startswith("qwen_") else None)
    assert (
        evaluate("qwen_1epoch_shadow", "name", Screen(), None, policy)["shadow_status"]
        == "unresolved"
    )


def test_band_skips_judge_outside_fixed_radius():
    policy = RouterPolicy(0.8, 0.1, 4.6)
    judge = Judge()
    result = evaluate("qwen_3epoch_band_shadow", "name", Screen(0.5), judge, policy)
    assert (result["active_status"], result["shadow_status"], judge.calls) == (
        "clear",
        "not_requested",
        0,
    )
