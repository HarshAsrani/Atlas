from atlas.tokstudy import script_of, token_stats


class FakeTok:
    unk_token_id = 0

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(c) % 7 for c in text.replace(" ", "")]}

    def decode(self, ids):
        return "�" if ids == [3] else "x"


def test_script_of_uses_the_majority_script():
    assert script_of("Sergey Ivanov") == "LATIN"
    assert script_of("Сергей Иванов") == "CYRILLIC"
    assert script_of("张伟") == "HAN"
    assert script_of("Sergeй") == "LATIN"
    assert script_of("1234") == "NONE"


def test_token_stats_counts_unknown_and_broken_pieces():
    s = token_stats(FakeTok(), "ab cd")
    assert s["tokens"] == 4 and s["tokens_per_word"] == 2.0
    assert s["broken"] == sum(i in (0, 3) for i in s["ids"])
