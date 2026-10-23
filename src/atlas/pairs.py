"""Pair builder (D-007): a recall set and a negatives panel, from one split's seeds.

Recall set: positives only (label 1), the same number per perturbation category (the seven in
`perturb.CATEGORIES`). Negatives panel: names that must NOT match, used to measure the
false-positive rate. Hard negatives share a surname, a given name or a legal form with a listed
entity; controls are random recombinations of the split's own name tokens (D-014), never listed
names.
Collisions (a query that also matches another listed entry) are kept and flagged.

The caller passes the seeds of ONE split (dev for now; the test set is built once, later) and
`index = name_index(all seeds)`, so collisions are checked against the whole list.
"""

from rapidfuzz import process
from rapidfuzz.distance import JaroWinkler

from atlas.perturb import CATEGORIES, collisions, legal_form_spans, make_common_name_fp
from atlas.seeds import norm_key, rng_for

PANEL_SHARES = [  # fractions of the panel; the last kind takes the rounding remainder
    ("surname_hard", 0.15),  # same surname as a listed person, other given name
    ("given_hard", 0.10),  # same given name as a listed person (common_name_fp)
    ("org_form_hard", 0.15),  # same legal form as a listed organization, other words
    ("control_person", 0.30),
    ("control_org", 0.30),
]
TRIES = 20  # redraws before a draw is given up on


def build_recall(seeds: list[dict], index: dict, seed: int, n: int) -> list[dict]:
    """About `n` positive pairs, `n // 7` per category (the first categories get the remainder)."""
    cats = list(CATEGORIES)
    rows, seen = [], set()
    for k, cat in enumerate(cats):
        cands = []
        for s in seeds:
            out = CATEGORIES[cat](s, rng_for(seed, s["id"], cat))
            if out:
                cands.append((s, out))
        rng_for(seed, cat, "pairs").shuffle(cands)
        quota, taken = n // len(cats) + (k < n % len(cats)), 0
        for s, (query, detail) in cands:
            if taken == quota:
                break
            if norm_key(query) in seen:  # one pair per query string, across categories
                continue
            seen.add(norm_key(query))
            taken += 1
            ids = collisions(index, query, s["id"])
            rows.append(
                {
                    "pair_id": f"R{len(rows):04d}",
                    "category": cat,
                    "seed_id": s["id"],
                    "schema": s["schema"],
                    "query": query,
                    "list_name": s["name"],
                    "label": 1,
                    "detail": detail,
                    "collision": bool(ids),
                    "collision_ids": " ".join(ids),
                }
            )
    return rows


def _words_and_forms(name: str) -> tuple[list[str], list[str]]:
    """The name's ordinary words, and its legal forms (as written)."""
    tokens = name.split()
    spans = legal_form_spans(tokens)
    words = [t for i, t in enumerate(tokens) if not any(a <= i < b for a, b, _ in spans)]
    return words, [" ".join(tokens[a:b]) for a, b, _ in spans]


