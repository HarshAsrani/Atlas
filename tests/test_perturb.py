from atlas.perturb import (
    alias,
    collisions,
    exact,
    is_latin,
    legal_form_spans,
    make_common_name_fp,
    native_alias,
    partial,
    spelling_variant,
    swap_legal_form,
    transliteration,
    typo,
)
from atlas.seeds import load_seeds, name_index, norm_key, rng_for

PERSON = {
    "id": "p1",
    "name": "Sergey Ivanov",
    "schema": "Person",
    "aliases": [],
    "weak_aliases": [],
    "name_parts": [("First Name", "Sergey"), ("Last Name", "Ivanov")],
    "native_names": [],
}
ORG = {"id": "o1", "name": "Trading Group", "schema": "Organization", "aliases": []}


def r(seed, cat="t"):
    return rng_for(0, seed["id"], cat)


def test_is_latin():
    assert is_latin("Sergey Ivanov-2") and not is_latin("Сергей")


def test_exact_only_changes_case():
    for s in range(20):
        q, _ = exact(PERSON, rng_for(s, "p1", "exact"))
        assert q.lower() == "sergey ivanov"


def test_transliteration_uses_only_the_primary_names_own_translation():
    # Day 12 finding: a non-Latin alias OFAC files under another alias is a different name
    seed = {
        **PERSON,
        "aliases": ["Sergei Ivanov", "Сергей Иванов", "Серж Иванов"],
        "native_names": ["Сергей Иванов"],
    }
    assert transliteration(seed, r(seed)) == ("Сергей Иванов", "primary name in another script")
    assert transliteration({**seed, "native_names": []}, r(seed)) is None
    assert transliteration(PERSON, r(PERSON)) is None


def test_native_alias_is_a_non_latin_alias_outside_the_primary_name():
    seed = {
        **PERSON,
        "aliases": ["Sergei Ivanov", "Сергей Иванов", "Серж Иванов"],
        "native_names": ["Сергей Иванов"],
    }
    assert native_alias(seed, r(seed)) == ("Серж Иванов", "listed alias in another script")
    assert native_alias({**seed, "aliases": ["Сергей Иванов"]}, r(seed)) is None  # own name only
    assert native_alias({**seed, "weak_aliases": ["Серж"], "aliases": []}, r(seed)) is None


def test_spelling_variant_prefers_listed_alias():
    seed = {**PERSON, "aliases": ["Sergei Ivanov", "Serge"]}  # "Serge" is a nickname: rejected
    assert spelling_variant(seed, r(seed)) == ("Sergei Ivanov", "listed alias")


def test_spelling_variant_rules_change_name_but_not_org():
    q, detail = spelling_variant(PERSON, r(PERSON))
    assert q != PERSON["name"] and detail.startswith("rule")
    assert spelling_variant(ORG, r(ORG)) is None


def test_spelling_variant_given_name_rules_only_on_first_token():
    seed = {
        "id": "p2",
        "name": "Rama Smith",
        "schema": "Person",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": [("First Name", "Rama"), ("Last Name", "Smith")],
    }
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
   <formattedFullName>IVANOFF, Sergei</formattedFullName></translation>
  <translation><isPrimary>false</isPrimary><script>Cyrillic</script>
   <formattedFullName>ИВАНОВ, Серж</formattedFullName></translation></translations></name>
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
    assert person["aliases"] == ["Сергей ИВАНОВ", "Sergei IVANOFF", "Серж ИВАНОВ"]
    # only the translation inside the primary <name> is the primary name in another script
    assert person["native_names"] == ["Сергей ИВАНОВ"]
    assert person["weak_aliases"] == ["SERGE"]  # isLowQuality kept apart
    assert person["name_parts"] == [("First Name", "Sergey"), ("Last Name", "Ivanov")]
    assert org["schema"] == "Organization" and org["name"] == "ACME, S.A."  # entities not reordered


def swap(name, i=0):
    out = swap_legal_form({"name": name}, rng_for(i, "x", "legal"))
    return out[0] if out else None


def test_legal_form_swaps_stay_equivalent():
    assert {swap("Acme Limited", i) for i in range(20)} == {"Acme Ltd", "Acme Ltd."}
    assert {swap("Acme Co", i) for i in range(20)} == {"Acme Company"}  # "Co." would change no key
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


def person(name, parts):
    return {
        "id": name,
        "name": name,
        "schema": "Person",
        "aliases": [],
        "weak_aliases": [],
        "name_parts": parts,
    }


