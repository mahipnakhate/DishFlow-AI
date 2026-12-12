from app.note_parser import parse_note


def names(text):
    return set(parse_note(text).allergens)


def test_finds_two_allergens_in_one_sentence():
    assert names("no mustard, and I get a rash from cashews") == {"Mustard", "Tree nuts"}


def test_not_allergic_is_not_flagged_but_is_reported():
    r = parse_note("I am not allergic to peanuts")
    assert r.allergens == {}
    assert "Peanut" in r.not_allergic


def test_allergy_before_a_negation_is_kept():
    # the dangerous case: one sentence says allergic AND not allergic
    r = parse_note("I am allergic to peanuts and not allergic to milk")
    assert set(r.allergens) == {"Peanut"}
    assert "Milk" in r.not_allergic


def test_allergy_after_a_negation_is_kept():
    assert names("not allergic to dairy but allergic to soy") == {"Soy"}


def test_conflicting_statements_keep_the_allergy():
    assert names("not allergic to peanuts but allergic to peanuts") == {"Peanut"}


def test_generic_nut_means_both_peanut_and_tree_nuts():
    assert names("I have a nut allergy") == {"Peanut", "Tree nuts"}


def test_tree_nut_does_not_also_flag_peanut():
    assert names("tree nut allergy") == {"Tree nuts"}


def test_coconut_milk_is_not_milk():
    assert names("coconut milk is fine, allergic to eggs") == {"Egg"}


def test_peanut_butter_is_peanut_not_milk():
    assert names("allergic to peanut butter") == {"Peanut"}


def test_except_keeps_the_excluded_food():
    assert names("I can eat everything except cashew") == {"Tree nuts"}


def test_hinglish_allergen_words():
    assert names("kaju nahi khata, moongfali se allergy hai") == {"Tree nuts", "Peanut"}


def test_hinglish_negation():
    r = parse_note("peanut se allergy hai aur milk se allergy nahi hai")
    assert set(r.allergens) == {"Peanut"}
    assert "Milk" in r.not_allergic


def test_unknown_food_becomes_a_custom_item():
    assert parse_note("allergic to brinjal and coriander").custom_items == ["brinjal", "coriander"]


def test_chatter_is_not_turned_into_items():
    r = parse_note("Can you recommend something spicy")
    assert r.allergens == {} and r.custom_items == []


def test_empty_and_odd_text_do_not_crash():
    for text in ["", "   ", "😀", "." * 500]:
        parse_note(text)