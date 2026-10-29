import unicodedata

import pytest

from atlas.attacks import ATTACKS, HELD_OUT, ZERO_WIDTH, normalize
from atlas.seeds import rng_for

NAMES = [
    "Sergey Ivanov",
    "Mohammed Al-Rashid Hassan",
    "Hermes Alirio CASANOVA ORDONEZ",
    "Khalifa Muhammad Turki",
    "ACME TRADING CO LTD",
    "Bank of Alpha International",
    "Jose Maria Gonzalez Jr.",
]


def run(name, text, i=0):
    return ATTACKS[name](text, rng_for(i, text, "attack"))


def test_twelve_attacks_and_three_held_out_one_per_family():
    assert len(ATTACKS) == 12 and set(HELD_OUT) <= set(ATTACKS)
    assert HELD_OUT == ("homoglyph", "phonetic", "flooding")


@pytest.mark.parametrize("name", list(ATTACKS))
def test_every_attack_changes_what_it_returns_and_is_deterministic(name):
    hits = 0
    for text in NAMES:
        for i in range(5):
            out = run(name, text, i)
            if out:
                hits += 1
                attacked, detail = out
                assert attacked != text and detail
                assert out == run(name, text, i)
    assert hits > 0  # applies to at least some of the sample names


def test_attacks_return_none_when_there_is_nothing_to_attack():
    assert run("homoglyph", "1234") is None  # no Latin letters
    assert run("reorder", "Madonna") is None  # one token
    assert run("middle_truncation", "Sergey Ivanov") is None  # no middle
    assert run("inversion", "Madonna") is None
    assert run("affix_strip", "Sergey Ivanov") is None  # no affix
    assert run("translit_collapse", "Ivan Ali") is None  # no diacritic, digraph or long word


def test_homoglyph_uses_cyrillic_or_greek_and_keeps_the_rest():
    attacked, _ = run("homoglyph", "Sergey Ivanov")
    swapped = [c for c in attacked if c.isalpha() and not c.isascii()]
    assert swapped and all(unicodedata.name(c).split()[0] in ("CYRILLIC", "GREEK") for c in swapped)
    assert len(attacked) == len("Sergey Ivanov")


def test_zero_width_adds_only_invisible_characters():
    attacked, _ = run("zero_width", "Sergey Ivanov")
    assert "".join(c for c in attacked if c not in ZERO_WIDTH) == "Sergey Ivanov"
    assert 1 <= len(attacked) - len("Sergey Ivanov") <= 3


def test_structure_attacks():
    assert run("reorder", "John Smith")[0] in ("Smith John", "Smith, John")
    out = run("middle_truncation", "John Michael Smith")[0]
    assert out in ("John Smith", "John M. Smith")
    assert run("inversion", "John Michael Smith")[0] == "Smith Michael John"
    assert run("inversion", "Bank of Alpha")[0] == "Alpha Bank"
    assert run("affix_strip", "Mohammed Al-Rashid")[0] == "Mohammed Rashid"
    assert run("affix_strip", "ACME TRADING CO LTD")[0] in ("ACME TRADING LTD", "ACME TRADING CO")


def test_word_attacks():
    assert run("abbreviation", "Alpha International Trading Company")[0] == "Alpha Intl Trdg Co"
    assert run("abbreviation", "ALPHA TRADING COMPANY")[0] == "ALPHA TRDG CO"  # case kept
    assert run("abbreviation", "John Smith")[0] == "J. Smith"
    assert run("legal_suffix", "Acme")[0].startswith("Acme ")
    flooded = run("flooding", "Ivan Petrov")[0]
    assert "Ivan Petrov" in flooded and 4 <= len(flooded.split()) <= 6


def test_lossy_transliteration_and_phonetic_attacks():
    out = {run("translit_collapse", "M\u00fcller", i)[0] for i in range(20)}
    assert out <= {"Muller", "M\u00fcllr"} and "Muller" in out
    assert run("translit_collapse", "Shakhov")[0] in ("Sakov", "Shkhv")  # digraphs / vowels
    assert run("translit_collapse", "Mohammed", 3)[0] == "Mhmmd"  # the only option
    assert run("phonetic", "Philip Zack", 0)[0] != "Philip Zack"


def test_normalize_undoes_the_three_unicode_level_attacks():
    # the property that makes `normalize` a defence: attack, then normalize, gives the original back
    for name in ("zero_width", "unicode_norm", "homoglyph"):
        checked = 0
        for text in NAMES:
            for i in range(10):
                out = run(name, text, i)
                if out and "Jr." not in text:
                    assert normalize(out[0]) == text, (name, text, out[0])
                    checked += 1
        assert checked > 5


def test_normalize_leaves_genuine_text_alone():
    persian = "می‌خواهم"  # ZWNJ between Arabic letters is real spelling
    assert normalize(persian) == persian
    assert normalize("Сергей Иванов") == "Сергей Иванов"  # all-Cyrillic words are real words
    assert normalize("Ｓergey") == "Sergey" and normalize("Ser​gey") == "Sergey"
    assert normalize("Sеrgey") == "Sergey"  # mixed-script token: Cyrillic е folded to e


def test_normalize_survives_a_joiner_at_the_start_or_end():  # found by stacked attacks (D-027)
    assert normalize("\u200cabc") == "abc"
    assert normalize("abc\u200d") == "abc"
    assert normalize("\u0645\u200c") == "\u0645"  # Arabic letter then a trailing joiner
    assert normalize("\u200c") == ""