def build_panel(
    seeds: list[dict], index: dict, seed: int, n: int, avoid: frozenset[str] = frozenset()
) -> list[dict]:
    """About `n` negative names; fewer if a draw keeps colliding (the manifest counts the rows).

    `avoid` holds normalized strings that must not appear (the recall set's queries: the same
    string cannot be both a positive and a negative).
    """

    def part(s: dict, t: str):
        return next((v for k, v in s["name_parts"] if k == t), None)

    persons = [s for s in seeds if s["schema"] == "Person"]
    orgs = [s for s in seeds if s["schema"] == "Organization"]
    with_last = [s for s in persons if part(s, "Last Name") and part(s, "First Name")]
    with_first = [s for s in persons if part(s, "First Name")]
    given_pool = sorted({part(s, "First Name") for s in with_first})
    surname_pool = sorted({part(s, "Last Name") for s in with_last})
    split_name = {s["id"]: _words_and_forms(s["name"]) for s in orgs}
    word_pool = sorted({w for words, _ in split_name.values() for w in words})
    form_pool = sorted({f for _, forms in split_name.values() for f in forms})
    with_form = [s for s in orgs if split_name[s["id"]][1]]
    common = make_common_name_fp(seeds)

    def draw(kind: str, rng):
        """(query, target seed id or "", detail) or None."""
        if kind == "surname_hard":
            t = rng.choice(with_last)
            return f"{rng.choice(given_pool)} {part(t, 'Last Name').upper()}", t["id"], kind
        if kind == "given_hard":
            t = rng.choice(with_first)
            out = common(t, rng)
            return (out[0], t["id"], kind) if out else None
        if kind == "org_form_hard":
            t = rng.choice(with_form)
            words = rng.sample(word_pool, rng.randint(1, 3))
            return " ".join([*words, split_name[t["id"]][1][0]]), t["id"], kind
        if kind == "control_person":
            return f"{rng.choice(given_pool)} {rng.choice(surname_pool).upper()}", "", kind
        words = rng.sample(word_pool, rng.randint(2, 4))  # control_org
        return " ".join(words + ([rng.choice(form_pool)] if rng.random() < 0.6 else [])), "", kind

    counts = {k: int(n * share) for k, share in PANEL_SHARES}
    counts[PANEL_SHARES[-1][0]] += n - sum(counts.values())
    rows, seen = [], set(avoid)
    for kind, count in counts.items():
        for i in range(count):
            rng = rng_for(seed, f"{kind}|{i}", "panel")
            for attempt in range(TRIES):
                out = draw(kind, rng)
                if out is None:
                    continue
                query, target, detail = out
                key = norm_key(query)
                ids = index.get(key, [])
                if key in seen or (target and target in ids):
                    continue  # a repeat, or the target's own name (that would be a positive)
                if kind.startswith("control") and ids and attempt < TRIES - 1:
                    continue  # controls must not be listed names; hard negatives may collide
                seen.add(key)
                rows.append(
                    {
                        "name_id": f"N{len(rows):05d}",
                        "kind": kind,
                        "schema": "Organization"
                        if kind.endswith("org") or kind == "org_form_hard"
                        else "Person",
                        "query": query,
                        "target_id": target,
                        "detail": detail,
                        "collision": bool(ids),
                        "collision_ids": " ".join(ids),
                    }
                )
                break
    return rows


def build_weak(seeds: list[dict], index: dict, seed: int, n: int) -> list[dict]:
    """The 'confirm-only' set (D-007): a weak alias (OFAC `isLowQuality`: nicknames, noms-de-guerre)
    used as the query, label 1. Reported apart from the headline; at most one pair per entity."""
    cands = [
        (s, rng_for(seed, s["id"], "weak_alias").choice(s["weak_aliases"]))
        for s in seeds
        if s["weak_aliases"]
    ]
    rng_for(seed, "weak_alias", "pairs").shuffle(cands)
    rows, seen = [], set()
    for s, query in cands:
        if len(rows) == n:
            break
        if norm_key(query) in seen or norm_key(query) == norm_key(s["name"]):
            continue
        seen.add(norm_key(query))
        ids = collisions(index, query, s["id"])
        rows.append(
            {
                "pair_id": f"W{len(rows):04d}",
                "category": "weak_alias",
                "seed_id": s["id"],
                "schema": s["schema"],
                "query": query,
                "list_name": s["name"],
                "label": 1,
                "detail": "weak alias (isLowQuality)",
                "collision": bool(ids),
                "collision_ids": " ".join(ids),
            }
        )
    return rows


def edge_counts(rows: list[dict]) -> dict[str, int]:
    """How many queries are single-token, under 5 characters, or 8+ tokens (for slicing results)."""
    q = [r["query"] for r in rows]
    return {
        "single_token": sum(len(x.split()) == 1 for x in q),
        "under_5_chars": sum(len(x) < 5 for x in q),
        "8_plus_tokens": sum(len(x.split()) >= 8 for x in q),
    }


def near_duplicates(rows: list[dict], cutoff: float = 0.97) -> int:
    """Pairs of rows from different entities whose queries are near-identical (Jaro-Winkler)."""
    keys = [norm_key(r["query"]) for r in rows]
    n = 0
    for i, k in enumerate(keys):
        for _, _, j in process.extract(
            k, keys, scorer=JaroWinkler.similarity, score_cutoff=cutoff, limit=None
        ):
            n += j > i and rows[j]["seed_id"] != rows[i]["seed_id"]
    return n
