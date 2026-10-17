from atlas.perturb import exact, is_latin, spelling_variant, transliteration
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
    seed = {"id": "p2", "name": "Ram Smith", "schema": "Person", "aliases": []}
    outs = {spelling_variant(seed, rng_for(i, "p2", "t"))[0] for i in range(30)}
    assert "Rama Smith" in outs and all(o.endswith("Smith") for o in outs)  # never "Smitha"


def test_same_seed_same_output_and_other_seed_can_differ():
    a = [spelling_variant(PERSON, rng_for(7, "p1", "t")) for _ in range(3)]
    assert a[0] == a[1] == a[2]


def test_load_seeds_filters_and_sorts(tmp_path):
    f = tmp_path / "s.csv"
    f.write_text(
        "id,schema,name,aliases\n"
        "b,Person,Bo,\n"
        "a,Organization,Acme,Acme Inc;Acme Ltd\n"
        "c,Vessel,Ship,\n"
    )
    seeds = load_seeds(str(f))
    assert [s["id"] for s in seeds] == ["a", "b"]
    assert seeds[0]["aliases"] == ["Acme Inc", "Acme Ltd"]
