import getpass

from sqlalchemy import select

from app import auth, models
from app.database import SessionLocal

email = input("Owner email: ").strip().lower()
password = getpass.getpass("New password (at least 8 characters): ")
confirm = getpass.getpass("Repeat the new password: ")

if len(password) < 8:
    raise SystemExit("Password must be at least 8 characters.")
if len(password.encode()) > 72:
    raise SystemExit("Password is too long.")
if password != confirm:
    raise SystemExit("The two passwords do not match.")

with SessionLocal() as db:
    user = db.scalar(
        select(models.User).where(
            models.User.email == email, models.User.role == "owner"
        )
    )
    if user is None:
        raise SystemExit("No owner account found with that email.")
    user.password_hash = auth.hash_password(password)
    db.commit()
    print("Password updated. You can log in now.")