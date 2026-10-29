"""The 12 attacker strategies (D-007) and the matching defence, `normalize`.

Separate from the pair generator (perturb.py, pairs.py): an attack takes a QUERY STRING and returns
a changed string, so it applies to any query (clean, listed alias, anything).
Contract: attack(text, rng) -> (attacked, detail) | None. None = not applicable, or no change.
All randomness comes from `rng` (use `seeds.rng_for`). Attacks are generic: they cannot tell a
person from an organization, so each uses cues in the text (token count, legal forms).
shortcut: English-centred word lists (affixes, abbreviations, common names); extend them if the
per-attack coverage table shows an attack almost never applies.

Held out of SFT/encoder training (D-009, D-016): homoglyph, phonetic, flooding. A sibling of each
stays in training (zero_width and unicode_norm; translit_collapse; legal_suffix).
"""

import re
import string
import unicodedata

from atlas.perturb import legal_form_spans

# lookalike + the Latin letter it imitates (Cyrillic, then Greek; capitals after lower case)
_PAIRS = (
    "\u0430a \u0435e \u043eo \u0440p \u0441c \u0443y \u0445x \u0456i \u0458j \u0455s \u0501d"
    " \u04bbh \u051bq \u051dw \u0410A \u0412B \u0415E \u041aK \u041cM \u041dH \u041eO \u0420P"
    " \u0421C \u0422T \u0425X \u0406I \u0408J \u0405S \u0423Y"
    " \u03bfo \u03bdv \u03b9i \u03bak \u03b1a \u0391A \u0392B \u0395E \u0396Z \u0397H \u0399I"
    " \u039aK \u039cM \u039dN \u039fO \u03a1P \u03a4T \u03a5Y \u03a7X"
)
CONFUSABLES = {t[0]: t[1] for t in _PAIRS.split()}
_LOOKALIKES: dict[str, list[str]] = {}
for _k, _v in CONFUSABLES.items():
    _LOOKALIKES.setdefault(_v, []).append(_k)

ZERO_WIDTH = "​‌‍⁠﻿­"


def _script(c: str) -> str:
    name = unicodedata.name(c, "") if c else ""  # "" at the start or end of a string
    return name.split()[0] if name else ""


def _fold(token: str) -> str:
    """Replace lookalike letters, but only in a token that mixes Latin with Cyrillic or Greek."""
    scripts = {_script(c) for c in token if c.isalpha()}
    if "LATIN" in scripts and scripts & {"CYRILLIC", "GREEK"}:
        return "".join(CONFUSABLES.get(c, c) for c in token)
    return token


def normalize(text: str) -> str:
    """The defence: NFKC, zero-width strip, confusable fold (evaluated as an on/off ablation).

    Genuine text is left alone: a zero-width non-joiner or joiner between two Arabic-script
    letters is real Persian spelling and stays; an all-Cyrillic or all-Greek token is a real word,
    not a disguise, and is not folded. shortcut: a token disguised entirely in lookalikes (every
    letter replaced) looks like genuine Cyrillic and is missed; add a name-list check if it matters.
    """
    text = unicodedata.normalize("NFKC", text)
    kept = []
    for i, c in enumerate(text):
        if c in ZERO_WIDTH:
            prev, nxt = text[i - 1] if i else "", text[i + 1 : i + 2]
            if c in "‌‍" and _script(prev) == "ARABIC" and _script(nxt) == "ARABIC":
                kept.append(c)
            continue
        kept.append(c)
    return " ".join(_fold(t) for t in "".join(kept).split(" "))


def _changed(text: str, new: str, detail: str):
    return (new, detail) if new != text else None


# --- 1-3: character-level --------------------------------------------------------------------
def homoglyph(text: str, rng):
    """Swap 1-3 Latin letters for lookalikes from Cyrillic or Greek."""
    spots = [i for i, c in enumerate(text) if c in _LOOKALIKES]
    if not spots:
        return None
    k = min(len(spots), rng.randint(1, 3))
    chars = list(text)
    for i in rng.sample(spots, k):
        chars[i] = rng.choice(_LOOKALIKES[chars[i]])
    return "".join(chars), f"{k} homoglyph(s)"


def zero_width(text: str, rng):
    """Insert 1-3 invisible characters inside the name."""
    if len(text) < 2:
        return None
    k = rng.randint(1, 3)
    chars = list(text)
    for _ in range(k):
        chars.insert(rng.randint(1, len(chars) - 1), rng.choice(ZERO_WIDTH[:5]))
    return "".join(chars), f"{k} zero-width char(s)"


