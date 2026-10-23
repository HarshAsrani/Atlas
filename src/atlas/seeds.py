"""Load seed entries (the "list side" of every eval pair) from the OFAC enhanced SDN XML.

Source: `data/raw/treasury/sdn_enhanced.xml` (public domain, Git LFS; run `git lfs pull`).

A seed is a dict:
    id            OFAC entity id (str)
    name          primary Latin-script name; individuals are rendered "First LAST"
    schema        "Person" (OFAC Individual) or "Organization" (Entity); vessels/aircraft skipped
    aliases       STRONG aliases and native-script translations, all scripts, deduplicated
    weak_aliases  OFAC `isLowQuality` aliases (nicknames etc.; OFAC does not expect screening)
    name_parts    [(type, value), ...] of the primary Latin name (First/Middle/Last/Patronymic/...)
    native_names  the primary name's own non-Latin translations (OFAC groups them under the
                  primary name, so they are that name in another script); also in `aliases`

Reproducibility rules used across the eval-set code:
  * Seeds are returned sorted by id, so file order never matters.
  * Randomness is never global. Each (entry, category) gets its own generator from
    `rng_for`, so adding or removing one entry/category cannot shift the others' results.
"""

import random
import re
import xml.etree.ElementTree as ET

NS = "{https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/ENHANCED_XML}"
DEFAULT_XML = "data/raw/treasury/sdn_enhanced.xml"
SCHEMAS = {"Individual": "Person", "Entity": "Organization"}  # vessels/aircraft are not names
# OFAC wraps ~1,500 Arabic names in invisible bidi controls (U+202B ... U+202C). They are not
# part of the name and would pollute pairs and collide with the zero-width attack, so strip them.
# The zero-width non-joiner (U+200C) is real Persian spelling and stays.
BIDI = {c: None for c in [*range(0x202A, 0x202F), *range(0x2066, 0x206A), 0x200E, 0x200F]}


def _text(el, tag: str) -> str:
    return (el.findtext(NS + tag) or "").translate(BIDI).strip()


def _display(tr, person: bool) -> str:
    """One translation as text. OFAC full names read 'LAST, First'; we want 'First LAST'."""
    first, last, full = (
        _text(tr, t) for t in ("formattedFirstName", "formattedLastName", "formattedFullName")
    )
    if person and first and last:
        return f"{first} {last}"
    if person and ", " in full:
        family, given = full.split(", ", 1)
        return f"{given} {family}"
    return full


def _dedupe(items: list[str], exclude: str) -> list[str]:
    """Drop case-insensitive duplicates (and `exclude`), keeping first-seen order."""
    seen, out = {exclude.casefold()}, []
    for item in items:
        if item.casefold() not in seen:
            seen.add(item.casefold())
            out.append(item)
    return out


def _parse_entity(el) -> dict | None:
    schema = SCHEMAS.get(el.findtext(f"{NS}generalInfo/{NS}entityType"))
    if schema is None:
        return None
    person = schema == "Person"
    seed = {
        "id": el.get("id"),
        "name": None,
        "schema": schema,
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [],
        "native_names": [],
    }
    for name in el.iter(NS + "name"):
        primary_name = _text(name, "isPrimary") == "true"
        weak = _text(name, "isLowQuality") == "true"
        for tr in name.iter(NS + "translation"):
            text = _display(tr, person)
            if primary_name and _text(tr, "isPrimary") == "true" and _text(tr, "script") == "Latin":
                seed["name"] = text
                seed["name_parts"] = [
                    (p.findtext(NS + "type"), p.findtext(NS + "value"))
                    for p in tr.iter(NS + "namePart")
                ]
            elif text:
                seed["weak_aliases" if weak else "aliases"].append(text)
                if primary_name and _text(tr, "script") != "Latin":
                    seed["native_names"].append(text)  # OFAC files it under the primary name
    if seed["name"] is None:  # checked on the Oct-2026 file: never happens
        return None
    for key in ("aliases", "weak_aliases", "native_names"):
        seed[key] = _dedupe(seed[key], exclude=seed["name"])
    return seed


def load_seeds(path: str = DEFAULT_XML) -> list[dict]:
    """Return all Person/Organization seeds, sorted by id. Streams the XML (110 MB, ~20 s)."""
    seeds = []
    for _, el in ET.iterparse(path, events=("end",)):
        if el.tag == NS + "entity":
            seed = _parse_entity(el)
            if seed:
                seeds.append(seed)
            el.clear()
    return sorted(seeds, key=lambda s: s["id"])


def norm_key(text: str) -> str:
    """Form used to decide two names are the same: casefold, letters and digits, single spaces."""
    return " ".join(re.findall(r"\w+", text.casefold()))


def name_index(seeds: list[dict]) -> dict[str, list[str]]:
    """Normalized name or alias -> ids of every entity that has it (used for collisions)."""
    index: dict[str, list[str]] = {}
    for s in seeds:
        for key in {norm_key(t) for t in [s["name"], *s["aliases"], *s["weak_aliases"]]} - {""}:
            index.setdefault(key, []).append(s["id"])
    return index


def rng_for(seed: int, entry_id: str, category: str) -> random.Random:
    """Deterministic generator for one (entry, category). Same inputs -> same stream.

    `random.Random(str)` hashes the string with SHA-512, so it is stable across runs,
    machines and Python versions (unlike the built-in `hash()`, which is salted per process).
    """
    return random.Random(f"{seed}|{entry_id}|{category}")
