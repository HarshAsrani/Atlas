"""Baseline 0 (GATES.md): Jaro-Winkler screening.

A query is scored against the screening list; its score is the best match. Like a real
screening system, the list holds every entity's primary name AND its strong aliases and native-
script names (D-015). Weak aliases are left out (D-007). `include_aliases=False` gives the
primary-names-only list of D-014: a labelled ablation (what listing aliases is worth), not the
baseline.
Baseline 0 is Jaro-Winkler; token-set is its reported companion (Day 19). Both can run on
`attacks.normalize`d text (the on/off ablation, D-007).
"""

from rapidfuzz import fuzz, process
from rapidfuzz.distance import JaroWinkler, Levenshtein

from atlas.seeds import norm_key


def screening_list(seeds: list[dict], include_aliases: bool = True, preprocess=None) -> list[str]:
    """Normalized names of the whole list, deduplicated and sorted: primary names, plus strong
    aliases and native-script names unless `include_aliases` is False. `preprocess` (e.g.
    `attacks.normalize`) is applied to each string first."""
    texts = [t for s in seeds for t in [s["name"], *(s["aliases"] if include_aliases else [])]]
    return sorted({norm_key(preprocess(t) if preprocess else t) for t in texts} - {""})


def jaro_winkler_scores(queries: list[str], names: list[str]) -> list[float]:
    """Best Jaro-Winkler similarity (0 to 1) of each query to any of `names`."""
    return [
        process.extractOne(norm_key(q), names, scorer=JaroWinkler.similarity)[1] for q in queries
    ]


def levenshtein_scores(queries: list[str], names: list[str]) -> list[float]:
    """Best normalized Levenshtein similarity (0 to 1). Not a Gate 2 baseline: a second, different
    matcher, used to estimate how often two competent systems disagree (power check)."""
    return [
        process.extractOne(norm_key(q), names, scorer=Levenshtein.normalized_similarity)[1]
        for q in queries
    ]


def token_set_scores(queries: list[str], names: list[str]) -> list[float]:
    """Best token-set similarity (0 to 1). Ignores word order and repeats, and scores 1.0 when
    one name's words are a subset of the other's, so it ties at the top easily
    (see stats.recall_at_fpr_ties)."""
    return [
        process.extractOne(norm_key(q), names, scorer=fuzz.token_set_ratio)[1] / 100
        for q in queries
    ]


def listed_strings(seeds: list[dict], preprocess=None) -> list[str]:
    """The screening list as written (not lowercased or stripped), for models that read text as is:
    primary names and strong aliases, de-duplicated, sorted. Same members as `screening_list`."""
    texts = {t for s in seeds for t in [s["name"], *s["aliases"]]}
    return sorted({preprocess(t) if preprocess else t for t in texts} - {""})
