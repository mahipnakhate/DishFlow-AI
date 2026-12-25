"""Creates demo feedback for the demo payments made by seed_demo.py.

    python seed_demo_feedback.py           create (replaces earlier demo feedback)
    python seed_demo_feedback.py --clear   remove it

The demo comments are made up, and waiting-time complaints are made to rise in the last
7 days so the trend feature has something to show. Say "demo data" next to any screenshot.
"""
import random
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app.database import Base, SessionLocal, engine
from app.feedback_models import Feedback
from app.payment_models import Payment

TOPICS = ["taste", "service", "wait_time", "price", "hygiene"]

GOOD = {
    "taste": ["The food was delicious", "Tasty food, will come again", "khana bahut accha tha", "Loved the flavours"],
    "service": ["Staff were friendly and helpful", "Great service", "The waiter was very polite"],
    "wait_time": ["Food arrived quickly", "No waiting at all", "Very prompt"],
    "price": ["Reasonable prices", "Good value for money", "paisa vasool"],
    "hygiene": ["Very clean place", "Hygienic and clean kitchen", "bahut saaf jagah"],
}
BAD = {
    "taste": ["Food was bland", "The food was cold", "Too salty"],
    "service": ["The waiter was rude", "Staff ignored us", "Service wasn't good"],
    "wait_time": ["We waited a long time", "The food took forever", "Waited 40 minutes for a simple dish", "bahut der lagi"],
    "price": ["Too expensive", "Prices are a bit high", "Not worth the money"],
    "hygiene": ["The table was dirty", "Washroom was dirty", "Found a hair in the food"],
}


def demo_payment_ids(db) -> list[int]:
    return list(db.scalars(select(Payment.id).where(Payment.is_demo.is_(True))).all())


def clear(db) -> None:
    ids = demo_payment_ids(db)
    if ids:
        db.execute(delete(Feedback).where(Feedback.payment_id.in_(ids)))
    db.commit()


def generate(db) -> int:
    payments = db.scalars(
        select(Payment).where(Payment.is_demo.is_(True), Payment.status == "confirmed")
    ).all()
    if not payments:
        sys.exit("No demo payments found. Run python seed_demo.py first.")
    clear(db)

    rng = random.Random(7)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    made = 0
    for p in payments:
        if p.decided_at is None or rng.random() > 0.45:
            continue
        recent = now - p.decided_at < timedelta(days=7)
        bad = {t for t in TOPICS if rng.random() < (0.45 if recent and t == "wait_time" else 0.08 if t == "wait_time" else 0.10)}
        good = {t for t in TOPICS if t not in bad and rng.random() < 0.3}
        rating = rng.choice([2, 3]) if bad else rng.choice([4, 5, 5])

        comment = None
        if rng.random() < 0.6:
            if bad:
                comment = rng.choice(BAD[rng.choice(sorted(bad))])
            elif good:
                comment = rng.choice(GOOD[rng.choice(sorted(good))])

        db.add(
            Feedback(
                payment_id=p.id,
                table_label="Demo table",
                rating=rating,
                good_topics=",".join(sorted(good)),
                bad_topics=",".join(sorted(bad)),
                comment=comment,
                created_at=(p.decided_at + timedelta(minutes=10)).replace(tzinfo=timezone.utc),
            )
        )
        made += 1
    db.commit()
    return made


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        if "--clear" in sys.argv:
            clear(session)
            print("Demo feedback removed.")
        else:
            count = generate(session)
            print(f"Created {count} demo feedback entries.")
            print("Remove them any time with: python seed_demo_feedback.py --clear")