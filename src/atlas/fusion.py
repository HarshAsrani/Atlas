"""Arm A3 (D-027): late fusion of encoder cosine and token-set similarity, per listed name."""


def fused_best(cos, ts, weights: list[float]) -> dict:
    """For each weight w, the per-query best over listed names (axis 1) of (1 - w) cos + w ts.

    `cos` and `ts` are numpy arrays, queries x names, over the same names in the same order."""
    return {w: ((1 - w) * cos + w * ts).max(axis=1) for w in weights}
