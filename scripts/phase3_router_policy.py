"""Pure decision policy for a full-list encoder followed by an optional name judge."""

import math
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RouterPolicy:
    encoder_threshold: float
    radius: float
    judge_threshold: float | None
    judge_flags_all: bool = False

    def __post_init__(self) -> None:
        if not math.isfinite(self.encoder_threshold) or not math.isfinite(self.radius):
            raise ValueError("Encoder threshold and radius must be finite")
        if self.radius < 0:
            raise ValueError("Router radius must be nonnegative")
        if not self.judge_flags_all and (
            self.judge_threshold is None or not math.isfinite(self.judge_threshold)
        ):
            raise ValueError("A routed judge needs a finite threshold")


@dataclass(frozen=True)
class RouterDecision:
    status: Literal["alert", "clear", "unresolved"]
    source: Literal["encoder_high", "encoder_low", "judge", "judge_unavailable"]
    judge_requested: bool


def needs_judge(encoder_score: float, policy: RouterPolicy) -> bool:
    if not math.isfinite(encoder_score):
        raise ValueError("Encoder score must be finite")
    return (
        policy.encoder_threshold - policy.radius
        <= encoder_score
        <= policy.encoder_threshold + policy.radius
    )


def decide(encoder_score: float, judge_score: float | None, policy: RouterPolicy) -> RouterDecision:
    if not needs_judge(encoder_score, policy):
        if encoder_score > policy.encoder_threshold + policy.radius:
            return RouterDecision("alert", "encoder_high", False)
        return RouterDecision("clear", "encoder_low", False)
    if judge_score is None or not math.isfinite(judge_score):
        return RouterDecision("unresolved", "judge_unavailable", True)
    if policy.judge_flags_all or judge_score > policy.judge_threshold:
        return RouterDecision("alert", "judge", True)
    return RouterDecision("clear", "judge", True)
