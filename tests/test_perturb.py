from atlas.perturb import (
    exact,
    is_latin,
    legal_form_spans,
    spelling_variant,
    swap_legal_form,
    transliteration,
)
from atlas.seeds import load_seeds, rng_for

PERSON = {"id": "p1", "name": "Sergey Ivanov", "schema": "Person", "aliases": []}
ORG = {"id": "o1", "name": "Trading Group", "schema": "Organization", "aliases": []}


def r(seed, cat="t"):
    return rng_for(0, seed["id"], cat)


def test_is_latin():
    assert is_latin("Sergey Ivanov-2") and not is_latin("Сергей")


def test_exact_only_changes_case():
    for s in range(20):
        q, _ = exact(PERSON, rng_for(s, "p1", "exact"))
        assert q.lower() == "sergey ivanov"


def test_transliteration_uses_non_latin_alias_or_none():
    seed = {**PERSON, "aliases": ["Sergei Ivanov", "Сергей Иванов"]}
    assert transliteration(seed, r(seed))[0] == "Сергей Иванов"
    assert transliteration(PERSON, r(PERSON)) is None


def test_spelling_variant_prefers_listed_alias():
    seed = {**PERSON, "aliases": ["Sergei Ivanov", "Serge"]}  # "Serge" is a nickname: rejected
    assert spelling_variant(seed, r(seed)) == ("Sergei Ivanov", "listed alias")


def test_spelling_variant_rules_change_name_but_not_org():
    q, detail = spelling_variant(PERSON, r(PERSON))
    assert q != PERSON["name"] and detail.startswith("rule")
    assert spelling_variant(ORG, r(ORG)) is None


def test_spelling_variant_given_name_rules_only_on_first_token():
    seed = {"id": "p2", "name": "Rama Smith", "schema": "Person", "aliases": []}
    outs = {spelling_variant(seed, rng_for(i, "p2", "t"))[0] for i in range(30)}
    assert "Ram Smith" in outs and all(o.endswith("Smith") for o in outs)  # surname untouched


def test_same_seed_same_output_and_other_seed_can_differ():
    a = [spelling_variant(PERSON, rng_for(7, "p1", "t")) for _ in range(3)]
    assert a[0] == a[1] == a[2]


XML = """<sanctionsData xmlns="https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/ENHANCED_XML">
<entity id="20"><generalInfo><entityType>Vessel</entityType></generalInfo></entity>
<entity id="9"><generalInfo><entityType>Entity</entityType></generalInfo><names>
 <name><isPrimary>true</isPrimary><isLowQuality>false</isLowQuality><translations>
  <translation><isPrimary>true</isPrimary><script>Latin</script>
   <formattedFullName>ACME, S.A.</formattedFullName></translation></translations></name>
</names></entity>
<entity id="10"><generalInfo><entityType>Individual</entityType></generalInfo><names>
 <name><isPrimary>true</isPrimary><isLowQuality>false</isLowQuality><translations>
  <translation><isPrimary>true</isPrimary><script>Latin</script>
   <formattedFirstName>Sergey</formattedFirstName><formattedLastName>IVANOV</formattedLastName>
   <formattedFullName>IVANOV, Sergey</formattedFullName><nameParts>
    <namePart><type>First Name</type><value>Sergey</value></namePart>
    <namePart><type>Last Name</type><value>Ivanov</value></namePart></nameParts></translation>
  <translation><isPrimary>false</isPrimary><script>Cyrillic</script>
   <formattedFullName>&#x202B;ИВАНОВ, Сергей&#x202C;</formattedFullName>
  </translation></translations></name>
 <name><isPrimary>false</isPrimary><isLowQuality>false</isLowQuality><translations>
  <translation><isPrimary>true</isPrimary><script>Latin</script>
   <formattedFullName>IVANOFF, Sergei</formattedFullName></translation></translations></name>
 <name><isPrimary>false</isPrimary><isLowQuality>true</isLowQuality><translations>
  <translation><isPrimary>true</isPrimary><script>Latin</script>
   <formattedFullName>SERGE</formattedFullName></translation></translations></name>
</names></entity>
</sanctionsData>"""


def test_load_seeds_parses_treasury_xml(tmp_path):
    f = tmp_path / "sdn.xml"
    f.write_text(XML, encoding="utf-8")
    seeds = load_seeds(str(f))
    assert [s["id"] for s in seeds] == ["10", "9"]  # vessel skipped, sorted by id
    person, org = seeds
    assert person["schema"] == "Person" and person["name"] == "Sergey IVANOV"
    # strong aliases, "First LAST", bidi controls stripped
    assert person["aliases"] == ["Сергей ИВАНОВ", "Sergei IVANOFF"]
    assert person["weak_aliases"] == ["SERGE"]  # isLowQuality kept apart
    assert person["name_parts"] == [("First Name", "Sergey"), ("Last Name", "Ivanov")]
    assert org["schema"] == "Organization" and org["name"] == "ACME, S.A."  # entities not reordered


def swap(name, i=0):
    out = swap_legal_form({"name": name}, rng_for(i, "x", "legal"))
    return out[0] if out else None


def test_legal_form_swaps_stay_equivalent():
    assert {swap("Acme Limited", i) for i in range(20)} == {"Acme Ltd", "Acme Ltd."}
    assert {swap("Acme Co", i) for i in range(20)} == {"Acme Company", "Acme Co."}
    assert "Acme LLC" in {swap("Acme Limited Liability Company", i) for i in range(20)}


def test_legal_form_never_mixes_entity_types():
    # LLC and Ltd are different legal types: never swapped into each other
    assert all("Ltd" not in (swap("Acme LLC", i) or "") for i in range(30))


def test_legal_form_keeps_case_commas_and_returns_none_without_form():
    assert {swap("ACME LIMITED", i) for i in range(20)} == {"ACME LTD", "ACME LTD."}
    assert swap("Acme Co., Ltd", 1) is not None and "," in swap("Acme Co., Ltd", 1)
    assert swap("Gazprom Group") is None
    assert swap("Acme Limited Liability Company", 0) != "Acme Ltd Liability Company"  # whole phrase


def test_spelling_variant_uses_legal_forms_for_orgs():
    org = {"id": "o2", "name": "Acme Ltd", "schema": "Organization", "aliases": []}
    assert spelling_variant(org, r(org))[0] in {"Acme Limited", "Acme Ltd."}


def test_single_form_legal_words_are_recognised_but_not_swapped():
    assert swap("Acme GmbH") is None  # nothing to swap to
    spans = legal_form_spans("Acme GmbH".split())
    assert [(a, b) for a, b, _ in spans] == [(1, 2)]  # but `partial` can find it to drop
    assert [(a, b) for a, b, _ in legal_form_spans("Acme Pte Ltd".split())] == [(1, 3)]