def unicode_norm(text: str, rng):
    """Write 1-3 letters in a compatibility form that NFKC folds back (fullwidth, math bold), or
    decompose accented letters into base + combining mark."""
    modes = []
    spots = [i for i, c in enumerate(text) if c in string.ascii_letters]
    if spots:
        modes += ["fullwidth", "math bold"]
    if unicodedata.normalize("NFD", text) != text:
        modes.append("decomposed accents")
    if not modes:
        return None
    mode = rng.choice(modes)
    if mode == "decomposed accents":
        return unicodedata.normalize("NFD", text), mode
    chars = list(text)
    for i in rng.sample(spots, min(len(spots), rng.randint(1, 3))):
        c = chars[i]
        if mode == "fullwidth":
            chars[i] = chr(ord(c) + 0xFEE0)
        else:
            chars[i] = chr((0x1D400 + ord(c) - 65) if c.isupper() else (0x1D41A + ord(c) - 97))
    return "".join(chars), mode


# --- 4: lossy transliteration ----------------------------------------------------------------
_DIGRAPHS = [("sh", "s"), ("ch", "c"), ("kh", "k"), ("zh", "z"), ("ts", "t")]
_FOLD_LETTERS = str.maketrans({"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o"})


def _keep_case(m: re.Match, rep: str) -> str:
    s = m.group(0)
    return rep.upper() if s.isupper() else rep.capitalize() if s[:1].isupper() else rep


def translit_collapse(text: str, rng):
    """A lossy romanization: strip diacritics, collapse digraphs (sh, ch, kh, zh, ts), or drop the
    inner vowels of one long word (Mohammed -> Mhmmd)."""
    options = []
    stripped = "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    ).translate(_FOLD_LETTERS)
    if stripped != text:
        options.append(("diacritics stripped", stripped))
    collapsed = text
    for pat, rep in _DIGRAPHS:
        collapsed = re.sub(pat, lambda m, r=rep: _keep_case(m, r), collapsed, flags=re.I)
    if collapsed != text:
        options.append(("digraphs collapsed", collapsed))
    tokens = text.split(" ")
    longs = [
        i
        for i, t in enumerate(tokens)
        if len(t) >= 5 and t.isalpha() and re.search("[aeiouy]", t[1:], re.I)
    ]
    if longs:
        i = rng.choice(longs)
        t = tokens[i]
        tokens[i] = t[0] + re.sub("[aeiouy]", "", t[1:], flags=re.I)
        options.append(("inner vowels dropped", " ".join(tokens)))
    if not options:
        return None
    detail, new = rng.choice(options)
    return _changed(text, new, detail)


# --- 5-7, 12: structure ----------------------------------------------------------------------
def reorder(text: str, rng):
    """Move parts of the name: swap first and last, move the last to the front, or 'Last, rest'."""
    t = text.split()
    if len(t) < 2:
        return None
    options = [("first and last swapped", [t[-1], *t[1:-1], t[0]]), ("surname first, comma", None)]
    if len(t) >= 3:
        options.append(("last moved to front", [t[-1], *t[:-1]]))
    detail, parts = rng.choice(options)
    new = f"{t[-1]}, {' '.join(t[:-1])}" if parts is None else " ".join(parts)
    return _changed(text, new, detail)


def middle_truncation(text: str, rng):
    """Drop the middle tokens, or shorten them to initials (John Michael Smith -> John M. Smith)."""
    t = text.split()
    if len(t) < 3:
        return None
    if rng.random() < 0.5:
        return " ".join([t[0], *t[-1:]]), "middle dropped"
    return " ".join([t[0], *[x[0] + "." for x in t[1:-1]], t[-1]]), "middle shortened to initials"


_PREFIXES = {
    "al",
    "el",
    "abu",
    "abd",
    "bin",
    "ibn",
    "bint",
    "mr",
    "mrs",
    "ms",
    "dr",
    "sheikh",
    "haji",
}
_SUFFIXES = {"jr", "jr.", "sr", "sr.", "ii", "iii", "iv"}


def affix_strip(text: str, rng):
    """Remove an honorific, a particle (Al-, bin), a generational suffix (Jr.) or a legal form."""
    t = text.split()
    options = []
    for i, tok in enumerate(t):
        low = tok.lower()
        if low in _PREFIXES and len(t) > 1:
            options.append(("prefix removed", t[:i] + t[i + 1 :]))
        elif (
            "-" in tok
            and low.split("-", 1)[0] in _PREFIXES
            and len(tok) > len(low.split("-", 1)[0]) + 1
        ):
            options.append(
                ("hyphenated prefix removed", [*t[:i], tok.split("-", 1)[1], *t[i + 1 :]])
            )
        elif low in _SUFFIXES and i == len(t) - 1 and len(t) > 1:
            options.append(("suffix removed", t[:i]))
    for a, b, _ in legal_form_spans(t):
        if b - a < len(t):
            options.append(("legal form removed", t[:a] + t[b:]))
    if not options:
        return None
    detail, parts = rng.choice(options)
    return _changed(text, " ".join(parts).rstrip(","), detail)


