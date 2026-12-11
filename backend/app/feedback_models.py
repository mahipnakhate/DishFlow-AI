from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base
from .order_models import utcnow


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    # unique: one feedback per confirmed payment
    payment_id: Mapped[int] = mapped_column(ForeignKey("payments.id"), unique=True)
    table_label: Mapped[str] = mapped_column(String(50))
    rating: Mapped[int] = mapped_column()
    good_topics: Mapped[str] = mapped_column(String(200), default="")
    bad_topics: Mapped[str] = mapped_column(String(200), default="")
    comment: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)