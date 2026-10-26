"""Perturbation functions: turn a seed list entry into a query name (see
docs/week2/PERTURBATION_TAXONOMY.md for the category definitions).

Day 9: exact, transliteration, spelling_variant. Day 11: alias, typo, partial, common_name_fp.

Shared contract, so the pair builder can treat every category the same way:
    perturb(seed, rng) -> (query, detail) | None
  * `seed` is a dict from `seeds.load_seeds`.
  * `rng` comes from `seeds.rng_for`; the function uses it for ALL randomness.
  * `detail` is a short string saying what was done (stored in the pair, used in the datasheet).
  * None means "this entry cannot produce this category" (e.g. no non-Latin alias).
common_name_fp needs every listed name, so it is built once with `make_common_name_fp(seeds)`.
"""

import re
import string
import unicodedata
from difflib import SequenceMatcher

from atlas.seeds import norm_key


def is_latin(text: str) -> bool:
    """True if every letter in `text` is a Latin letter (digits/punctuation are ignored)."""
    return all(unicodedata.name(c, "").startswith("LATIN") for c in text if c.isalpha())


def _one_script(text: str) -> bool:
    """True if all letters of `text` come from one Unicode script."""
    return len({unicodedata.name(c).split()[0] for c in text if c.isalpha()}) == 1


def exact(seed: dict, rng) -> tuple[str, str]:
    """Primary name, unchanged apart from case (taxonomy: 'ignoring case and whitespace only')."""
    detail, f = rng.choice([("same", str), ("upper", str.upper), ("lower", str.lower)])
    return f(seed["name"]), detail


def transliteration(seed: dict, rng) -> tuple[str, str] | None:
    """The primary name written in another script (Cyrillic, Arabic, CJK...), as OFAC lists it.

    Only translations OFAC files under the primary name count (`native_names`), so the pair is
    the same name by the list's own grouping. A native-script alias of a different name is
    `native_alias`. For organizations this is often a translation of meaning (legal-form words),
    not letter-for-letter: report persons and organizations separately.
    Mixed-script strings are skipped: in the source they are homoglyph noise (Day 10 review).
    shortcut: only uses names the list already contains (no generated transliterations)
    and only the non-Latin -> Latin-name direction; upgrade if too few entries qualify.
    """
    if not is_latin(seed["name"]):
        return None  # the list-side name must be Latin for a script change to mean anything
    options = sorted(a for a in seed["native_names"] if _one_script(a))
    return (rng.choice(options), "primary name in another script") if options else None


def native_alias(seed: dict, rng) -> tuple[str, str] | None:
    """A listed strong alias in another script that OFAC files apart from the primary name.

    Unlike `transliteration`, the alias can be a different name (another given name, a trade
    name): the label is "listed alias of this entity", nothing about spelling. Weak aliases
    are left out (D-007).
    """
    if not is_latin(seed["name"]):
        return None
    own = set(seed["native_names"])
    options = sorted(
        a for a in seed["aliases"] if not is_latin(a) and _one_script(a) and a not in own
    )
    return (rng.choice(options), "listed alias in another script") if options else None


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
    # Needs a writing with a different key: "INC" -> "INC." would change nothing (Day 10 review).
    spans = [sp for sp in legal_form_spans(tokens) if len({_key(m) for m in sp[2]}) > 1]
    if not spans:
        return None
    start, end, group = rng.choice(spans)
    old = " ".join(tokens[start:end])
    comma = "," if old.endswith(",") else ""  # keep "Co., Ltd" style commas
    old = old.rstrip(",")
    new = rng.choice([m for m in group if _key(m) != _key(old)])
    if old.isupper():  # LIMITED -> LTD, not Ltd
        new = new.upper()
    return " ".join(tokens[:start] + [new + comma] + tokens[end:]), f"legal form {old!r}->{new!r}"


