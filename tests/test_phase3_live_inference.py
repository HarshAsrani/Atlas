"""Guard the new live path against score-rule drift and silent fallback changes."""

import numpy as np
import pytest
from scripts import phase3_live_inference as live
from scripts.phase3_router_policy import RouterPolicy

torch = pytest.importorskip("torch")


def test_encoder_uses_frozen_fusion_rule_and_cosine_shortlist(monkeypatch):
    class Model:
        config = type("Config", (), {"hidden_size": 2})()

    monkeypatch.setattr(live, "load", lambda *_: (object(), Model(), "cpu"))

    def fake_encode(_tok, _model, texts, _device):
        if len(texts) == 2:
            return torch.tensor([[1.0, 0.0], [0.0, 1.0]])
        return torch.tensor([[1.0, 0.0]])

    monkeypatch.setattr(live, "encode", fake_encode)
    monkeypatch.setattr(
        live.process,
        "cdist",
        lambda *_args, **kwargs: (
            np.array([[20, 100]], dtype=np.uint8) if kwargs["dtype"] == np.uint8 else None
        ),
    )
    result = live.EncoderScreen("fake", ["first", "second"], "cpu").screen("query")
    assert result.score == 0.8  # max(.75*1+.25*.2, .75*0+.25*1)
    assert result.candidates == ("first", "second")


def test_router_requests_judge_only_in_band_and_unresolved_on_failure():
    class Screen:
        def __init__(self):
            self.score = 0.8

        def screen(self, _query):
            return live.ScreenResult(self.score, ("candidate",))

    class Judge:
        calls = 0

        def score(self, _query, _candidates):
            self.calls += 1
            return 10.0

    screen, judge = Screen(), Judge()
    policy = RouterPolicy(0.8, 0.1, 4.0)
    assert live.routed_result("name", screen, judge, policy).status == "alert"
    assert judge.calls == 1
    screen.score = 0.4
    assert live.routed_result("name", screen, judge, policy).status == "clear"
    assert judge.calls == 1
    screen.score = 0.8
    assert live.routed_result("name", screen, None, policy).status == "unresolved"


def test_router_uses_saved_score_precision_at_judge_cutoff():
    class Screen:
        def screen(self, _query):
            return live.ScreenResult(0.8, ("candidate",))

    class Judge:
        def score(self, _query, _candidates):
            return 4.60614

    policy = RouterPolicy(0.8, 0.1, 4.6061)
    assert live.routed_result("name", Screen(), Judge(), policy).status == "clear"


def test_router_returns_unresolved_when_judge_raises():
    class Screen:
        def screen(self, _query):
            return live.ScreenResult(0.8, ("candidate",))

    class Judge:
        def score(self, _query, _candidates):
            raise RuntimeError("judge unavailable")

    decision = live.routed_result("name", Screen(), Judge(), RouterPolicy(0.8, 0.1, 4.0))
    assert (decision.status, decision.source) == ("unresolved", "judge_unavailable")
