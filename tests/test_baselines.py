import pytest

from atlas.baselines import jaro_winkler_scores, screening_list

SEEDS = [{"name": "Sergey IVANOV"}, {"name": "ACME, S.A."}, {"name": "sergey ivanov"}]


def test_screening_list_is_normalized_deduplicated_and_sorted():
    assert screening_list(SEEDS) == ["acme s a", "sergey ivanov"]


def test_exact_match_scores_one_whatever_the_case_or_punctuation():
    names = screening_list(SEEDS)
    assert jaro_winkler_scores(["SERGEY IVANOV", "Acme S.A"], names) == [1.0, 1.0]


def test_score_is_the_best_match_and_matches_the_textbook_value():
    assert jaro_winkler_scores(["MARHTA"], ["martha", "zzz"])[0] == pytest.approx(0.9611, abs=1e-4)


def test_unrelated_names_score_low():
    assert jaro_winkler_scores(["Qwxz"], screening_list(SEEDS))[0] < 0.5
