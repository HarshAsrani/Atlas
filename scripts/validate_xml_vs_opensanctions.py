"""One-off check (Day 9): can the Treasury enhanced XML replace the OpenSanctions CSV as seeds?

Run:  python scripts/validate_xml_vs_opensanctions.py
Needs `git lfs pull` first (sdn_enhanced.xml is Git LFS). Prints, for the same list:
  * how many OpenSanctions seeds match exactly one XML entity by (accent-folded) primary name,
  * how many XML entities OpenSanctions lacks,
  * what share of OpenSanctions aliases appear among the XML's name strings (all scripts),
  * weak (`isLowQuality`) name records and name-part types.
Retire this script together with the OpenSanctions file once Day 10's real parser exists.
"""

import collections
import csv
import re
import unicodedata
import xml.etree.ElementTree as ET

N = "{https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/ENHANCED_XML}"
XML = "data/raw/treasury/sdn_enhanced.xml"
OS_CSV = "data/raw/opensanctions/targets.simple.csv"


def norm(s: str) -> str:
    """Casefold, strip accents and punctuation, collapse spaces."""
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.casefold())).strip()


def text(el, tag: str) -> str:
    return (el.findtext(N + tag) or "").strip()


def parse_xml() -> list[dict]:
    seeds = []
    for _, el in ET.iterparse(XML, events=("end",)):
        if el.tag != N + "entity":
            continue
        kind = el.find(N + "generalInfo/" + N + "entityType").text
        rec = {"id": el.get("id"), "type": kind, "primary": None, "parts": [], "names": []}
        for name in el.iter(N + "name"):
            weak = text(name, "isLowQuality") == "true"
            for tr in name.iter(N + "translation"):
                first, last, full = (
                    text(tr, t)
                    for t in ("formattedFirstName", "formattedLastName", "formattedFullName")
                )
                disp = (
                    f"{first} {last}".strip() if kind == "Individual" and first and last else full
                )
                is_primary = text(name, "isPrimary") == "true" and text(tr, "isPrimary") == "true"
                rec["names"].append((disp, text(tr, "script"), weak))
                if is_primary and text(tr, "script") == "Latin":
                    rec["primary"] = disp
                    rec["parts"] = [p.findtext(N + "type") for p in tr.iter(N + "namePart")]
        seeds.append(rec)
        el.clear()
    return seeds


def main() -> None:
    seeds = [s for s in parse_xml()]
    people = [s for s in seeds if s["type"] in ("Individual", "Entity")]
    print("XML entities:", len(seeds), dict(collections.Counter(s["type"] for s in seeds)))
    print("without a Latin primary name:", sum(s["primary"] is None for s in seeds))
    parts = collections.Counter(
        tuple(sorted(set(s["parts"]))) for s in seeds if s["type"] == "Individual"
    )
    print("most common individual name-part sets:", parts.most_common(4))
    print("weak (isLowQuality) name records:", sum(w for s in seeds for _, _, w in s["names"]))

    by_primary = collections.defaultdict(list)
    for s in people:
        by_primary[norm(s["primary"])].append(s["id"])
    rows = [
        r
        for r in csv.DictReader(open(OS_CSV, encoding="utf-8"))
        if r["schema"] in ("Person", "Organization")
    ]
    by_id = {s["id"]: s for s in people}
    pairs = [
        (r, by_primary[norm(r["name"])][0])
        for r in rows
        if len(by_primary.get(norm(r["name"]), [])) == 1
    ]
    print(
        f"OpenSanctions seeds: {len(rows)}; matched to one XML entity by primary name: {len(pairs)}"
    )
    print(
        "XML Individual/Entity with no OpenSanctions match:",
        len(people) - len({i for _, i in pairs}),
    )

    total = found = 0
    for r, i in pairs:
        xml_names = {norm(t) for t, _, _ in by_id[i]["names"]}
        for alias in (a.strip() for a in r["aliases"].split(";") if a.strip()):
            total += 1
            found += norm(alias) in xml_names
    print(f"OpenSanctions aliases found among XML names: {found}/{total} = {found / total:.1%}")


if __name__ == "__main__":
    main()
