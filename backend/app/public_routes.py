from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import allergy, models, schemas
from .database import get_db

router = APIRouter()


@router.get("/allergens", response_model=list[schemas.AllergenOut])
def list_allergens(db: Session = Depends(get_db)):
    return db.scalars(select(models.Allergen)).all()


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