"""Evaluation statistics (D-007, D-008, GATES.md). Pure Python, no numpy.

Headline metric: recall at a fixed false-positive rate, the FPR measured on the negatives panel.
Uncertainty: cluster bootstrap, resampling whole clusters (seed entities), never single pairs.
Differences between two systems use the SAME resampled clusters (paired).
A score is "flagged" when it is strictly greater than the threshold.
"""

import heapq
import math
import random

from atlas.seeds import rng_for


def threshold_at_fpr(neg: list[float], fpr: float) -> float:
    """The score a name must exceed to be flagged, so at most `fpr` of `neg` are flagged."""
    allowed = int(fpr * len(neg))  # negatives that may sit above the threshold
    return heapq.nlargest(allowed + 1, neg)[-1]


def recall_at_fpr(pos: list[float], neg: list[float], fpr: float = 0.01) -> float:
    """Share of positives flagged at the threshold that flags at most `fpr` of the negatives."""
    thr = threshold_at_fpr(neg, fpr)
    return sum(p > thr for p in pos) / len(pos)


def recall_at_fpr_ties(
    pos: list[float], neg: list[float], fpr: float = 0.01
) -> tuple[float, float]:
    """(strict, randomized) recall at `fpr`. Strict flags only scores above the threshold, so ties
    at the threshold are left unflagged (the conservative number used everywhere). Randomized
    flags tied scores at random so exactly `fpr` of the negatives are flagged (the fair ROC point).
    They differ only when scores tie at the threshold: D-015 watch item 1."""
    thr = threshold_at_fpr(neg, fpr)
    allowed = int(fpr * len(neg))
    above_n, tied_n = sum(x > thr for x in neg), sum(x == thr for x in neg)
    above_p, tied_p = sum(x > thr for x in pos), sum(x == thr for x in pos)
    share = (allowed - above_n) / tied_n if tied_n else 0.0
    return above_p / len(pos), (above_p + share * tied_p) / len(pos)


def precision_at_prevalence(tpr: float, fpr: float, prevalence: float) -> float:
    """precision = TPR*pi / (TPR*pi + FPR*(1-pi)); 0 if nothing is flagged."""
    flagged = tpr * prevalence + fpr * (1 - prevalence)
    return tpr * prevalence / flagged if flagged else 0.0


def alerts_per_10k(tpr: float, fpr: float, prevalence: float) -> float:
    """Alerts raised per 10,000 names screened at the stated prevalence."""
    return 10_000 * (tpr * prevalence + fpr * (1 - prevalence))


def ci(values: list[float], level: float = 0.95) -> tuple[float, float]:
    """Percentile interval of bootstrap replicates."""
    v = sorted(values)
    tail = (1 - level) / 2
    return v[int(tail * len(v))], v[min(len(v) - 1, int((1 - tail) * len(v)))]


def _groups(ids: list[str], *cols: list[float]) -> list[list[tuple]]:
    """Rows grouped by cluster id: one list per cluster, each row the cols' values."""
    out: dict[str, list[tuple]] = {}
    for row in zip(ids, *cols, strict=True):
        out.setdefault(row[0], []).append(row[1:])
    return list(out.values())


def _resample(groups: list[list[tuple]], rng: random.Random) -> list[tuple]:
    """Draw as many clusters as there are, with replacement, and flatten them into rows."""
    return [row for g in rng.choices(groups, k=len(groups)) for row in g]


def bootstrap_recall(
    pos: list[float],
    pos_ids: list[str],
    neg: list[float],
    neg_ids: list[str],
    fpr: float = 0.01,
    n_boot: int = 1000,
    seed: int = 0,
) -> list[float]:
    """Recall-at-FPR replicates; positives and negatives are resampled by cluster, separately."""
    pg, ng = _groups(pos_ids, pos), _groups(neg_ids, neg)
    rng = rng_for(seed, "bootstrap", "recall")
    return [
        recall_at_fpr([r[0] for r in _resample(pg, rng)], [r[0] for r in _resample(ng, rng)], fpr)
        for _ in range(n_boot)
    ]


def bootstrap_diff(
    pos_a: list[float],
    pos_b: list[float],
    pos_ids: list[str],
    neg_a: list[float],
    neg_b: list[float],
    neg_ids: list[str],
    fpr: float = 0.01,
    n_boot: int = 1000,
    seed: int = 0,
) -> list[float]:
    """Paired replicates of recall(A) - recall(B): both systems see the same resampled clusters."""
    pg, ng = _groups(pos_ids, pos_a, pos_b), _groups(neg_ids, neg_a, neg_b)
    rng = rng_for(seed, "bootstrap", "diff")
    out = []
    for _ in range(n_boot):
        p, n = _resample(pg, rng), _resample(ng, rng)
        a = recall_at_fpr([r[0] for r in p], [r[0] for r in n], fpr)
        b = recall_at_fpr([r[1] for r in p], [r[1] for r in n], fpr)
        out.append(a - b)
    return out


def percentile(samples: list[float], q: float) -> float:
    """Nearest-rank percentile, q in (0, 1]: q=0.99 is the p99."""
    v = sorted(samples)
    return v[math.ceil(q * len(v)) - 1]


def latency_ci(
    samples: list[float], q: float = 0.99, n_boot: int = 1000, seed: int = 0, level: float = 0.95
) -> tuple[float, float, float]:
    """(point, low, high) of a latency percentile; requests are resampled one by one."""
    rng = rng_for(seed, "bootstrap", "latency")
    reps = [percentile(rng.choices(samples, k=len(samples)), q) for _ in range(n_boot)]
    lo, hi = ci(reps, level)
    return percentile(samples, q), lo, hi


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k successes out of n (exact enough for the small gold slice)."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)
