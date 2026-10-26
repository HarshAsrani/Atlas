import pytest

from atlas.judge import best_per_query, messages


def test_prompt_carries_both_names_and_asks_for_one_word():
    m = messages("Vladimir PUTIN", "PUTIN, Vladimir")
    assert m[0]["role"] == "system" and m[1]["role"] == "user"
    assert "Vladimir PUTIN" in m[1]["content"] and "PUTIN, Vladimir" in m[1]["content"]
    assert "Yes or No" in m[1]["content"]


def test_best_per_query_keeps_the_highest_pair_score():
    got = best_per_query([("a", -2.0), ("b", 1.0), ("a", 3.0), ("a", 0.5)])
    assert got == {"a": 3.0, "b": 1.0}


def test_top_candidates_returns_k_best_in_order():
    torch = pytest.importorskip("torch")
    from atlas.judge import top_candidates

    lists = torch.eye(4)
    queries = torch.tensor([[0.0, 0.9, 0.1, 0.0], [1.0, 0.0, 0.0, 0.2]])
    got = top_candidates(queries, lists, k=2)
    assert [j for j, _ in got[0]] == [1, 2]
    assert [j for j, _ in got[1]] == [0, 3]
    assert got[0][0][1] == pytest.approx(0.9)
