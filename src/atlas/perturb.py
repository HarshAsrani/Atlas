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


# --- legal forms (organizations) --------------------------------------------------------------
# Hard-coded groups of interchangeable ways to write a legal form / filler word. Chosen from
# what is common in the list (counts of org names ending in these: Limited 1054, Ltd 870,
# Company 820, CV 445, LLC 406, SA 225, Inc 133, OOO 132, Co 120, Corporation 86) and from
# alias pairs that differ only in this word (limited/ltd 55, company/co 36, ooo/llc 14...).
# Rules for a group: members are written the way they appear in names; matching ignores case,
# dots and trailing commas (so "L.L.C." and "LLC" are the same key); a swap may only change
# the writing, never the legal type (LLC and Ltd are NOT in one group: different entity types).
# shortcut: hand-picked list, add a group when the coverage report shows a common one missing.
LEGAL_FORM_GROUPS = [
    ["Limited", "Ltd", "Ltd."],
    ["Company", "Co", "Co."],
    ["Corporation", "Corp", "Corp."],
    ["Incorporated", "Inc", "Inc."],
    ["Limited Liability Company", "LLC", "L.L.C.", "OOO"],  # OOO = Russian LLC, seen in data
    ["Joint Stock Company", "JSC"],
    ["Public Joint Stock Company", "PJSC"],
    ["Public Limited Company", "PLC"],
    ["Private Limited", "Pvt Ltd", "Pvt. Ltd."],
    ["Anonim Sirketi", "A.S.", "AS"],  # Turkish joint-stock company
    ["S.A. de C.V.", "SA de CV"],  # Mexican, very common (443 names)
    ["S.A.", "SA"],
    ["&", "and"],  # "Smith & Co" <-> "Smith and Co"
    ["Pte Ltd", "Pte. Ltd."],
    ["Sdn Bhd", "Sdn. Bhd."],
    ["de C.V.", "de CV"],
    # Forms with only ONE writing: they cannot be swapped, but they must be recognised so
    # that `partial` can DROP them ("Acme GmbH" ~ "Acme": absence of a legal word still matches).
    *[[f] for f in ("GmbH", "AG", "KG", "SAS", "SARL", "SRL", "SpA", "BV", "NV", "Ltda")],
    *[[f] for f in ("FZE", "FZCO", "DMCC", "SAL", "EOOD", "OOD", "AO", "CV")],
]


def _key(phrase: str) -> tuple[str, ...]:
    """Normalise a phrase for matching: lowercase, no dots, no trailing commas, per token."""
    return tuple(t.lower().replace(".", "").rstrip(",") for t in phrase.split())


# (normalised phrase) -> group; longest phrases are tried first so that "Limited Liability
# Company" is matched whole instead of its inner word "Company".
_FORM_TO_GROUP = {_key(m): g for g in LEGAL_FORM_GROUPS for m in g}
_MAX_LEN = max(len(k) for k in _FORM_TO_GROUP)


def legal_form_spans(tokens: list[str]) -> list[tuple[int, int, list[str]]]:
    """All non-overlapping (start, end, group) places in `tokens` holding a legal form."""
    spans, i = [], 0
    while i < len(tokens):
        for n in range(min(_MAX_LEN, len(tokens) - i), 0, -1):
            group = _FORM_TO_GROUP.get(_key(" ".join(tokens[i : i + n])))
            if group:
                spans.append((i, i + n, group))
                i += n - 1
                break
        i += 1
    return spans


def swap_legal_form(seed: dict, rng) -> tuple[str, str] | None:
    """Rewrite one legal form in an organization name as an equivalent (Limited -> Ltd)."""
    tokens = seed["name"].split()
    spans = [sp for sp in legal_form_spans(tokens) if len(sp[2]) > 1]  # need an alternative
    if not spans:
        return None
    start, end, group = rng.choice(spans)
    old = " ".join(tokens[start:end])
    comma = "," if old.endswith(",") else ""  # keep "Co., Ltd" style commas
    old = old.rstrip(",")
    new = rng.choice([m for m in group if m.lower() != old.lower()])
    if old.isupper():  # LIMITED -> LTD, not Ltd
        new = new.upper()
    return " ".join(tokens[:start] + [new + comma] + tokens[end:]), f"legal form {old!r}->{new!r}"


# --- spelling_variant -------------------------------------------------------------------------
# Rewrite rules for plausible alternate Latin spellings of a PERSON's name (organizations use
# the legal-form table above). Each rule is
# (regex, replacement) and is applied once, to one token, one rule at a time. Case-insensitive;
# an ALL-CAPS token gets an ALL-CAPS replacement.
#   ANY_TOKEN_RULES: safe on given names and surnames.
#   GIVEN_NAME_RULES: only on the FIRST token. Dropping a final "a" (Rama -> Ram) and
#   ia <-> ie (Valeria/Valerie) are real given-name variations but would damage surnames.
#   The reverse Ram -> Rama is deliberately NOT a rule: it makes non-names (Dmitry -> Dmitrya).
#   Such pairs should come from listed aliases instead (decision: Day 9 review).
#   shortcut: first token = given name is wrong for e.g. Chinese/Korean order;
#   fine for the Slavic/Latin/Arabic/Indian names that dominate the list.
# These rules are not applied to organizations: they contain ordinary words ("Group",
# "Trading") where such rewrites would produce non-words.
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
        return swap_legal_form(seed, rng)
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
