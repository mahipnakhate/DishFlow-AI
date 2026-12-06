import secrets

from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def new_token() -> str:
    return secrets.token_urlsafe(16)


class DiningTable(Base):
    __tablename__ = "dining_tables"

    id: Mapped[int] = mapped_column(primary_key=True)
    label: Mapped[str] = mapped_column(String(50), unique=True)
    token: Mapped[str] = mapped_column(String(64), unique=True, default=new_token)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)