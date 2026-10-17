"""Perturbation functions: turn a seed list entry into a query name (see
docs/week2/PERTURBATION_TAXONOMY.md for the category definitions).

Day 9 covers: exact, transliteration, spelling_variant. Day 10 adds the rest.

Shared contract, so the pair builder can treat every category the same way:
    perturb(seed, rng) -> (query, detail) | None
  * `seed` is a dict from `seeds.load_seeds`.
  * `rng` comes from `seeds.rng_for`; the function uses it for ALL randomness.
  * `detail` is a short string saying what was done (stored in the pair, used in the datasheet).
  * None means "this entry cannot produce this category" (e.g. no non-Latin alias).
"""

import re
import unicodedata
from difflib import SequenceMatcher


def is_latin(text: str) -> bool:
    """True if every letter in `text` is a Latin letter (digits/punctuation are ignored)."""
    return all(unicodedata.name(c, "").startswith("LATIN") for c in text if c.isalpha())


def exact(seed: dict, rng) -> tuple[str, str]:
    """Primary name, unchanged apart from case (taxonomy: 'ignoring case and whitespace only')."""
    detail, f = rng.choice([("same", str), ("upper", str.upper), ("lower", str.lower)])
    return f(seed["name"]), detail


def transliteration(seed: dict, rng) -> tuple[str, str] | None:
    """A listed alias written in a different script (Cyrillic, Arabic, CJK...) than the Latin name.

    shortcut: only uses aliases the list already contains (no generated transliterations)
    and only the non-Latin -> Latin-name direction; upgrade if too few entries qualify.
    """
    if not is_latin(seed["name"]):
        return None  # the list-side name must be Latin for a script change to mean anything
    options = sorted(a for a in seed["aliases"] if not is_latin(a))
    return (rng.choice(options), "listed non-Latin alias") if options else None


# --- spelling_variant -------------------------------------------------------------------------
# Rewrite rules for plausible alternate Latin spellings of a PERSON's name. Each rule is
# (regex, replacement) and is applied once, to one token, one rule at a time. Case-insensitive;
# an ALL-CAPS token gets an ALL-CAPS replacement.
#   ANY_TOKEN_RULES: safe on given names and surnames.
#   GIVEN_NAME_RULES: only on the FIRST token. Adding/dropping a final "a" is a real variation
#   for given names (Ram/Rama, Valerie/Valeria) but would turn surnames into non-names
#   (Smith -> Smitha). shortcut: first token = given name is wrong for e.g. Chinese/Korean
#   order; fine for the Slavic/Latin/Arabic/Indian names that dominate the list.
# Not applied to organizations: they contain ordinary words ("Group", "Trading") where such
# rewrites would produce non-words.
ANY_TOKEN_RULES = [
    ("ey", "ei"),
    ("ei", "ey"),  # Sergey <-> Sergei
    (r"ay\b", "ai"),
    (r"ai\b", "ay"),
    (r"a\b", "ah"),  # Fatima -> Fatimah
    ("oh", "uh"),
    ("uh", "oh"),  # Mohammed <-> Muhammed
    (r"ov\b", "off"),
    (r"off\b", "ov"),  # Ivanov <-> Ivanoff
    ("kh", "h"),
    ("ou", "u"),  # Khan -> Han
]
GIVEN_NAME_RULES = [
    (r"(?<=[^aeiou])a\b", ""),  # Rama -> Ram
    (r"(?<=[^aeiou\W])$", "a"),  # Ram -> Rama ($ = end of token)
    (r"ia\b", "ie"),
    (r"ie\b", "ia"),  # Valeria <-> Valerie
]
# An alias counts as a "listed spelling variant" if it is the same length in tokens and
# at least this similar to the name (so nicknames/other names are excluded). 0.9 is a
# judgement call (0.85 let in unrelated spellings; checked by eye on a 7-per-band sample).
# Known leak: organization aliases that only swap a legal suffix (LTD/LIMITED) also pass;
# catch these in the 50-pair gold-slice review. Inspect scripts/perturb_coverage.py output.
ALIAS_MIN_SIMILARITY = 0.9


def spelling_variant(seed: dict, rng) -> tuple[str, str] | None:
    """Alternate Latin spelling: a near-identical listed alias if one exists, else a rule rewrite.

    Real listed variants are preferred over generated ones (they are real-world evidence).
    """
    name = seed["name"]
    if not is_latin(name):
        return None
    tokens = name.split()
    low = name.lower()
    listed = sorted(
        a
        for a in seed["aliases"]
        if is_latin(a)
        and a.lower() != low
        and len(a.split()) == len(tokens)
        and SequenceMatcher(None, a.lower(), low).ratio() >= ALIAS_MIN_SIMILARITY
    )
    if listed:
        return rng.choice(listed), "listed alias"
    if seed["schema"] != "Person":
        return None
    # Every (token position, rule) that changes something; pick one uniformly.
    options = [
        (i, pat, rep)
        for i, t in enumerate(tokens)
        for pat, rep in ANY_TOKEN_RULES + (GIVEN_NAME_RULES if i == 0 else [])
        if len(t) > 2 and re.search(pat, t, re.I)
    ]
    if not options:
        return None
    i, pat, rep = rng.choice(options)
    t = tokens[i]
    new = re.sub(pat, rep.upper() if t.isupper() else rep, t, count=1, flags=re.I)
    tokens[i] = new
    return " ".join(tokens), f"rule {pat!r}->{rep!r} on token {i}"


CATEGORIES = {
    "exact": exact,
    "transliteration": transliteration,
    "spelling_variant": spelling_variant,
}
