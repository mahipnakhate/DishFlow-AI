import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, models
from .database import get_db
from .order_models import Order
from .payment_models import AppSetting, Payment
from .table_models import DiningTable

public_router = APIRouter()
staff_router = APIRouter()
owner_router = APIRouter()

BILLABLE = ("new", "preparing", "ready", "served")
UPI_PATTERN = re.compile(r"^[A-Za-z0-9._\-]{2,64}@[A-Za-z]{2,64}$")
RECENT = timedelta(minutes=30)
PAID_SHOWN = timedelta(minutes=60)


def _now() -> datetime:
    # naive UTC, the same way SQLite returns stored times
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ---------- Schemas ----------


class BillLine(BaseModel):
    dish_name: str
    quantity: int
    amount: float


class UpiInfo(BaseModel):
    upi_id: str
    payee_name: str
    uri: str


class PaymentPublic(BaseModel):
    status: str
    amount: float
    method: str


class BillOut(BaseModel):
    table_label: str
    total: float
    lines: list[BillLine]
    can_pay: bool
    wait_reason: str | None
    upi: UpiInfo | None
    payment: PaymentPublic | None


class ClaimIn(BaseModel):
    txn_last4: str | None = None


class BoardTable(BaseModel):
    table_id: int
    label: str
    state: str  # free | unpaid | claimed | paid
    total: float
    order_count: int
    payment_id: int | None = None
    claimed_amount: float | None = None
    txn_last4: str | None = None
    claimed_at: datetime | None = None


class BoardOut(BaseModel):
    tables: list[BoardTable]
    unpaid_count: int
    claimed_count: int
    paid_count: int
    outstanding: float
    collected_upi_today: float
    collected_cash_today: float


class PaymentSettings(BaseModel):
    upi_id: str | None = None
    payee_name: str | None = None


class PaymentSettingsIn(BaseModel):
    upi_id: str
    payee_name: str


# ---------- Helpers ----------


def _table_by_token(db: Session, token: str) -> DiningTable:
    table = db.scalar(
        select(DiningTable).where(
            DiningTable.token == token, DiningTable.is_active.is_(True)
        )
    )
    if table is None:
        raise HTTPException(status_code=404, detail="This QR code is not valid")
    return table


def _unsettled(db: Session, table_id: int) -> list[Order]:
    return list(
        db.scalars(
            select(Order).where(
                Order.table_id == table_id, Order.is_settled.is_(False)
            )
        ).all()
    )


def _billable(orders: list[Order]) -> list[Order]:
    return [o for o in orders if o.status in BILLABLE]


def _total(orders: list[Order]) -> float:
    return sum(i.unit_price * i.quantity for o in orders for i in o.items)


def _wait_reason(orders: list[Order]) -> str | None:
    if any(o.status == "pending_approval" for o in orders):
        return "An order is still waiting for staff to confirm it."
    if any(o.status in ("new", "preparing", "ready") for o in orders):
        return "Some of your food has not been served yet."
    return None


def _can_bill(orders: list[Order]) -> tuple[float, str | None]:
    billable = _billable(orders)
    total = _total(billable)
    if total <= 0:
        return total, "There is nothing to pay yet."
    return total, _wait_reason(orders)


def _setting(db: Session, key: str) -> str | None:
    row = db.get(AppSetting, key)
    return row.value if row else None


def _upi_info(db: Session, total: float, label: str) -> UpiInfo | None:
    upi_id = _setting(db, "upi_id")
    if not upi_id:
        return None
    name = _setting(db, "payee_name") or "Restaurant"
    uri = (
        f"upi://pay?pa={quote(upi_id, safe='@')}&pn={quote(name)}"
        f"&am={total:.2f}&cu=INR&tn={quote(label + ' bill')}"
    )
    return UpiInfo(upi_id=upi_id, payee_name=name, uri=uri)


def _latest_payment(db: Session, table_id: int) -> Payment | None:
    return db.scalar(
        select(Payment)
        .where(Payment.table_id == table_id)
        .order_by(Payment.id.desc())
        .limit(1)
    )