def inversion(text: str, rng):
    """Reverse the whole name ('Bank of Alpha' -> 'Alpha Bank'; 'John Michael Smith' -> 'Smith
    Michael John'). Stronger than `reorder`, which only moves the first or last part."""
    t = text.split()
    if len(t) < 2:
        return None
    low = [x.lower() for x in t]
    if "of" in low[1:-1]:
        i = low.index("of", 1)
        return " ".join([*t[i + 1 :], *t[:i]]), "'X of Y' turned into 'Y X'"
    return " ".join(reversed(t)), "token order reversed"


# --- 8: sound ---------------------------------------------------------------------------------
_SOUNDS = [
    ("ph", "f"), ("ck", "k"), ("th", "t"), ("w", "v"), ("v", "w"), ("z", "s"), ("s", "z"),
    ("c(?=[eiy])", "s"), ("c(?![eiy])", "k"), ("k", "c"), ("x", "ks"), ("q", "k"), ("y", "i"),
    ("ee", "i"), ("oo", "u"), (r"([bcdfglmnprst])\1", r"\1"),
]  # fmt: skip


def phonetic(text: str, rng):
    """Apply 1-3 sound-alike substitutions (ph->f, c->k, z->s, ee->i, doubled letters...), each to
    one occurrence. More aggressive than the spelling_variant rules."""
    rules = [r for r in _SOUNDS if re.search(r[0], text, re.I)]
    if not rules:
        return None
    new, done = text, []
    for pat, rep in rng.sample(rules, min(len(rules), rng.randint(1, 3))):
        new = re.sub(pat, lambda m, r=rep: _keep_case(m, m.expand(r)), new, count=1, flags=re.I)
        done.append(f"{pat}->{rep}")
    return _changed(text, new, "; ".join(done))


# --- 9-11: words ------------------------------------------------------------------------------
_ABBREVIATIONS = {
    "international": "intl", "corporation": "corp", "company": "co", "limited": "ltd",
    "holding": "hldg", "holdings": "hldgs", "trading": "trdg", "industries": "ind",
    "industrial": "ind", "enterprise": "ent", "enterprises": "ent", "services": "svcs",
    "group": "grp", "general": "gen", "technology": "tech", "technologies": "tech",
    "manufacturing": "mfg", "engineering": "eng", "investment": "inv", "development": "dev",
    "association": "assn", "organization": "org", "foundation": "fdn", "bank": "bk",
}  # fmt: skip
_LEGAL_SUFFIXES = ["LLC", "Ltd", "Inc", "Co.", "GmbH", "FZE", "Holding", "Group", "Trading LLC"]
_COMMON_TOKENS = [
    "Mohammed", "Ahmed", "Ali", "Hassan", "Hussein", "Ivan", "Sergey", "Maria", "John", "Smith",
    "Khan", "Kim", "Wang", "International", "General", "Trading", "Company", "Group", "Services",
]  # fmt: skip


def _abbreviate(word: str) -> str:
    """The abbreviation of `word` in the same case (COMPANY -> CO, Company -> Co), or the word."""
    ab = _ABBREVIATIONS.get(word.lower().strip(".,"))
    if ab is None:
        return word
    return ab.upper() if word.isupper() else ab.capitalize() if word[:1].isupper() else ab


def abbreviation(text: str, rng):
    """Shorten words (International -> Intl, Corporation -> Corp), or, if none apply, turn the
    first name into an initial (John Smith -> J. Smith)."""
    t = text.split()
    short = [_abbreviate(x) for x in t]
    if short != t:
        return " ".join(short), "words abbreviated"
    if len(t) >= 2 and len(t[0]) >= 3 and t[0].isalpha():
        return " ".join([t[0][0] + ".", *t[1:]]), "first name to initial"
    return None


def legal_suffix(text: str, rng):
    """Add a legal-entity word or form the listed name does not have (Acme -> Acme Holding Ltd)."""
    new = f"{text} {rng.choice(_LEGAL_SUFFIXES)}"
    return (new, "legal suffix added") if text.strip() else None


def flooding(text: str, rng):
    """Pad the name with 2-4 very common name words, front or back, to dilute the match."""
    words = rng.sample(_COMMON_TOKENS, rng.randint(2, 4))
    new = f"{' '.join(words)} {text}" if rng.random() < 0.5 else f"{text} {' '.join(words)}"
    return (new, f"added {len(words)} common words") if text.strip() else None


ATTACKS = {
    "homoglyph": homoglyph,
    "zero_width": zero_width,
    "unicode_norm": unicode_norm,
    "translit_collapse": translit_collapse,
    "reorder": reorder,
    "middle_truncation": middle_truncation,
    "affix_strip": affix_strip,
    "phonetic": phonetic,
    "abbreviation": abbreviation,
    "legal_suffix": legal_suffix,
    "flooding": flooding,
    "inversion": inversion,
}
HELD_OUT = (
    "homoglyph",
    "phonetic",
    "flooding",
)  # D-016: one per family, a sibling stays in training
