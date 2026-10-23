"""Power check for the Gate 2 primary comparison (D-008, GATES.md).

Question: with the planned design (n_pos positives, n_neg negatives, recall at 1% FPR, paired
cluster bootstrap), how large must the gain of system B over A be to be detected, i.e. for the
95% interval of recall(B) - recall(A) to sit above 0 in 80% of studies?

Simulation: draw n_pos / n_neg scores with replacement from a pilot (the dev prototype), treat
each draw as its own cluster, and build B from A by flipping pairs at random: misses become hits
and hits become misses, so that on average gain - loss = delta and gain + loss = `discordant` (the
share of positives on which the two systems disagree). Paired power depends on that share, so it
is a stated input, estimated from two real matchers (scripts/power_check.py), not a free choice.
"""

from atlas.seeds import rng_for
from atlas.stats import bootstrap_diff, ci, threshold_at_fpr

HIT, MISS = 2.0, -1.0  # scores above / below every pilot score


def simulate_power(
    pos: list[float],
    neg: list[float],
    delta: float,
    discordant: float,
    n_pos: int,
    n_neg: int,
    fpr: float = 0.01,
    n_sims: int = 100,
    n_boot: int = 200,
    seed: int = 0,
) -> float:
    """Share of simulated studies where the interval's lower bound for B - A is above 0."""
    discordant = max(discordant, delta)  # cannot gain delta with fewer disagreements
    pos_ids, neg_ids = [f"p{i}" for i in range(n_pos)], [f"n{i}" for i in range(n_neg)]
    wins = 0
    for s in range(n_sims):
        rng = rng_for(seed, f"sim{s}|{delta}|{discordant}", "power")
        a = rng.choices(pos, k=n_pos)
        n = rng.choices(neg, k=n_neg)
        thr = threshold_at_fpr(n, fpr)
        misses = [i for i, x in enumerate(a) if x <= thr]
        hits = [i for i, x in enumerate(a) if x > thr]
        # Expected net gain is delta: losses are capped by the hits there are, gains follow the
        # losses (too few misses to gain from simulates a smaller effect: conservative). Each
        # pair flips on its own, so the observed gap varies between studies as it would in life;
        # a fixed number of flips would make it exactly delta every time and overstate power.
        loss = min((discordant - delta) / 2 * n_pos, len(hits))
        gain = loss + delta * n_pos
        p_loss = loss / len(hits) if hits else 0.0
        p_gain = min(1.0, gain / len(misses)) if misses else 0.0
        b = list(a)
        for i in misses:
            if rng.random() < p_gain:
                b[i] = HIT
        for i in hits:
            if rng.random() < p_loss:
                b[i] = MISS
        diffs = bootstrap_diff(b, a, pos_ids, n, n, neg_ids, fpr, n_boot, seed=s)
        wins += ci(diffs)[0] > 0
    return wins / n_sims


def minimum_detectable_effect(
    pos: list[float],
    neg: list[float],
    discordant: float,
    n_pos: int,
    n_neg: int,
    target: float = 0.8,
    max_points: int = 30,
    **kw,
) -> tuple[int | None, dict[int, float]]:
    """Smallest whole number of recall points with power >= target (bisection), and the powers
    tried. None if even `max_points` is not enough. Assumes power rises with the gain."""
    tried: dict[int, float] = {}

    def power(points: int) -> float:
        if points not in tried:
            tried[points] = simulate_power(pos, neg, points / 100, discordant, n_pos, n_neg, **kw)
        return tried[points]

    if power(max_points) < target:
        return None, tried
    lo, hi = 0, max_points  # power(lo) < target <= power(hi)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if power(mid) >= target else (mid, hi)
    return hi, tried