def _settle(db: Session, table_id: int, order_ids: list[int]) -> None:
    for o in db.scalars(
        select(Order).where(Order.id.in_(order_ids), Order.table_id == table_id)
    ).all():
        o.is_settled = True
    # declined orders are never billed, so close them with the bill
    for o in db.scalars(
        select(Order).where(
            Order.table_id == table_id,
            Order.status == "cancelled",
            Order.is_settled.is_(False),
        )
    ).all():
        o.is_settled = True


def _ids(orders: list[Order]) -> str:
    return ",".join(str(o.id) for o in orders)


def _parse_ids(text: str) -> list[int]:
    return [int(x) for x in text.split(",") if x.strip().isdigit()]


# ---------- Customer ----------


@public_router.get("/public/table/{token}/bill", response_model=BillOut)
def table_bill(token: str, db: Session = Depends(get_db)):
    table = _table_by_token(db, token)
    orders = _unsettled(db, table.id)
    billable = _billable(orders)
    total, reason = _can_bill(orders)

    merged: dict[tuple[str, float], int] = {}
    for o in billable:
        for i in o.items:
            key = (i.dish_name, i.unit_price)
            merged[key] = merged.get(key, 0) + i.quantity
    lines = [
        BillLine(dish_name=n, quantity=q, amount=p * q)
        for (n, p), q in merged.items()
    ]

    payment = None
    latest = _latest_payment(db, table.id)
    if latest is not None:
        when = latest.decided_at or latest.created_at.replace(tzinfo=None)
        recent = _now() - when <= RECENT
        if latest.status == "claimed" or (
            recent and (latest.status == "confirmed") == (total <= 0)
        ):
            payment = PaymentPublic(
                status=latest.status, amount=latest.amount, method=latest.method
            )

    return BillOut(
        table_label=table.label,
        total=total,
        lines=lines,
        can_pay=reason is None,
        wait_reason=reason if total > 0 else None,
        upi=_upi_info(db, total, table.label) if total > 0 else None,
        payment=payment,
    )


@public_router.post("/public/table/{token}/pay-claim", response_model=PaymentPublic, status_code=201)
def claim_payment(token: str, data: ClaimIn = ClaimIn(), db: Session = Depends(get_db)):
    table = _table_by_token(db, token)
    last4 = (data.txn_last4 or "").strip() or None
    if last4 is not None and not re.fullmatch(r"\d{4}", last4):
        raise HTTPException(status_code=400, detail="Enter exactly 4 digits, or leave it empty")

    latest = _latest_payment(db, table.id)
    if latest is not None and latest.status == "claimed":
        raise HTTPException(status_code=409, detail="Your payment is already waiting for staff")

    orders = _unsettled(db, table.id)
    total, reason = _can_bill(orders)
    if reason is not None:
        raise HTTPException(status_code=400, detail=reason)

    payment = Payment(
        table_id=table.id,
        amount=total,
        method="upi",
        status="claimed",
        txn_last4=last4,
        order_ids=_ids(_billable(orders)),
    )
    db.add(payment)
    db.commit()
    return PaymentPublic(status="claimed", amount=total, method="upi")


# ---------- Staff and owner ----------


