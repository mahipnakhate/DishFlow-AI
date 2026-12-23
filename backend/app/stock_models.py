from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

UNITS = ("g", "kg", "ml", "l", "pcs")


class StockCount(Base):
    """The last time the owner counted an ingredient. Remaining stock is worked out
    from this count minus what the orders used since, so nothing is ever overwritten."""

    __tablename__ = "stock_counts"

    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)
    quantity: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(5))
    counted_at: Mapped[datetime] = mapped_column(DateTime)  # naive UTC


class RecipeAmount(Base):
    """How much of an ingredient one serving of a dish uses, in the ingredient's stock unit."""

    __tablename__ = "recipe_amounts"

    dish_id: Mapped[int] = mapped_column(ForeignKey("dishes.id"), primary_key=True)
    ingredient_id: Mapped[int] = mapped_column(ForeignKey("ingredients.id"), primary_key=True)
    quantity: Mapped[float] = mapped_column(Float)