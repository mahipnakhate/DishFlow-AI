from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import auth, models
from .database import get_db
from .order_models import Order
from .order_routes import OrderOut, _to_out

router = APIRouter()

NEXT_STEP = {"new": "preparing", "preparing": "ready", "ready": "served"}


class StatusIn(BaseModel):
    status: Literal["preparing", "ready", "served"]


def _needs_ack(order: Order) -> bool:
    return bool(order.allergy_note) or any(i.has_allergy for i in order.items)


def _get_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.post("/orders/{order_id}/acknowledge-allergy", response_model=OrderOut)
def acknowledge_allergy(
    order_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.get_current_user),
):
    order = _get_order(db, order_id)
    if order.status != "new":
        raise HTTPException(
            status_code=400, detail="This order is not waiting to be prepared"
        )
    if order.allergy_ack_by is None:
        order.allergy_ack_by = user.name
        db.commit()
        db.refresh(order)
    return _to_out(order)


@router.post("/orders/{order_id}/status", response_model=OrderOut)
def move_order(
    order_id: int,
    data: StatusIn,
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.get_current_user),
):
    order = _get_order(db, order_id)
    if NEXT_STEP.get(order.status) != data.status:
        raise HTTPException(
            status_code=400,
            detail=f"This order is '{order.status}' and cannot move to '{data.status}'",
        )
    if data.status == "preparing" and _needs_ack(order) and not order.allergy_ack_by:
        raise HTTPException(
            status_code=400,
            detail="Confirm that you have read the allergy note first",
        )
    order.status = data.status
    db.commit()
    db.refresh(order)
    return _to_out(order)