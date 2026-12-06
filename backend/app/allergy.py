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
    info = [
        schemas.IngredientInfo(
            name=di.ingredient.name,
            allergens=[a.name for a in di.ingredient.allergens],
            flagged=_flagged(di.ingredient, allergen_ids, custom_items),
            removable=di.is_removable,
        )
        for di in dish.ingredients
    ]
    common = {
        "dish_id": dish.id,
        "name": dish.name,
        "description": dish.description,
        "image_url": dish.image_url,
        "price": dish.price,
        "ingredients": info,
    }

    if not dish.ingredients:
        return schemas.DishCheckOut(**common, status="unknown")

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
        **common,
        status=status,
        modifications=modifications,
        blocked_by=blocked_by,
    )