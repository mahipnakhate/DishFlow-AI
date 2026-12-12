from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models
from .database import get_db
from .note_parser import parse_note

router = APIRouter()


class NoteIn(BaseModel):
    text: str = Field(max_length=300)


class HeardAllergen(BaseModel):
    id: int
    name: str
    heard: list[str]


class NoteOut(BaseModel):
    allergens: list[HeardAllergen]
    not_allergic: list[str]
    custom_items: list[str]


@router.post("/public/parse-allergy-note", response_model=NoteOut)
def parse_allergy_note(data: NoteIn, db: Session = Depends(get_db)):
    result = parse_note(data.text)
    ids = {a.name: a.id for a in db.scalars(select(models.Allergen)).all()}

    allergens: list[HeardAllergen] = []
    custom = list(result.custom_items)
    for name, words in result.allergens.items():
        heard = sorted(set(words))
        if name in ids:
            allergens.append(HeardAllergen(id=ids[name], name=name, heard=heard))
        else:
            # The allergen was renamed or removed in the database. Keep what the
            # customer said as an item to avoid, so nothing is silently lost.
            custom += [w for w in heard if w not in custom]
    return NoteOut(
        allergens=allergens,
        not_allergic=sorted(result.not_allergic),
        custom_items=custom[:10],
    )