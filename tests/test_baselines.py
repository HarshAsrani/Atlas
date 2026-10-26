import pytest

from atlas.baselines import jaro_winkler_scores, screening_list

SEEDS = [
    {
        "name": "Sergey IVANOV",
        "aliases": ["Сергей ИВАНОВ", "Serge Ivanoff"],
        "weak_aliases": ["Serj"],
    },
    {"name": "ACME, S.A.", "aliases": [], "weak_aliases": []},
    {"name": "sergey ivanov", "aliases": [], "weak_aliases": []},
]


def test_screening_list_has_primary_names_and_strong_aliases_but_not_weak_ones():
    assert screening_list(SEEDS) == ["acme s a", "serge ivanoff", "sergey ivanov", "сергей иванов"]


def test_primary_only_list_is_the_ablation():
    assert screening_list(SEEDS, include_aliases=False) == ["acme s a", "sergey ivanov"]


def test_a_listed_alias_matches_only_when_aliases_are_in_the_list():
    q = ["Сергей Иванов"]
    assert jaro_winkler_scores(q, screening_list(SEEDS)) == [1.0]
    assert jaro_winkler_scores(q, screening_list(SEEDS, include_aliases=False))[0] < 0.5


def test_exact_match_scores_one_whatever_the_case_or_punctuation():
    names = screening_list(SEEDS)
    assert jaro_winkler_scores(["SERGEY IVANOV", "Acme S.A"], names) == [1.0, 1.0]


def test_score_is_the_best_match_and_matches_the_textbook_value():
    assert jaro_winkler_scores(["MARHTA"], ["martha", "zzz"])[0] == pytest.approx(0.9611, abs=1e-4)


def test_unrelated_names_score_low():
    assert jaro_winkler_scores(["Qwxz"], screening_list(SEEDS))[0] < 0.5


def test_preprocess_is_applied_to_the_list_and_token_set_ignores_word_order():
    from atlas.baselines import token_set_scores

    seeds = [{"name": "Ser​gey IVANOV", "aliases": [], "weak_aliases": []}]
    assert screening_list(seeds, preprocess=lambda t: t.replace("​", "")) == ["sergey ivanov"]
    assert token_set_scores(["IVANOV sergey"], ["sergey ivanov"]) == [1.0]
    assert token_set_scores(["ivanov"], ["sergey ivanov"]) == [1.0]  # a subset scores 1.0: ties
