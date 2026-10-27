from atlas.evalio import dropped_negatives, load_scores, read_rows


def test_dropped_negatives_by_confidence(tmp_path):
    f = tmp_path / "labels.csv"
    f.write_text(
        "name_id,same_entity,confidence\n"
        "a,yes,high\nb,yes,owner\nc,yes,low\nd,no,high\ne,yes,medium\n"
    )
    assert dropped_negatives(f, "high") == {"a", "b"}
    assert dropped_negatives(f, "all") == {"a", "b", "c"}
    assert dropped_negatives(f, "none") == set()


def test_load_scores(tmp_path):
    (tmp_path / "dev_scores_x.csv").write_text("id,score\np1,0.5\np2,1\n")
    assert load_scores(tmp_path, "dev", "x") == {"p1": 0.5, "p2": 1.0}
    assert read_rows(tmp_path / "dev_scores_x.csv")[0]["id"] == "p1"
