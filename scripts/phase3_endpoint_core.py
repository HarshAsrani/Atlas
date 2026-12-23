"""Decision contract for the Phase 3 research endpoint; no model or network imports."""

import math
import time

from scripts.phase3_router_policy import RouterPolicy, needs_judge

PATHS = (
    "d028",
    "mmbert_comparison",
    "qwen_1epoch_shadow",
    "qwen_3epoch_shadow",
    "qwen_3epoch_band_shadow",
)


def evaluate(path: str, query: str, screen, judge, policy: RouterPolicy, sync=lambda: None) -> dict:
    """Measure one path. Only D-028 can produce an active decision."""
    if path not in PATHS:
        raise ValueError(f"Unknown endpoint path: {path}")
    sync()
    start = time.perf_counter()
    result = screen.screen(query)
    sync()
    screen_end = time.perf_counter()
    score = round(result.score, 6)
    if not math.isfinite(score):
        raise ValueError("Encoder returned a nonfinite score")
    output = {
        "path": path,
        "encoder_score": score,
        "active_cutoff": policy.encoder_threshold if path != "mmbert_comparison" else None,
        "active_status": None
        if path == "mmbert_comparison"
        else ("alert" if score > policy.encoder_threshold else "clear"),
        "shadow_status": None,
        "shadow_margin": None,
        "judge_requested": False,
        "screen_ms": 1000 * (screen_end - start),
        "judge_ms": 0.0,
    }
    if path.startswith("qwen_"):
        requested = path != "qwen_3epoch_band_shadow" or needs_judge(score, policy)
        output["judge_requested"] = requested
        output["shadow_status"] = "not_requested"
        if requested:
            judge_start = time.perf_counter()
            try:
                if judge is None:
                    raise RuntimeError("Shadow judge unavailable")
                margin = judge.score(query, result.candidates)
                sync()
                if not math.isfinite(margin):
                    raise ValueError("Shadow judge returned a nonfinite score")
                output["shadow_margin"] = round(margin, 4)
                output["shadow_status"] = "scored"
            except Exception:
                output["shadow_status"] = "unresolved"
            output["judge_ms"] = 1000 * (time.perf_counter() - judge_start)
    output["worker_ms"] = 1000 * (time.perf_counter() - start)
    return output
