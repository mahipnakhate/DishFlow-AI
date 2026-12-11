from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import allergy, models
from .database import get_db
from .order_models import Order, OrderItem
from .table_models import DiningTable

public_router = APIRouter()
staff_router = APIRouter()

MAX_LINES = 30
MAX_PENDING_PER_TABLE = 5


class OrderLineIn(BaseModel):
    dish_id: int
    quantity: int = Field(ge=1, le=20)


class OrderIn(BaseModel):
    items: list[OrderLineIn]
    allergen_ids: list[int] = []
    custom_items: list[str] = []


class OrderItemOut(BaseModel):
    dish_id: int
    dish_name: str
    unit_price: float
    quantity: int
    modifications: list[str]
    has_allergy: bool


class OrderOut(BaseModel):
    id: int
    table_label: str
    status: str
    source: str
    allergy_note: str | None
    allergy_acknowledged_by: str | None = None
    created_at: datetime
    items: list[OrderItemOut]
    total: float


def _to_out(order: Order) -> OrderOut:
    items = [
        OrderItemOut(
            dish_id=i.dish_id,
            dish_name=i.dish_name,
            unit_price=i.unit_price,
            quantity=i.quantity,
            modifications=[m for m in i.modifications.split("\n") if m],
            has_allergy=i.has_allergy,
        )
        for i in order.items
    ]
    return OrderOut(
        id=order.id,
        table_label=order.table.label,
        status=order.status,
        source=order.source,
        allergy_note=order.allergy_note,
        allergy_acknowledged_by=order.allergy_ack_by,
        created_at=order.created_at,
        items=items,
        total=sum(i.unit_price * i.quantity for i in order.items),
    )


def _build_order(
    db: Session, table: DiningTable, data: OrderIn, source: str, status: str
) -> Order:
    if not data.items:
        raise HTTPException(status_code=400, detail="Your order is empty")
    if len(data.items) > MAX_LINES:
        raise HTTPException(status_code=400, detail="Too many items in one order")

    custom = [c.strip().lower() for c in data.custom_items if c.strip()]
    if len(custom) > 10 or any(len(c) > 50 for c in custom):
        raise HTTPException(status_code=400, detail="Too many or too long allergy entries")

    allergen_ids = set(data.allergen_ids)
    allergens = []
    if allergen_ids:
        allergens = db.scalars(
            select(models.Allergen).where(models.Allergen.id.in_(allergen_ids))
        ).all()
    if len(allergens) != len(allergen_ids):
        raise HTTPException(status_code=400, detail="Unknown allergen")

    dish_ids = {line.dish_id for line in data.items}
    dishes = {
        d.id: d
        for d in db.scalars(select(models.Dish).where(models.Dish.id.in_(dish_ids))).all()
    }
    ingredient_names = [i.name.lower() for i in db.scalars(select(models.Ingredient)).all()]
    unverified = [c for c in custom if not any(c in n for n in ingredient_names)]
    has_profile = bool(allergen_ids or custom)

    items: list[OrderItem] = []
    for line in data.items:
        dish = dishes.get(line.dish_id)
        if dish is None or not dish.is_available:
            raise HTTPException(status_code=400, detail="A dish on your order is not available")
        result = allergy.check_dish(dish, allergen_ids, custom)
        if result.status == "not_suitable":
            raise HTTPException(
                status_code=400,
                detail=f"{dish.name} is not suitable for your allergies",
            )
        if result.status == "unknown" and has_profile:
            raise HTTPException(
                status_code=400,
                detail=f"{dish.name} has no ingredient information. Please ask staff.",
            )
        items.append(
            OrderItem(
                dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=line.quantity,
                modifications="\n".join(result.modifications),
                has_allergy=bool(result.modifications),
            )
        )

    parts = []
    if allergens:
        parts.append("Allergic to: " + ", ".join(sorted(a.name for a in allergens)))
    if custom:
        shown = [f"{c} (not verified)" if c in unverified else c for c in custom]
        parts.append("Also avoid: " + ", ".join(shown))

    order = Order(
        table_id=table.id,
        status=status,
        source=source,
        allergy_note="; ".join(parts) or None,
        items=items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _active_table_by_token(db: Session, token: str) -> DiningTable:
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.token == token, DiningTable.is_active.is_(True)
        )
    )
    if table is None:
        raise HTTPException(status_code=404, detail="This QR code is not valid")
    return table


# ---------- Customer (no login, identified by the table QR code) ----------


@public_router.post("/public/table/{token}/orders", response_model=OrderOut, status_code=201)
def place_customer_order(token: str, data: OrderIn, db: Session = Depends(get_db)):
    table = _active_table_by_token(db, token)
    waiting = db.scalar(
        select(func.count(Order.id)).where(
            Order.table_id == table.id,
            Order.status == "pending_approval",
            Order.is_settled.is_(False),
        )
    )
    if (waiting or 0) >= MAX_PENDING_PER_TABLE:
        raise HTTPException(
            status_code=429,
            detail="Too many orders are waiting. Please ask a member of staff.",
        )
    order = _build_order(db, table, data, "customer", "pending_approval")
    return _to_out(order)


@public_router.get("/public/table/{token}/orders", response_model=list[OrderOut])
def list_table_orders(token: str, db: Session = Depends(get_db)):
    table = _active_table_by_token(db, token)
    orders = db.scalars(
        select(Order)
        .where(Order.table_id == table.id, Order.is_settled.is_(False))
        .order_by(Order.id)
    ).all()
    return [_to_out(o) for o in orders]


# ---------- Staff and owner ----------


@staff_router.get("/orders", response_model=list[OrderOut])
def list_open_orders(db: Session = Depends(get_db)):
    orders = db.scalars(
        select(Order)
        .where(Order.is_settled.is_(False), Order.status != "cancelled")
        .order_by(Order.id)
    ).all()
    return [_to_out(o) for o in orders]


@staff_router.post("/orders/for-table/{table_id}", response_model=OrderOut, status_code=201)
def place_staff_order(table_id: int, data: OrderIn, db: Session = Depends(get_db)):
    table = db.get(DiningTable, table_id)
    if table is None or not table.is_active:
        raise HTTPException(status_code=404, detail="Table not found")
    order = _build_order(db, table, data, "staff", "new")
    return _to_out(order)


def _pending_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "pending_approval":
        raise HTTPException(status_code=400, detail="This order was already handled")
    return order


@staff_router.post("/orders/{order_id}/accept", response_model=OrderOut)
def accept_order(order_id: int, db: Session = Depends(get_db)):
    order = _pending_order(db, order_id)
    order.status = "new"
    db.commit()
    db.refresh(order)
    return _to_out(order)


@staff_router.post("/orders/{order_id}/reject", response_model=OrderOut)
def reject_order(order_id: int, db: Session = Depends(get_db)):
    order = _pending_order(db, order_id)
    order.status = "cancelled"
    db.commit()
    db.refresh(order)
    return _to_out(order)