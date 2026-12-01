from app import allergy, models


def make_ingredient(name, allergen_ids=()):
    return models.Ingredient(
        name=name,
        allergens=[models.Allergen(id=i, name=f"A{i}") for i in allergen_ids],
    )


def make_dish(*parts):
    """Each part is (ingredient, is_removable, substitute)."""
    return models.Dish(
        id=1,
        name="Test dish",
        price=100,
        ingredients=[
            models.DishIngredient(
                ingredient=ing, is_removable=removable, substitute=sub
            )
            for ing, removable, sub in parts
        ],
    )


def test_safe_when_no_allergen_matches():
    dish = make_dish((make_ingredient("Onion"), False, None))
    result = allergy.check_dish(dish, {5}, [])
    assert result.status == "safe"


def test_removable_ingredient_makes_dish_modifiable():
    dish = make_dish(
        (make_ingredient("Paneer", [1]), False, None),
        (make_ingredient("Cashew", [5]), True, None),
    )
    result = allergy.check_dish(dish, {5}, [])
    assert result.status == "modifiable"
    assert result.modifications == ["No Cashew"]


def test_integral_ingredient_blocks_dish():
    dish = make_dish((make_ingredient("Paneer", [1]), False, None))
    result = allergy.check_dish(dish, {1}, [])
    assert result.status == "not_suitable"
    assert result.blocked_by == ["Paneer"]


def test_safe_substitute_makes_dish_modifiable():
    dish = make_dish((make_ingredient("Butter", [1]), False, make_ingredient("Oil")))
    result = allergy.check_dish(dish, {1}, [])
    assert result.status == "modifiable"
    assert result.modifications == ["Replace Butter with Oil"]


def test_unsafe_substitute_still_blocks_dish():
    dish = make_dish(
        (make_ingredient("Butter", [1]), False, make_ingredient("Ghee", [1]))
    )
    result = allergy.check_dish(dish, {1}, [])
    assert result.status == "not_suitable"


def test_custom_item_matches_ingredient_name():
    dish = make_dish((make_ingredient("Cashew paste"), True, None))
    result = allergy.check_dish(dish, set(), ["cashew"])
    assert result.status == "modifiable"


def test_dish_without_ingredients_is_unknown():
    result = allergy.check_dish(make_dish(), {1}, [])
    assert result.status == "unknown"