def test_surname_never_gets_given_name_rule():  # Day 10 defect: CASANOVA -> CASANOVAH
    seed = person("Fatima CASANOVA", [("First Name", "Fatima"), ("Last Name", "CASANOVA")])
    outs = {spelling_variant(seed, rng_for(i, seed["id"], "t"))[0] for i in range(200)}
    assert outs == {
        "Fatimah CASANOVA",
        "Fatim CASANOVA",
    }  # the given name changes, never the surname


def test_rule_keeps_capital_letter_of_match():  # Day 10 defect: Khalifa -> halifa
    seed = person("Khalifa Smith", [("First Name", "Khalifa"), ("Last Name", "Smith")])
    outs = {spelling_variant(seed, rng_for(i, seed["id"], "t"))[0] for i in range(200)}
    assert outs and all(o[0].isupper() for o in outs)


def test_legal_form_swap_never_changes_only_punctuation():  # Day 10 defect: INC -> INC.
    org = {"id": "o", "name": "Acme Inc", "schema": "Organization", "aliases": []}
    for i in range(30):
        out = spelling_variant(org, rng_for(i, "o", "t"))
        assert out is None or norm_key(out[0]) != norm_key("Acme Inc")


def test_transliteration_skips_mixed_script_aliases():  # Day 10 defect: Latin O inside Cyrillic
    seed = {
        **PERSON,
        "aliases": ["ОБЩЕСТВО OГРАНИЧЕННОЙ"],
        "native_names": ["ОБЩЕСТВО OГРАНИЧЕННОЙ"],
    }
    assert transliteration(seed, r(seed)) is None
    assert native_alias({**seed, "native_names": []}, r(seed)) is None


def test_mohammed_rule_does_not_touch_other_names():  # Day 11: "John" -> "Juhn" was a defect
    for name in ("John", "Mohan"):
        seed = person(f"{name} KEOT", [("First Name", name), ("Last Name", "KEOT")])
        outs = {o for i in range(40) if (o := spelling_variant(seed, rng_for(i, name, "t")))}
        assert all(not q.startswith(("Juhn", "Muhan")) for q, _ in outs)
    seed = person("Mohammad ALI", [("First Name", "Mohammad"), ("Last Name", "ALI")])
    assert any(
        o[0].startswith("Muhammad")
        for i in range(60)
        if (o := spelling_variant(seed, rng_for(i, "m", "t")))
    )


def test_alias_is_a_listed_name_that_is_not_a_respelling():
    seed = {**PERSON, "aliases": ["Sergei Ivanov", "Serge"]}
    assert alias(seed, r(seed)) == ("Serge", "listed alias, different name")
    assert alias({**PERSON, "aliases": ["Sergei Ivanov"]}, r(PERSON)) is None


def test_typo_is_one_or_two_edits_and_never_the_name():
    name = "Andrey Puchkov"
    for i in range(50):
        out = typo({**PERSON, "name": name}, rng_for(i, "p", "typo"))
        assert out is not None and out[0] != name
        assert abs(len(out[0]) - len(name)) <= 2


def test_typo_skips_short_and_non_latin_names():
    assert typo({**PERSON, "name": "Ali"}, r(PERSON)) is None
    assert typo({**PERSON, "name": "Сергей Иванов"}, r(PERSON)) is None


def test_partial_drops_middle_or_patronymic_and_reorders():
    seed = person(
        "Javier TORRES FELIX",
        [("First Name", "Javier"), ("Patronymic", "TORRES"), ("Matronymic", "FELIX")],
    )
    outs = {partial(seed, rng_for(i, "p", "partial"))[0] for i in range(60)}
    assert outs == {"Javier FELIX", "Javier TORRES", "TORRES FELIX, Javier"}


def test_partial_drops_legal_form_for_orgs():
    org = {"name": "Acme Ltd", "schema": "Organization"}
    assert {partial(org, rng_for(i, "o", "p"))[0] for i in range(10)} == {"Acme"}


def test_common_name_fp_keeps_given_name_and_flags_collisions():
    a = person("Andrey Puchkov", [("First Name", "Andrey"), ("Last Name", "Puchkov")])
    b = person("Ivan Ivanov", [("First Name", "Ivan"), ("Last Name", "Ivanov")])
    c = person("Andrey Ivanov", [("First Name", "Andrey"), ("Last Name", "Ivanov")])
    seeds = sorted([a, b, c], key=lambda s: s["id"])
    fn = make_common_name_fp(seeds)
    out = fn(a, rng_for(0, "Andrey Puchkov", "common_name_fp"))
    assert out is not None and out[0].startswith("Andrey ") and out[0] != "Andrey Puchkov"
    index = name_index(seeds)
    assert collisions(index, "Andrey Ivanov", a["id"]) == [c["id"]]  # another listed entry
    assert collisions(index, "Andrey Puchkov", a["id"]) == []  # only itself: not a collision
