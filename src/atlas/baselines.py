"""Baseline 0 (GATES.md): Jaro-Winkler screening.

A query is scored against the PRIMARY name of every listed entity (the `list_name` of a pair,
D-007); its score is the best match. Aliases are not in the screening list, so the alias
categories test whether a system can recognise a name it was not given.
shortcut: Jaro-Winkler only; the token-set variant of baseline 0 comes with the Week 3 baselines.
"""

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler, Levenshtein

from atlas.seeds import norm_key


def screening_list(seeds: list[dict]) -> list[str]:
    """Normalized primary names of the whole list, deduplicated and sorted."""
    return sorted({norm_key(s["name"]) for s in seeds} - {""})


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
