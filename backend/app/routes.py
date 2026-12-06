from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, schemas
from .database import get_db

router = APIRouter()


def _get_allergens(ids: list[int], db: Session) -> list[models.Allergen]:
    allergens = db.scalars(
        select(models.Allergen).where(models.Allergen.id.in_(ids))
    ).all()
    if len(allergens) != len(set(ids)):
        raise HTTPException(status_code=400, detail="Unknown allergen id")
    return list(allergens)


def _check_ingredient_name(name: str, db: Session, own_id: int | None = None) -> None:
    if not name.strip():
        raise HTTPException(status_code=400, detail="Ingredient name is required")
    query = select(models.Ingredient.id).where(
        func.lower(models.Ingredient.name) == name.strip().lower()
    )
    if own_id is not None:
        query = query.where(models.Ingredient.id != own_id)
    if db.scalar(query) is not None:
        raise HTTPException(status_code=409, detail="Ingredient already exists")


def _validate_dish(
    data: schemas.DishCreate, db: Session, own_id: int | None = None
) -> None:
    if not data.name.strip():
        raise HTTPException(status_code=400, detail="Dish name is required")
    query = select(models.Dish.id).where(
        func.lower(models.Dish.name) == data.name.strip().lower()
    )
    if own_id is not None:
        query = query.where(models.Dish.id != own_id)
    if db.scalar(query) is not None:
        raise HTTPException(
            status_code=409, detail="A dish with this name already exists"
        )
    ids = {i.ingredient_id for i in data.ingredients}
    ids |= {i.substitute_id for i in data.ingredients if i.substitute_id}
    found = db.scalars(
        select(models.Ingredient.id).where(models.Ingredient.id.in_(ids))
    ).all()
    if len(found) != len(ids):
        raise HTTPException(status_code=400, detail="Unknown ingredient id")


@router.get("/allergens", response_model=list[schemas.AllergenOut])
def list_allergens(db: Session = Depends(get_db)):
    return db.scalars(select(models.Allergen)).all()


# ---------- Ingredients ----------


@router.get("/ingredients", response_model=list[schemas.IngredientOut])
def list_ingredients(db: Session = Depends(get_db)):
    return db.scalars(select(models.Ingredient)).all()


@router.post("/ingredients", response_model=schemas.IngredientOut, status_code=201)
def create_ingredient(data: schemas.IngredientCreate, db: Session = Depends(get_db)):
    _check_ingredient_name(data.name, db)
    ingredient = models.Ingredient(
        name=data.name.strip(), allergens=_get_allergens(data.allergen_ids, db)
    )
    db.add(ingredient)
    db.commit()
    db.refresh(ingredient)
    return ingredient


@router.put("/ingredients/{ingredient_id}", response_model=schemas.IngredientOut)
def update_ingredient(
    ingredient_id: int, data: schemas.IngredientCreate, db: Session = Depends(get_db)
):
    ingredient = db.get(models.Ingredient, ingredient_id)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    _check_ingredient_name(data.name, db, own_id=ingredient_id)
    ingredient.name = data.name.strip()
    ingredient.allergens = _get_allergens(data.allergen_ids, db)
    db.commit()
    db.refresh(ingredient)
    return ingredient


@router.delete("/ingredients/{ingredient_id}", status_code=204)
def delete_ingredient(ingredient_id: int, db: Session = Depends(get_db)):
    ingredient = db.get(models.Ingredient, ingredient_id)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    in_use = db.scalar(
        select(models.DishIngredient.id)
        .where(
            (models.DishIngredient.ingredient_id == ingredient_id)
            | (models.DishIngredient.substitute_id == ingredient_id)
        )
        .limit(1)
    )
    if in_use is not None:
        raise HTTPException(status_code=400, detail="Ingredient is used in a dish")
    db.delete(ingredient)
    db.commit()


# ---------- Dishes ----------


@router.get("/dishes", response_model=list[schemas.DishOut])
def list_dishes(db: Session = Depends(get_db)):
    return db.scalars(select(models.Dish)).all()


@router.post("/dishes", response_model=schemas.DishOut, status_code=201)
def create_dish(data: schemas.DishCreate, db: Session = Depends(get_db)):
    _validate_dish(data, db)
    dish = models.Dish(
        name=data.name.strip(),
        description=data.description,
        image_url=(data.image_url or "").strip() or None,
        price=data.price,
        ingredients=[models.DishIngredient(**i.model_dump()) for i in data.ingredients],
    )
    db.add(dish)
    db.commit()
    db.refresh(dish)
    return dish


@router.put("/dishes/{dish_id}", response_model=schemas.DishOut)
def update_dish(
    dish_id: int, data: schemas.DishCreate, db: Session = Depends(get_db)
):
    dish = db.get(models.Dish, dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")
    _validate_dish(data, db, own_id=dish_id)
    dish.name = data.name.strip()
    dish.description = data.description
    dish.image_url = (data.image_url or "").strip() or None
    dish.price = data.price
    dish.ingredients = [
        models.DishIngredient(**i.model_dump()) for i in data.ingredients
    ]
    db.commit()
    db.refresh(dish)
    return dish


@router.delete("/dishes/{dish_id}", status_code=204)
def delete_dish(dish_id: int, db: Session = Depends(get_db)):
    dish = db.get(models.Dish, dish_id)
    if not dish:
        raise HTTPException(status_code=404, detail="Dish not found")
    db.delete(dish)
    db.commit()


# ---------- Allergy check ----------


@router.post("/menu/check", response_model=schemas.MenuCheckOut)
def check_menu(profile: schemas.AllergyProfile, db: Session = Depends(get_db)):
    allergen_ids = set(profile.allergen_ids)
    custom_items = [c.strip().lower() for c in profile.custom_items if c.strip()]

    dishes = db.scalars(select(models.Dish)).all()
    ingredients = db.scalars(select(models.Ingredient)).all()

    unverified = [
        item
        for item in custom_items
        if not any(item in ing.name.lower() for ing in ingredients)
    ]

    return schemas.MenuCheckOut(
        dishes=[allergy.check_dish(d, allergen_ids, custom_items) for d in dishes],
        unverified_items=unverified,
    )