# --- spelling_variant -------------------------------------------------------------------------
# Rewrite rules for plausible alternate Latin spellings of a PERSON's name (organizations use
# the legal-form table above). Each rule is (regex, replacement) and is applied once, to one
# token, one rule at a time. Case-insensitive; the replacement keeps the case of the match.
#   ANY_TOKEN_RULES: applied to any token (given names and surnames).
#   GIVEN_NAME_RULES: only to the given-name tokens (the First Name part, see _given_count).
#   A final "a" is a given-name ending (Fatima -> Fatimah, Rama -> Ram) but not a surname one:
#   CASANOVA must not become CASANOVAH (Day 10 review).
#   The reverse Ram -> Rama is deliberately NOT a rule: it makes non-names (Dmitry -> Dmitrya).
#   Such pairs should come from listed aliases instead (decision: Day 9 review).
#   shortcut: Latin names only; given-name tokens come from name_parts, so names without a
#   First Name part fall back to the first token; wrong for e.g. Chinese/Korean order.
# These rules are not applied to organizations: they contain ordinary words ("Group",
# "Trading") where such rewrites would produce non-words.
ANY_TOKEN_RULES = [
    ("ey", "ei"),
    ("ei", "ey"),  # Sergey <-> Sergei
    (r"ay\b", "ai"),
    (r"ai\b", "ay"),
    # Mohammed <-> Muhammed only: "John" -> "Juhn" and "Mohan" -> "Muhan" are not names (Day 11)
    (r"^moh(?=am)", "muh"),
    (r"^muh(?=am)", "moh"),
    (r"ov\b", "off"),
    (r"off\b", "ov"),  # Ivanov <-> Ivanoff
    ("kh", "h"),
    ("ou", "u"),  # Khan -> Han
]
GIVEN_NAME_RULES = [
    (r"a\b", "ah"),  # Fatima -> Fatimah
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


def _is_respelling(alias: str, name: str) -> bool:
    """True if `alias` is the same name written differently (same token count, very similar)."""
    return (
        len(alias.split()) == len(name.split())
        and SequenceMatcher(None, alias.lower(), name.lower()).ratio() >= ALIAS_MIN_SIMILARITY
    )


def _given_count(seed: dict) -> int:
    """How many leading tokens of the primary name are the given name (1 if unknown)."""
    tokens = seed["name"].split()
    first = next((v.split() for t, v in seed["name_parts"] if t == "First Name"), [])
    return len(first) if first and tokens[: len(first)] == first else 1


def _match_case(matched: str, rep: str) -> str:
    """Write `rep` in the case of the matched text: 'Kh' -> 'H', 'KH' -> 'H', 'kh' -> 'h'."""
    if matched.isupper():
        return rep.upper()
    if matched[:1].isupper():
        return rep[:1].upper() + rep[1:]
    return rep


def spelling_variant(seed: dict, rng) -> tuple[str, str] | None:
    """Alternate Latin spelling: a near-identical listed alias if one exists, else a rule rewrite.

    Real listed variants are preferred over generated ones (they are real-world evidence).
    """
    name = seed["name"]
    if not is_latin(name):
        return None
    tokens = name.split()
    listed = sorted(
        a
        for a in seed["aliases"]
        if is_latin(a) and a.lower() != name.lower() and _is_respelling(a, name)
    )
    if listed:
        return rng.choice(listed), "listed alias"
    if seed["schema"] != "Person":
        return swap_legal_form(seed, rng)
    given = _given_count(seed)
    # Every (token position, rule) that changes something; pick one uniformly.
    options = [
        (i, pat, rep)
        for i, t in enumerate(tokens)
        for pat, rep in ANY_TOKEN_RULES + (GIVEN_NAME_RULES if i < given else [])
        if len(t) > 2 and re.search(pat, t, re.I)
    ]
    if not options:
        return None
    i, pat, rep = rng.choice(options)
    tokens[i] = re.sub(pat, lambda m: _match_case(m.group(0), rep), tokens[i], count=1, flags=re.I)
    return " ".join(tokens), f"rule {pat!r}->{rep!r} on token {i}"


# --- alias ------------------------------------------------------------------------------------
def alias(seed: dict, rng) -> tuple[str, str] | None:
    """A listed Latin alias that is a different name, not the primary name respelled.

    Complements spelling_variant: a listed alias is either a respelling (that category) or this.
    """
    name = seed["name"]
    options = sorted(a for a in seed["aliases"] if is_latin(a) and not _is_respelling(a, name))
    return (rng.choice(options), "listed alias, different name") if options else None


# --- typo -------------------------------------------------------------------------------------
# shortcut: neighbours are the keys next to each other on one row only (no staggered rows).
KEYBOARD_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm"]


def _neighbour(c: str, rng) -> str:
    """A key next to `c` on its row, same case; any Latin letter if `c` is on no row."""
    for row in KEYBOARD_ROWS:
        i = row.find(c.lower())
        if i != -1:
            out = rng.choice([row[j] for j in (i - 1, i + 1) if 0 <= j < len(row)])
            return out.upper() if c.isupper() else out
    return rng.choice(string.ascii_lowercase)


def typo(seed: dict, rng) -> tuple[str, str] | None:
    """One or two keystroke errors on the primary name: swap, drop, double or wrong key.

    Edits are capped at about 15% of the characters; the first letter is left alone in half the
    pairs. Names shorter than 5 characters are skipped (taxonomy).
    """
    name = seed["name"]
    if len(name) < 5 or not is_latin(name):
        return None
    chars = list(name)
    keep_first = rng.random() < 0.5
    max_edits = max(1, int(0.15 * len(name)))
    ops = []
    for _ in range(min(rng.choice([1, 2]), max_edits)):
        spots = [i for i, c in enumerate(chars) if c.isalpha() and not (keep_first and i == 0)]
        if not spots:
            break
        i = rng.choice(spots)
        op = rng.choice(["swap", "drop", "double", "wrong key"])
        if op == "swap" and i + 1 < len(chars) and chars[i + 1].isalpha():
            chars[i], chars[i + 1] = chars[i + 1], chars[i]
        elif op == "drop":
            del chars[i]
        elif op == "wrong key":
            chars[i] = _neighbour(chars[i], rng)
        else:  # "double", and the fallback for a swap with no letter after it
            chars.insert(i, chars[i])
            op = "double"
        ops.append(op)
    query = "".join(chars)
    if not ops or query == name:
        return None
    return query, f"{len(ops)} edit(s): {', '.join(ops)}"


# --- partial ----------------------------------------------------------------------------------
MIDDLE_TYPES = ("Middle Name", "Patronymic", "Matronymic")


def _without(tokens: list[str], words: list[str]) -> list[str] | None:
    """`tokens` with the first run equal to `words` removed, or None if that run is absent."""
    n = len(words)
    for i in range(len(tokens) - n + 1):
        if tokens[i : i + n] == words:
            return tokens[:i] + tokens[i + n :]
    return None


def partial(seed: dict, rng) -> tuple[str, str] | None:
    """The name with one part dropped or reordered, still identifying the entity.

    Persons: drop a middle name or patronymic/matronymic (keeping at least two tokens), or write
    'Surname, Given'. Organizations: drop one legal form or '&'/'and'.
    """
    tokens = seed["name"].split()
    options = []
    if seed["schema"] == "Person":
        given = next((v.split() for t, v in seed["name_parts"] if t == "First Name"), [])
        for t, v in seed["name_parts"]:
            if t in MIDDLE_TYPES:
                rest = _without(tokens, v.split())
                if rest and len(rest) >= 2:
                    options.append((" ".join(rest), f"dropped {t}"))
        if given and tokens[: len(given)] == given and len(tokens) > len(given):
            family = tokens[len(given) :]
            options.append((f"{' '.join(family)}, {' '.join(given)}", "reordered"))
    else:
        for start, end, _ in legal_form_spans(tokens):
            rest = tokens[:start] + tokens[end:]
            if rest:
                dropped = " ".join(tokens[start:end])
                options.append((" ".join(rest).rstrip(","), f"dropped legal form {dropped!r}"))
    return rng.choice(options) if options else None


# --- common_name_fp ---------------------------------------------------------------------------
def make_common_name_fp(seeds: list[dict]):
    """Build the common_name_fp generator for a whole list (it needs every surname).

    Persons only: a seed's given name with a surname from another listed person. The query is
    never the seed's own name or alias; if another entry has the same name, `collisions` says so.
    shortcut: organizations get no common_name_fp query (the taxonomy's generic-word example);
    add them when the pair builder needs more label-0 pairs.
    """
    surnames = sorted(
        {
            v
            for s in seeds
            if s["schema"] == "Person"
            for t, v in s["name_parts"]
            if t == "Last Name"
        }
    )

    def common_name_fp(seed: dict, rng) -> tuple[str, str] | None:
        given = next((v for t, v in seed["name_parts"] if t == "First Name"), None)
        if seed["schema"] != "Person" or given is None:
            return None
        own = {norm_key(t) for t in [seed["name"], *seed["aliases"], *seed["weak_aliases"]]}
        for _ in range(5):  # a draw can give back the seed's own surname; then draw again
            query = f"{given} {rng.choice(surnames)}"
            if norm_key(query) not in own:
                return query, "given name shared, surname from another entry"
        return None

    return common_name_fp


def collisions(index: dict[str, list[str]], query: str, seed_id: str) -> list[str]:
    """Other listed entries with the same normalized name or alias as `query` (flag, not drop)."""
    return [i for i in index.get(norm_key(query), []) if i != seed_id]


CATEGORIES = {
    "exact": exact,
    "transliteration": transliteration,
    "spelling_variant": spelling_variant,
    "alias": alias,
    "native_alias": native_alias,
    "typo": typo,
    "partial": partial,
}
