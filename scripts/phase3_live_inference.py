"""Live Phase 3 screening paths. This is new code; frozen scorers stay unchanged."""

from dataclasses import dataclass

import numpy as np
from rapidfuzz import fuzz, process
from scripts.phase3_router_policy import RouterPolicy, decide, needs_judge

from atlas.attacks import normalize
from atlas.encoder import encode, load
from atlas.seeds import norm_key


@dataclass(frozen=True)
class ScreenResult:
    score: float
    candidates: tuple[str, ...]


class EncoderScreen:
    """The D-028/mmBERT whole-list w=.25 rule, with a cosine top-five shortlist."""

    def __init__(self, checkpoint: str, listed: list[str], device: str = "cuda") -> None:
        self.listed = listed
        self.list_keys = [norm_key(normalize(name)) for name in listed]
        self.tok, self.model, self.device = load(checkpoint, device)
        self.list_vecs = encode(
            self.tok, self.model, [normalize(name).casefold() for name in listed], device
        )

    def screen(self, query: str) -> ScreenResult:
        vec = encode(self.tok, self.model, [normalize(query).casefold()], self.device)
        similarities = vec @ self.list_vecs.T
        cos = similarities.numpy()
        # The frozen scorer requests uint8: RapidFuzz rounds to integer before division.
        token_set = (
            process.cdist(
                [norm_key(normalize(query))],
                self.list_keys,
                scorer=fuzz.token_set_ratio,
                dtype=np.uint8,
                workers=2,
            )
            / 100
        )
        fused = 0.75 * cos + 0.25 * token_set
        top = self.list_vecs.shape[0]
        candidate_idx = similarities.topk(min(5, top), dim=1).indices[0]
        return ScreenResult(float(fused.max()), tuple(self.listed[int(i)] for i in candidate_idx))


class QwenJudge:
    def __init__(self, base: str, adapter: str, revision: str, device: str = "cuda") -> None:
        from atlas.judge import load_local

        self.tok, self.model, self.device = load_local(base, device, adapter, revision)

    def score(self, query: str, candidates: tuple[str, ...]) -> float:
        from atlas.judge import local_scores

        pairs = [(query, candidate) for candidate in candidates]
        return max(local_scores(pairs, self.tok, self.model, self.device))


def decide_screened(
    query: str, result: ScreenResult, judge: QwenJudge | None, policy: RouterPolicy
):
    """Apply the saved policy to one live encoder result."""
    # The dev thresholds were fitted to six-decimal encoder and four-decimal judge CSVs.
    encoder_score = round(result.score, 6)
    if not needs_judge(encoder_score, policy):
        return decide(encoder_score, None, policy)
    if judge is None:
        return decide(encoder_score, None, policy)
    try:
        score = round(judge.score(query, result.candidates), 4)
    except Exception:
        return decide(encoder_score, None, policy)
    return decide(encoder_score, score, policy)


def routed_result(query: str, screen: EncoderScreen, judge: QwenJudge | None, policy: RouterPolicy):
    return decide_screened(query, screen.screen(query), judge, policy)
