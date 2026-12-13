from app import models
from app.assistant import answer

MILK, NUTS, PEANUT = 1, 5, 4
AMAP = {"Milk": MILK, "Tree nuts": NUTS, "Peanut": PEANUT}
NAME_OF = {1: "Milk", 5: "Tree nuts", 4: "Peanut"}


def ing(name, *allergen_ids):
    return models.Ingredient(
        name=name,
        allergens=[models.Allergen(id=i, name=NAME_OF[i]) for i in allergen_ids],
    )


def dish(id, name, price, *parts):
    return models.Dish(
        id=id, name=name, price=price, is_available=True,
        ingredients=[models.DishIngredient(ingredient=i, is_removable=r) for i, r in parts],
    )


PANEER, CASHEW, ONION = ing("Paneer", MILK), ing("Cashew", NUTS), ing("Onion")
POTATO = ing("Potato")
DISHES = [
    dish(1, "Paneer Butter Masala", 280, (PANEER, False), (CASHEW, True), (ONION, True)),
    dish(2, "Pani Puri", 50, (ONION, True), (POTATO, False)),
    dish(3, "Mystery Special", 120),
]
NAMES = [i.name for i in (PANEER, CASHEW, ONION, POTATO)]


def ask(q, ids=(), custom=()):
    return answer(q, DISHES, AMAP, set(ids), list(custom), NAMES)


def test_ingredients_of_a_dish():
    r = ask("What is in Pani Puri?")
    assert "Onion" in r.text and "Potato" in r.text and "Paneer" not in r.text


def test_dish_name_with_a_typo_is_found():
    assert "Pani Puri" in ask("whats in pani purri").text


def test_contains_yes_names_the_ingredient():
    r = ask("Does Paneer Butter Masala contain cashew?")
    assert r.text.startswith("Yes") and "Cashew" in r.text


def test_contains_no_is_worded_as_not_listed():
    r = ask("does pani puri contain milk")
    assert "not listed" in r.text and "Yes" not in r.text


def test_contains_unknown_item_is_not_called_absent():
    r = ask("does pani puri contain garlic")
    assert "can't verify" in r.text


def test_dish_without_ingredient_data_says_so():
    assert "not entered ingredient details" in ask("what is in Mystery Special").text


def test_without_onion_suggests_modifiable_dishes():
    r = ask("what's good without onion?")
    assert {p.name for p in r.dishes} == {"Paneer Butter Masala", "Pani Puri"}
    assert all(p.status == "modifiable" for p in r.dishes)


def test_tree_nut_allergy_from_the_question():
    r = ask("I am allergic to cashews, what can I eat?")
    assert any(
        p.name == "Paneer Butter Masala" and p.modifications == ["No Cashew"]
        for p in r.dishes
    )


def test_milk_allergy_blocks_paneer_dish_and_unknown_dish_is_not_suggested():
    r = ask("what can I eat, I am allergic to milk")
    assert [p.name for p in r.dishes] == ["Pani Puri"]
    assert "not suitable" in r.text and "no ingredient details" in r.text


def test_selected_allergies_are_used():
    r = ask("what can I eat?", ids=[MILK])
    assert [p.name for p in r.dishes] == ["Pani Puri"]


def test_unverified_allergy_is_flagged_not_called_safe():
    r = ask("what is good without brinjal?")
    assert "can't verify brinjal" in r.text


def test_price_question():
    assert "₹50" in ask("how much is pani puri").text


def test_cheapest_comes_first():
    r = ask("cheapest dishes")
    assert r.dishes[0].name == "Pani Puri"


def test_budget_cap():
    r = ask("something under 100")
    assert [p.name for p in r.dishes] == ["Pani Puri"]


def test_dishes_containing_an_ingredient():
    r = ask("which dishes contain paneer")
    assert [p.name for p in r.dishes] == ["Paneer Butter Masala"]


def test_unrelated_question_gets_no_info_not_a_guess():
    r = ask("who won the cricket match yesterday")
    assert "don't have that information" in r.text and r.dishes == []


def test_empty_and_long_questions_do_not_crash():
    ask("")
    ask("x" * 5000)


def test_unknown_attribute_is_admitted():
    r = ask("is pani puri spicy")
    assert "don't have information about spicy" in r.text


def test_dish_with_attribute_in_its_name_is_not_blocked():
    sweet = dish(9, "Sweet Lassi", 60, (ing("Curd", MILK), False))
    r = answer("what is in sweet lassi", DISHES + [sweet], AMAP, set(), [], NAMES)
    assert "don't have information" not in r.text and "Curd" in r.text


TIKKA = dish(10, "Paneer Tikka", 220, (PANEER, False), (ONION, True))
TIKKA_MASALA = dish(11, "Paneer Tikka Masala", 260, (PANEER, False), (CASHEW, False), (ONION, True))
BIRYANI = dish(12, "Biryani", 200, (ing("Rice"), False))
CHICKEN_BIRYANI = dish(13, "Chicken Biryani", 250, (ing("Rice"), False), (ing("Chicken"), False))
MORE = DISHES + [TIKKA, TIKKA_MASALA, BIRYANI, CHICKEN_BIRYANI]


def ask_more(q):
    return answer(q, MORE, AMAP, set(), [], NAMES + ["Rice", "Chicken"])


def test_longer_dish_name_wins_over_a_name_inside_it():
    r = ask_more("does paneer tikka masala contain cashew")
    assert r.text.startswith("Yes") and "Cashew" in r.text


def test_shorter_dish_is_still_found_by_its_own_name():
    r = ask_more("what is in paneer tikka")
    assert "Paneer Tikka (" in r.text and "Cashew" not in r.text


def test_chicken_biryani_is_not_confused_with_biryani():
    assert "Chicken" in ask_more("what is in chicken biryani").text
    assert "Chicken" not in ask_more("what is in biryani").text


def test_partial_long_name_is_guessed_and_says_so():
    r = ask_more("what is in tikka masala")
    assert r.text.startswith("I think you mean Paneer Tikka Masala")


def test_two_equally_good_matches_ask_instead_of_guessing():
    a = dish(14, "Veg Pulao", 150, (ing("Rice"), False))
    b = dish(15, "Rice Pulao", 140, (ing("Rice"), False))
    r = answer("what is in veg rice pulao", DISHES + [a, b], AMAP, set(), [], NAMES)
    assert r.text.startswith("Which dish do you mean")
    assert "Veg Pulao" in r.text and "Rice Pulao" in r.text


def test_new_dish_is_answered_without_any_code_change():
    new = dish(20, "Masala Dosa", 90, (ing("Rice"), False), (ing("Peanut chutney", PEANUT), True))
    r = answer("does masala dosa contain peanut", DISHES + [new], AMAP, set(), [], NAMES + ["Peanut chutney"])
    assert r.text.startswith("Yes") and "Peanut chutney" in r.text