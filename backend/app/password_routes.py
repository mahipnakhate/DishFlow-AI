from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from . import auth, models
from .database import get_db

router = APIRouter()


class PasswordReset(BaseModel):
    password: str


@router.put("/staff/{user_id}/password", status_code=204)
def reset_staff_password(
    user_id: int,
    data: PasswordReset,
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.require_roles("owner")),
):
    user = db.get(models.User, user_id)
    if user is None or user.role != "staff":
        raise HTTPException(status_code=404, detail="Staff member not found")
    if len(data.password) < 8:
        raise HTTPException(
            status_code=400, detail="Password must be at least 8 characters"
        )
    user.password_hash = auth.hash_password(data.password)
    db.commit()