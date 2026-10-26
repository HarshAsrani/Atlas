import pytest

from atlas.stats import (
    alerts_per_10k,
    bootstrap_diff,
    bootstrap_recall,
    ci,
    latency_ci,
    percentile,
    precision_at_prevalence,
    recall_at_fpr,
    threshold_at_fpr,
)

NEG = [i / 100 for i in range(100)]  # 0.00 .. 0.99, one negative per hundredth


def test_threshold_lets_through_at_most_fpr_of_the_negatives():
    thr = threshold_at_fpr(NEG, 0.05)
    assert sum(n > thr for n in NEG) == 5
    assert threshold_at_fpr(NEG, 0.0) == 0.99  # nothing may be flagged: only above the maximum


def test_recall_at_fpr_counts_positives_strictly_above_the_threshold():
    pos = [0.5, 0.96, 0.97, 0.98, 0.99, 1.0]  # threshold at 5% is 0.94
    assert recall_at_fpr(pos, NEG, 0.05) == pytest.approx(5 / 6)
    assert recall_at_fpr([0.1, 0.2], NEG, 0.05) == 0.0


def test_ties_with_the_threshold_are_not_flagged():
    assert recall_at_fpr([0.5, 0.5], [0.5] * 100, 0.01) == 0.0


def test_precision_and_alerts_at_a_stated_prevalence():
    assert precision_at_prevalence(0.9, 0.01, 0.001) == pytest.approx(0.0827, abs=1e-4)
    assert precision_at_prevalence(0.0, 0.0, 0.5) == 0.0
    assert alerts_per_10k(0.9, 0.01, 0.001) == pytest.approx(108.9)


def test_ci_is_the_percentile_interval():
    assert ci(list(range(100)), 0.95) == (2, 97)


def test_bootstrap_is_reproducible_and_depends_on_seed():
    pos = [0.9, 0.95, 0.4, 0.99, 0.2, 0.97, 0.98, 0.6]
    ids = [str(i) for i in range(8)]
    neg_ids = [str(i) for i in range(100)]
    a = bootstrap_recall(pos, ids, NEG, neg_ids, 0.05, n_boot=50, seed=0)
    assert a == bootstrap_recall(pos, ids, NEG, neg_ids, 0.05, n_boot=50, seed=0)
    assert a != bootstrap_recall(pos, ids, NEG, neg_ids, 0.05, n_boot=50, seed=1)
    assert all(0 <= x <= 1 for x in a)


def test_clusters_are_resampled_whole():
    # Every positive shares one cluster: a replicate is all-or-nothing, never a fraction.
    pos = [0.99] * 10
    reps = bootstrap_recall(pos, ["same"] * 10, NEG, [str(i) for i in range(100)], 0.05, 200)
    assert set(reps) <= {0.0, 1.0}
    mixed = [0.99] * 5 + [0.0] * 5  # two clusters, one caught, one missed
    ids = ["hit"] * 5 + ["miss"] * 5
    reps = bootstrap_recall(mixed, ids, NEG, [str(i) for i in range(100)], 0.05, 200)
    assert set(reps) <= {0.0, 0.5, 1.0} and 0.5 in reps  # never a fraction of a cluster


def test_paired_difference_is_zero_for_identical_systems_and_positive_for_a_better_one():
    pos = [0.5 + i / 100 for i in range(40)]
    ids = [str(i) for i in range(40)]
    neg_ids = [str(i) for i in range(100)]
    same = bootstrap_diff(pos, pos, ids, NEG, NEG, neg_ids, 0.05, 100)
    assert set(same) == {0.0}
    better = [1.0] * 40  # catches everything, same negatives
    diffs = bootstrap_diff(better, pos, ids, NEG, NEG, neg_ids, 0.05, 100)
    assert ci(diffs)[0] > 0


def test_latency_percentile_and_ci():
    samples = [float(i) for i in range(1, 101)]
    assert percentile(samples, 0.99) == 99.0 and percentile(samples, 0.5) == 50.0
    point, lo, hi = latency_ci(samples, 0.99, n_boot=200)
    assert point == 99.0 and lo <= point <= hi
    assert latency_ci(samples, 0.99, n_boot=200) == (point, lo, hi)


def test_ties_at_the_threshold_split_strict_and_randomized_recall():
    from atlas.stats import recall_at_fpr_ties

    neg = [0.5] * 100  # every negative ties at the threshold
    pos = [0.5] * 10 + [0.9] * 10
    strict, randomized = recall_at_fpr_ties(pos, neg, 0.05)
    assert strict == 0.5  # only the 0.9s are above the threshold
    assert randomized == pytest.approx(0.5 + 0.5 * 0.05)  # 5% of the tied positives are flagged
    s2, r2 = recall_at_fpr_ties([0.99, 0.2], NEG, 0.05)
    assert s2 == r2 == 0.5  # no ties at the threshold: the two agree