@staff_router.get("/payments/board", response_model=BoardOut)
def payment_board(db: Session = Depends(get_db)):
    tables = db.scalars(
        select(DiningTable)
        .where(DiningTable.is_active.is_(True))
        .order_by(DiningTable.id)
    ).all()

    rows: list[BoardTable] = []
    for t in tables:
        orders = _unsettled(db, t.id)
        billable = _billable(orders)
        total = _total(billable)
        latest = _latest_payment(db, t.id)

        row = BoardTable(
            table_id=t.id, label=t.label, state="free", total=total,
            order_count=len(billable),
        )
        if latest is not None and latest.status == "claimed":
            row.state = "claimed"
            row.payment_id = latest.id
            row.claimed_amount = latest.amount
            row.txn_last4 = latest.txn_last4
            row.claimed_at = latest.created_at
        elif total > 0:
            row.state = "unpaid"
        elif (
            latest is not None
            and latest.status == "confirmed"
            and latest.decided_at is not None
            and _now() - latest.decided_at <= PAID_SHOWN
        ):
            row.state = "paid"
        rows.append(row)

    start_local = datetime.now().astimezone().replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
    todays = db.scalars(
        select(Payment).where(
            Payment.status == "confirmed", Payment.decided_at >= start_utc
        )
    ).all()

    return BoardOut(
        tables=rows,
        unpaid_count=sum(r.state == "unpaid" for r in rows),
        claimed_count=sum(r.state == "claimed" for r in rows),
        paid_count=sum(r.state == "paid" for r in rows),
        outstanding=sum(r.total for r in rows if r.state in ("unpaid", "claimed")),
        collected_upi_today=sum(p.amount for p in todays if p.method == "upi"),
        collected_cash_today=sum(p.amount for p in todays if p.method == "cash"),
    )


def _claimed(db: Session, payment_id: int) -> Payment:
    payment = db.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    if payment.status != "claimed":
        raise HTTPException(status_code=400, detail="This payment was already handled")
    return payment


@staff_router.post("/payments/{payment_id}/confirm", status_code=204)
def confirm_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.get_current_user),
):
    payment = _claimed(db, payment_id)
    _settle(db, payment.table_id, _parse_ids(payment.order_ids))
    payment.status = "confirmed"
    payment.decided_at = _now()
    payment.decided_by = user.name
    db.commit()


@staff_router.post("/payments/{payment_id}/reject", status_code=204)
def reject_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.get_current_user),
):
    payment = _claimed(db, payment_id)
    payment.status = "rejected"
    payment.decided_at = _now()
    payment.decided_by = user.name
    db.commit()


@staff_router.post("/payments/cash/{table_id}", status_code=204)
def pay_cash(
    table_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(auth.get_current_user),
):
    table = db.get(DiningTable, table_id)
    if table is None or not table.is_active:
        raise HTTPException(status_code=404, detail="Table not found")
    orders = _unsettled(db, table_id)
    total, reason = _can_bill(orders)
    if reason is not None:
        raise HTTPException(status_code=400, detail=reason)

    latest = _latest_payment(db, table_id)
    if latest is not None and latest.status == "claimed":
        latest.status = "rejected"
        latest.decided_at = _now()
        latest.decided_by = f"{user.name} (replaced by cash)"

    billable = _billable(orders)
    db.add(
        Payment(
            table_id=table_id,
            amount=total,
            method="cash",
            status="confirmed",
            order_ids=_ids(billable),
            decided_at=_now(),
            decided_by=user.name,
        )
    )
    _settle(db, table_id, [o.id for o in billable])
    db.commit()


# ---------- Owner only: where the money goes ----------


@owner_router.get("/settings/payment", response_model=PaymentSettings)
def get_payment_settings(db: Session = Depends(get_db)):
    return PaymentSettings(
        upi_id=_setting(db, "upi_id"), payee_name=_setting(db, "payee_name")
    )


@owner_router.put("/settings/payment", response_model=PaymentSettings)
def save_payment_settings(data: PaymentSettingsIn, db: Session = Depends(get_db)):
    upi_id = data.upi_id.strip()
    name = data.payee_name.strip()
    if not UPI_PATTERN.fullmatch(upi_id):
        raise HTTPException(status_code=400, detail="Enter a valid UPI ID, like name@bank")
    if not name or len(name) > 50:
        raise HTTPException(status_code=400, detail="Enter the shop name (up to 50 characters)")
    db.merge(AppSetting(key="upi_id", value=upi_id))
    db.merge(AppSetting(key="payee_name", value=name))
    db.commit()
    return PaymentSettings(upi_id=upi_id, payee_name=name)