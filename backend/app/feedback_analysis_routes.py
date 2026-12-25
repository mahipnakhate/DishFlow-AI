from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .analytics_routes import _local
from .database import get_db
from .feedback_analysis import Item, summarize
from .feedback_models import Feedback
from .payment_models import Payment

router = APIRouter()


class TopicStat(BaseModel):
    topic: str
    label: str
    trend: str  # rising | falling | steady
    complaints_this: int
    complaints_prev: int
    praise_this: int
    praise_prev: int
    complaints_total: int
    praise_total: int
    examples: list[str]


class AnalysisOut(BaseModel):
    reviews: int
    commented: int
    window_days: int
    has_demo: bool
    rating_split: dict[str, int]
    text_split: dict[str, int]
    topics: list[TopicStat]
    insights: list[str]


def _topics(text: str) -> set[str]:
    return {t for t in text.split(",") if t}


@router.get("/feedback/analysis", response_model=AnalysisOut)
def feedback_analysis(demo: bool = True, db: Session = Depends(get_db)):
    query = select(Feedback, Payment.is_demo).join(
        Payment, Payment.id == Feedback.payment_id
    )
    if not demo:
        query = query.where(Payment.is_demo.is_(False))
    items = [
        Item(
            day=_local(f.created_at).date(),
            rating=f.rating,
            good=_topics(f.good_topics),
            bad=_topics(f.bad_topics),
            comment=f.comment,
        )
        for f, _ in db.execute(query).all()
    ]
    has_demo = (
        db.scalar(
            select(Payment.id)
            .join(Feedback, Feedback.payment_id == Payment.id)
            .where(Payment.is_demo.is_(True))
            .limit(1)
        )
        is not None
    )
    today = datetime.now().astimezone().date()
    return AnalysisOut(has_demo=has_demo, **summarize(items, today))