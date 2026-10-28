"""Arm A3 (D-027): late fusion of encoder cosine and token-set similarity, per listed name."""

import numpy as np


def fused_best(cos: np.ndarray, ts: np.ndarray, weights: list[float]) -> dict[float, np.ndarray]:
    """For each weight w, the per-query best over listed names (axis 1) of (1 - w) cos + w ts.

    `cos` and `ts` are queries x names and refer to the same names in the same order."""
    return {w: ((1 - w) * cos + w * ts).max(axis=1) for w in weights}
