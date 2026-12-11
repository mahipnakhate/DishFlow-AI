from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .table_models import DiningTable

router = APIRouter()


class TableBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    label: str


@router.get("/order-tables", response_model=list[TableBrief])
def list_order_tables(db: Session = Depends(get_db)):
    return db.scalars(
        select(DiningTable)
        .where(DiningTable.is_active.is_(True))
        .order_by(DiningTable.id)
    ).all()