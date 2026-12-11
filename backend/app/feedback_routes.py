from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .database import get_db
from .feedback_models import Feedback
from .payment_models import Payment
from .payment_routes import _now, _table_by_token

public_router = APIRouter()
owner_router = APIRouter()

TOPICS = ("taste", "service", "wait_time", "price", "hygiene")
WINDOW = timedelta(hours=2)


class FeedbackIn(BaseModel):
    rating: int = Field(ge=1, le=5)
    good_topics: list[str] = []
    bad_topics: list[str] = []
    comment: str | None = None


class FeedbackStatus(BaseModel):
    can_give: bool


class FeedbackItem(BaseModel):
    id: int
    table_label: str
    rating: int
    good_topics: list[str]
    bad_topics: list[str]
    comment: str | None
    created_at: datetime


class FeedbackSummary(BaseModel):
    count: int
    average: float | None
    stars: dict[int, int]
    good_topics: dict[str, int]
    bad_topics: dict[str, int]
    items: list[FeedbackItem]


def _open_payment(db: Session, table_id: int) -> Payment | None:
    """The latest confirmed payment of this table, if it is recent and has no feedback yet."""
    payment = db.scalar(
        select(Payment)
        .where(
            Payment.table_id == table_id,
            Payment.status == "confirmed",
            Payment.decided_at >= _now() - WINDOW,
        )
        .order_by(Payment.id.desc())
        .limit(1)
    )
    if payment is None:
        return None
    given = db.scalar(select(Feedback.id).where(Feedback.payment_id == payment.id))
    return None if given is not None else payment


def _clean_topics(values: list[str]) -> list[str]:
    unique = list(dict.fromkeys(values))
    if any(v not in TOPICS for v in unique):
        raise HTTPException(status_code=400, detail="Unknown topic")
    return unique


@public_router.get("/public/table/{token}/feedback-status", response_model=FeedbackStatus)
def feedback_status(token: str, db: Session = Depends(get_db)):
    table = _table_by_token(db, token)
    return FeedbackStatus(can_give=_open_payment(db, table.id) is not None)


@public_router.post("/public/table/{token}/feedback", status_code=201)
def give_feedback(token: str, data: FeedbackIn, db: Session = Depends(get_db)):
    table = _table_by_token(db, token)
    payment = _open_payment(db, table.id)
    if payment is None:
        raise HTTPException(
            status_code=400,
            detail="Feedback opens after your payment is confirmed.",
        )
    good = _clean_topics(data.good_topics)
    bad = _clean_topics(data.bad_topics)
    comment = (data.comment or "").strip() or None
    if comment is not None and len(comment) > 500:
        raise HTTPException(status_code=400, detail="Comment is too long (500 characters at most)")

    db.add(
        Feedback(
            payment_id=payment.id,
            table_label=table.label,
            rating=data.rating,
            good_topics=",".join(good),
            bad_topics=",".join(bad),
            comment=comment,
        )
    )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Feedback was already sent. Thank you!")
    return {"ok": True}


@owner_router.get("/feedback", response_model=FeedbackSummary)
def feedback_summary(db: Session = Depends(get_db)):
    rows = db.scalars(select(Feedback).order_by(Feedback.id.desc())).all()
    stars = {n: 0 for n in range(1, 6)}
    good = {t: 0 for t in TOPICS}
    bad = {t: 0 for t in TOPICS}
    for r in rows:
        stars[r.rating] += 1
        for t in r.good_topics.split(","):
            if t in good:
                good[t] += 1
        for t in r.bad_topics.split(","):
            if t in bad:
                bad[t] += 1
    average = round(sum(r.rating for r in rows) / len(rows), 2) if rows else None
    items = [
        FeedbackItem(
            id=r.id,
            table_label=r.table_label,
            rating=r.rating,
            good_topics=[t for t in r.good_topics.split(",") if t],
            bad_topics=[t for t in r.bad_topics.split(",") if t],
            comment=r.comment,
            created_at=r.created_at,
        )
        for r in rows[:100]
    ]
    return FeedbackSummary(
        count=len(rows), average=average, stars=stars,
        good_topics=good, bad_topics=bad, items=items,
    )