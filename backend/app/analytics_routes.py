from collections import defaultdict
from datetime import datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .order_models import Order
from .payment_models import Payment

router = APIRouter()

BILLABLE = ("new", "preparing", "ready", "served")


class DayPoint(BaseModel):
    date: str
    sales: float
    orders: int


class DishStat(BaseModel):
    name: str
    quantity: int
    sales: float


class MethodStat(BaseModel):
    method: str
    amount: float
    count: int


class AnalyticsOut(BaseModel):
    days: int
    has_demo: bool
    today_sales: float
    today_orders: int
    period_sales: float
    period_orders: int
    average_bill: float | None
    daily: list[DayPoint]
    top_dishes: list[DishStat]
    hours: list[int]  # orders per hour of the day, 24 values
    payments: list[MethodStat]
    claimed_waiting: int
    rejected_count: int


def _local(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone()


def _order_total(order: Order) -> float:
    return sum(i.unit_price * i.quantity for i in order.items)


@router.get("/analytics", response_model=AnalyticsOut)
def analytics(
    days: int = Query(7, ge=1, le=90),
    demo: bool = True,
    db: Session = Depends(get_db),
):
    now_local = datetime.now().astimezone()
    today = now_local.date()
    first_day = today - timedelta(days=days - 1)
    start_local = datetime.combine(first_day, time.min).astimezone()
    start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)

    order_query = select(Order).where(
        Order.status.in_(BILLABLE), Order.created_at >= start_utc
    )
    pay_query = select(Payment).where(Payment.created_at >= start_utc)
    if not demo:
        order_query = order_query.where(Order.is_demo.is_(False))
        pay_query = pay_query.where(Payment.is_demo.is_(False))
    orders = db.scalars(order_query).all()
    payments = db.scalars(pay_query).all()

    per_day: dict[str, list[float]] = {
        (first_day + timedelta(days=n)).isoformat(): [0.0, 0]
        for n in range(days)
    }
    dishes: dict[str, list[float]] = defaultdict(lambda: [0, 0.0])
    hours = [0] * 24
    today_sales = 0.0
    today_orders = 0

    for o in orders:
        local = _local(o.created_at)
        total = _order_total(o)
        key = local.date().isoformat()
        if key in per_day:
            per_day[key][0] += total
            per_day[key][1] += 1
        hours[local.hour] += 1
        if local.date() == today:
            today_sales += total
            today_orders += 1
        for i in o.items:
            dishes[i.dish_name][0] += i.quantity
            dishes[i.dish_name][1] += i.unit_price * i.quantity

    confirmed = [p for p in payments if p.status == "confirmed"]
    split: dict[str, list[float]] = {"upi": [0.0, 0], "cash": [0.0, 0]}
    for p in confirmed:
        if p.method in split:
            split[p.method][0] += p.amount
            split[p.method][1] += 1

    top = sorted(dishes.items(), key=lambda kv: kv[1][0], reverse=True)[:8]
    paid_total = sum(p.amount for p in confirmed)

    has_demo = (
        db.scalar(select(Order.id).where(Order.is_demo.is_(True)).limit(1))
        is not None
    )

    return AnalyticsOut(
        days=days,
        has_demo=has_demo,
        today_sales=today_sales,
        today_orders=today_orders,
        period_sales=sum(v[0] for v in per_day.values()),
        period_orders=len(orders),
        average_bill=round(paid_total / len(confirmed), 2) if confirmed else None,
        daily=[
            DayPoint(date=d, sales=v[0], orders=int(v[1]))
            for d, v in per_day.items()
        ],
        top_dishes=[
            DishStat(name=n, quantity=int(v[0]), sales=v[1]) for n, v in top
        ],
        hours=hours,
        payments=[
            MethodStat(method=m, amount=v[0], count=int(v[1]))
            for m, v in split.items()
        ],
        claimed_waiting=sum(p.status == "claimed" for p in payments),
        rejected_count=sum(p.status == "rejected" for p in payments),
    )