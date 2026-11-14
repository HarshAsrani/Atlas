"""Conservative, score-blind Atlas-name overlap screen for external pairs."""

import unicodedata
from collections import defaultdict

from rapidfuzz import fuzz, process
from unidecode import unidecode

from atlas.seeds import norm_key

FUZZY_THRESHOLD = 90.0


def forms(name: str) -> set[str]:
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    normalized = {norm_key(plain), norm_key(unidecode(plain))} - {""}
    return normalized | {" ".join(sorted(value.split())) for value in normalized}


def trigrams(value: str) -> set[str]:
    return {value[index : index + 3] for index in range(len(value) - 2)}


class AtlasOverlap:
    def __init__(self, atlas_names: list[str]) -> None:
        self.values = sorted(
            {form for name in atlas_names for form in forms(name) if len(form) >= 4}
        )
        self.exact = set(self.values)
        self.postings: dict[str, list[int]] = defaultdict(list)
        self.cache: dict[str, tuple[str, float] | None] = {}
        for index, value in enumerate(self.values):
            for gram in trigrams(value):
                self.postings[gram].append(index)

    def match(self, names: list[str]) -> tuple[str, float] | None:
        """Return exact or high-similarity overlap; never use a model's pair score."""
        for name in names:
            for value in sorted(forms(name)):
                if len(value) < 4:
                    continue
                if value not in self.cache:
                    if value in self.exact:
                        self.cache[value] = ("transliterated_or_ordered_exact", 100.0)
                    else:
                        candidates = sorted(
                            {
                                index
                                for gram in trigrams(value)
                                for index in self.postings.get(gram, ())
                            }
                        )
                        hit = process.extractOne(
                            value,
                            [self.values[index] for index in candidates],
                            scorer=fuzz.WRatio,
                            score_cutoff=FUZZY_THRESHOLD,
                        )
                        self.cache[value] = ("fuzzy", hit[1]) if hit else None
                if self.cache[value]:
                    return self.cache[value]
        return None
