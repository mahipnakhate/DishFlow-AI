from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base
from .table_models import DiningTable


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    table_id: Mapped[int] = mapped_column(ForeignKey("dining_tables.id"))
    # pending_approval | new | preparing | ready | served | cancelled
    status: Mapped[str] = mapped_column(String(20), default="pending_approval")
    source: Mapped[str] = mapped_column(String(10))  # customer | staff
    allergy_note: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    is_settled: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    allergy_ack_by: Mapped[str | None] = mapped_column(String(100), default=None)

    table: Mapped[DiningTable] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    # No foreign key on purpose: old orders must survive if a dish is deleted.
    dish_id: Mapped[int] = mapped_column()
    dish_name: Mapped[str] = mapped_column(String(150))
    unit_price: Mapped[float] = mapped_column(Float)
    quantity: Mapped[int] = mapped_column()
    modifications: Mapped[str] = mapped_column(Text, default="")
    has_allergy: Mapped[bool] = mapped_column(Boolean, default=False)

    order: Mapped[Order] = relationship(back_populates="items")