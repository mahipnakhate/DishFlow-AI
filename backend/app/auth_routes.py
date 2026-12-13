from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import auth, models, ratelimit, schemas
from .database import get_db

router = APIRouter()


def _validate_new_user(data: schemas.NewUser, db: Session) -> str:
    email = data.email.strip().lower()
    if not data.name.strip():
        raise HTTPException(status_code=400, detail="Name is required")
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Enter a valid email")
    if len(data.password) < 8:
        raise HTTPException(
            status_code=400, detail="Password must be at least 8 characters"
        )
    if db.scalar(select(models.User.id).where(models.User.email == email)):
        raise HTTPException(status_code=409, detail="This email is already registered")
    return email


def _user_count(db: Session) -> int:
    return db.scalar(select(func.count(models.User.id))) or 0


@router.get("/auth/setup-needed")
def setup_needed(db: Session = Depends(get_db)):
    return {"setup_needed": _user_count(db) == 0}


@router.post("/auth/setup", response_model=schemas.TokenOut, status_code=201)
def setup_owner(data: schemas.NewUser, db: Session = Depends(get_db)):
    if _user_count(db) != 0:
        raise HTTPException(status_code=403, detail="Setup is already done")
    email = _validate_new_user(data, db)
    user = models.User(
        name=data.name.strip(),
        email=email,
        password_hash=auth.hash_password(data.password),
        role="owner",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return schemas.TokenOut(
        access_token=auth.create_token(user), role=user.role, name=user.name
    )


@router.post("/auth/login", response_model=schemas.TokenOut)
def login(
    data: schemas.LoginIn, request: Request, db: Session = Depends(get_db)
):
    email = data.email.strip().lower()[:200]
    ip = ratelimit.client_ip(request)
    account_key = f"{ip}|{email}"

    wait = max(
        ratelimit.login_by_account.wait_seconds(account_key),
        ratelimit.login_by_ip.wait_seconds(ip),
    )
    if wait > 0:
        minutes = int(wait // 60) + 1
        raise HTTPException(
            status_code=429,
            detail=f"Too many failed logins. Try again in about {minutes} minute(s).",
            headers={"Retry-After": str(int(wait) + 1)},
        )

    user = db.scalar(select(models.User).where(models.User.email == email))
    if (
        user is None
        or not user.is_active
        or not auth.verify_password(data.password, user.password_hash)
    ):
        ratelimit.login_by_account.record_failure(account_key)
        ratelimit.login_by_ip.record_failure(ip)
        raise HTTPException(status_code=401, detail="Wrong email or password")

    ratelimit.login_by_account.reset(account_key)
    return schemas.TokenOut(
        access_token=auth.create_token(user), role=user.role, name=user.name
    )


@router.get("/auth/me", response_model=schemas.UserOut)
def me(user: models.User = Depends(auth.get_current_user)):
    return user


# ---------- Staff accounts (owner only) ----------


@router.get("/staff", response_model=list[schemas.UserOut])
def list_staff(
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.require_roles("owner")),
):
    return db.scalars(select(models.User).where(models.User.role == "staff")).all()


@router.post("/staff", response_model=schemas.UserOut, status_code=201)
def create_staff(
    data: schemas.NewUser,
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.require_roles("owner")),
):
    email = _validate_new_user(data, db)
    user = models.User(
        name=data.name.strip(),
        email=email,
        password_hash=auth.hash_password(data.password),
        role="staff",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.delete("/staff/{user_id}", status_code=204)
def delete_staff(
    user_id: int,
    db: Session = Depends(get_db),
    _: models.User = Depends(auth.require_roles("owner")),
):
    user = db.get(models.User, user_id)
    if user is None or user.role != "staff":
        raise HTTPException(status_code=404, detail="Staff member not found")
    db.delete(user)
    db.commit()