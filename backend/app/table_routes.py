from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .database import get_db
from .table_models import DiningTable, new_token

owner_router = APIRouter()
public_router = APIRouter()


class TableCreate(BaseModel):
    label: str


class TableOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    label: str
    token: str
    is_active: bool


class TablePublic(BaseModel):
    label: str


@owner_router.get("/tables", response_model=list[TableOut])
def list_tables(db: Session = Depends(get_db)):
    return db.scalars(select(DiningTable).order_by(DiningTable.id)).all()


@owner_router.post("/tables", response_model=TableOut, status_code=201)
def create_table(data: TableCreate, db: Session = Depends(get_db)):
    label = data.label.strip()
    if not label:
        raise HTTPException(status_code=400, detail="Table name is required")
    exists = db.scalar(
        select(DiningTable.id).where(func.lower(DiningTable.label) == label.lower())
    )
    if exists is not None:
        raise HTTPException(
            status_code=409, detail="A table with this name already exists"
        )
    table = DiningTable(label=label)
    db.add(table)
    db.commit()
    db.refresh(table)
    return table


@owner_router.post("/tables/{table_id}/new-code", response_model=TableOut)
def regenerate_code(table_id: int, db: Session = Depends(get_db)):
    table = db.get(DiningTable, table_id)
    if table is None:
        raise HTTPException(status_code=404, detail="Table not found")
    table.token = new_token()
    db.commit()
    db.refresh(table)
    return table


@owner_router.delete("/tables/{table_id}", status_code=204)
def delete_table(table_id: int, db: Session = Depends(get_db)):
    table = db.get(DiningTable, table_id)
    if table is None:
        raise HTTPException(status_code=404, detail="Table not found")
    db.delete(table)
    db.commit()


@public_router.get("/public/table/{token}", response_model=TablePublic)
def table_by_token(token: str, db: Session = Depends(get_db)):
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.token == token, DiningTable.is_active.is_(True)
        )
    )
    if table is None:
        raise HTTPException(status_code=404, detail="This QR code is not valid")
    return table