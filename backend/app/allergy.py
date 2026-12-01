from . import models, schemas


def _flagged(
    ingredient: models.Ingredient, allergen_ids: set[int], custom_items: list[str]
) -> bool:
    if any(a.id in allergen_ids for a in ingredient.allergens):
        return True
    name = ingredient.name.lower()
    return any(item in name for item in custom_items)


def check_dish(
    dish: models.Dish, allergen_ids: set[int], custom_items: list[str]
) -> schemas.DishCheckOut:
    if not dish.ingredients:
        return schemas.DishCheckOut(
            dish_id=dish.id, name=dish.name, price=dish.price, status="unknown"
        )

    modifications: list[str] = []
    blocked_by: list[str] = []

    for di in dish.ingredients:
        if not _flagged(di.ingredient, allergen_ids, custom_items):
            continue
        if di.is_removable:
            modifications.append(f"No {di.ingredient.name}")
        elif di.substitute and not _flagged(di.substitute, allergen_ids, custom_items):
            modifications.append(f"Replace {di.ingredient.name} with {di.substitute.name}")
        else:
            blocked_by.append(di.ingredient.name)

    if blocked_by:
        status = "not_suitable"
    elif modifications:
        status = "modifiable"
    else:
        status = "safe"

    return schemas.DishCheckOut(
        dish_id=dish.id,
        name=dish.name,
        price=dish.price,
        status=status,
        modifications=modifications,
        blocked_by=blocked_by,
    )