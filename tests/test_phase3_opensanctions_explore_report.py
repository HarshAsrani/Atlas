"""Checks for the exploratory pairwise metric rules."""

from unittest.mock import patch

from scripts import phase3_opensanctions_explore_report as analysis


def test_tie_aware_auc_counts_cross_class_ties():
    assert analysis.tie_aware_auc([True, True, False, False], [1, 0, 1, 0]) == (0.5, 2)


def test_paired_group_bootstrap_keeps_clear_and_reversed_rankings():
    rows = []
    for stratum, count in (("person", 750), ("organization", 250)):
        for label in ("positive", "negative"):
            rows.extend(
                {
                    "stratum": stratum,
                    "upstream_judgement": label,
                    "name_group_id": f"{stratum}:{label}:{index}",
                }
                for index in range(count)
            )
    clear = [float(row["upstream_judgement"] == "positive") for row in rows]
    with patch.object(analysis, "BOOTSTRAPS", 10):
        result = analysis.report(
            rows, {"d028_encoder": clear, "reversed": [-value for value in clear]}
        )
    for stratum in ("person", "organization"):
        methods = result["by_stratum"][stratum]["methods"]
        assert methods["d028_encoder"]["tie_aware_auroc"] == 1.0
        assert methods["reversed"]["tie_aware_auroc"] == 0.0
        assert methods["reversed"]["minus_d028_cluster_bootstrap_95_ci"] == [-1.0, -1.0]
