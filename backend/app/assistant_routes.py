from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import assistant, models
from .database import get_db

router = APIRouter()


class AssistantIn(BaseModel):
    question: str = Field(max_length=200)
    allergen_ids: list[int] = Field(default=[], max_length=20)
    custom_items: list[str] = Field(default=[], max_length=10)


class PickOut(BaseModel):
    dish_id: int
    name: str
    price: float
    status: str
    modifications: list[str]


class AssistantOut(BaseModel):
    text: str
    dishes: list[PickOut]


@router.post("/public/assistant", response_model=AssistantOut)
def ask_assistant(data: AssistantIn, db: Session = Depends(get_db)):
    dishes = db.scalars(select(models.Dish)).all()
    allergen_map = {a.name: a.id for a in db.scalars(select(models.Allergen)).all()}
    ids = {i for i in data.allergen_ids if i in set(allergen_map.values())}
    custom = [c.strip().lower()[:50] for c in data.custom_items if c.strip()]
    ingredient_names = [i.name for i in db.scalars(select(models.Ingredient)).all()]

    reply = assistant.answer(data.question, dishes, allergen_map, ids, custom, ingredient_names)
    return AssistantOut(
        text=reply.text,
        dishes=[
            PickOut(
                dish_id=p.dish_id, name=p.name, price=p.price,
                status=p.status, modifications=p.modifications,
            )
            for p in reply.dishes
        ],
    )