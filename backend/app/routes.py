from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import allergy, models, schemas
from .database import get_db

router = APIRouter()


@router.get("/allergens", response_model=list[schemas.AllergenOut])
def list_allergens(db: Session = Depends(get_db)):
    return db.scalars(select(models.Allergen)).all()


@router.post("/ingredients", response_model=schemas.IngredientOut, status_code=201)
def create_ingredient(data: schemas.IngredientCreate, db: Session = Depends(get_db)):
    if db.scalar(select(models.Ingredient).where(models.Ingredient.name == data.name)):
        raise HTTPException(status_code=400, detail="Ingredient already exists")
    allergens = db.scalars(
        select(models.Allergen).where(models.Allergen.id.in_(data.allergen_ids))
    ).all()
    if len(allergens) != len(set(data.allergen_ids)):
        raise HTTPException(status_code=400, detail="Unknown allergen id")
    ingredient = models.Ingredient(name=data.name, allergens=list(allergens))
    db.add(ingredient)
    db.commit()
    db.refresh(ingredient)
    return ingredient


@router.get("/ingredients", response_model=list[schemas.IngredientOut])
def list_ingredients(db: Session = Depends(get_db)):
    return db.scalars(select(models.Ingredient)).all()


@router.post("/dishes", response_model=schemas.DishOut, status_code=201)
def create_dish(data: schemas.DishCreate, db: Session = Depends(get_db)):
    ids = {i.ingredient_id for i in data.ingredients}
    ids |= {i.substitute_id for i in data.ingredients if i.substitute_id}
    found = db.scalars(
        select(models.Ingredient.id).where(models.Ingredient.id.in_(ids))
    ).all()
    if len(found) != len(ids):
        raise HTTPException(status_code=400, detail="Unknown ingredient id")
    dish = models.Dish(
        name=data.name,
        description=data.description,
        price=data.price,
        ingredients=[models.DishIngredient(**i.model_dump()) for i in data.ingredients],
    )
    db.add(dish)
    db.commit()
    db.refresh(dish)
    return dish


@router.get("/dishes", response_model=list[schemas.DishOut])
def list_dishes(db: Session = Depends(get_db)):
    return db.scalars(select(models.Dish)).all()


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