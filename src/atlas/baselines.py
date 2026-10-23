"""Baseline 0 (GATES.md): Jaro-Winkler screening.

A query is scored against the screening list; its score is the best match. Like a real
screening system, the list holds every entity's primary name AND its strong aliases and native-
script names (D-015). Weak aliases are left out (D-007). `include_aliases=False` gives the
primary-names-only list of D-014: a labelled ablation (what listing aliases is worth), not the
baseline.
shortcut: Jaro-Winkler only; the token-set variant of baseline 0 comes with the Week 3 baselines.
"""

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler, Levenshtein

from atlas.seeds import norm_key


def screening_list(seeds: list[dict], include_aliases: bool = True) -> list[str]:
    """Normalized names of the whole list, deduplicated and sorted: primary names, plus strong
    aliases and native-script names unless `include_aliases` is False."""
    texts = [t for s in seeds for t in [s["name"], *(s["aliases"] if include_aliases else [])]]
    return sorted({norm_key(t) for t in texts} - {""})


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
