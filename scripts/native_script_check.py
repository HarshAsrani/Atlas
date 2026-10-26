"""Check the native-script categories by romanizing Cyrillic (D-013).

Run:  python scripts/native_script_check.py [--xml PATH]    (needs: pip install -e ".[analysis]")
Compares the Latin primary name with (a) its own Cyrillic translation (`native_names`, used by
`transliteration`) and (b) its other strong Cyrillic aliases (used by `native_alias`), as a
difflib ratio after romanizing. Only Cyrillic: romanizing Arabic or Chinese is not reliable.
Prints one table, split by Person and Organization. See docs/week2/NATIVE_SCRIPT_ANALYSIS.md.
"""

import argparse
import statistics
import sys
import unicodedata
from difflib import SequenceMatcher

from atlas.perturb import is_latin
from atlas.seeds import DEFAULT_XML, load_seeds

try:
    from unidecode import unidecode
except ImportError:
    sys.exit('needs unidecode: pip install -e ".[analysis]"')

LITERAL = 0.6  # a pair at or above this looks like a letter-for-letter transliteration

p = argparse.ArgumentParser()
p.add_argument("--xml", default=DEFAULT_XML)
args = p.parse_args()


def cyrillic(text: str) -> bool:
    return all(unicodedata.name(c, "").startswith("CYRILLIC") for c in text if c.isalpha())


def ratio(name: str, native: str) -> float:
    return SequenceMatcher(None, unidecode(native).lower(), name.lower()).ratio()


groups: dict[tuple[str, str], list[float]] = {}
for s in load_seeds(args.xml):
    if not is_latin(s["name"]):
        continue
    own = set(s["native_names"])
    for a in s["aliases"]:
        if not is_latin(a) and cyrillic(a):
            kind = "primary name's own translation" if a in own else "other strong alias"
            groups.setdefault((kind, s["schema"]), []).append(ratio(s["name"], a))

print(f"{'group':34} {'schema':13} {'n':>5} {'median':>7} {'share >= ' + str(LITERAL):>11}")
for (kind, schema), v in sorted(groups.items()):
    share = sum(x >= LITERAL for x in v) / len(v)
    print(f"{kind:34} {schema:13} {len(v):5} {statistics.median(v):7.2f} {share:11.1%}")
