import random
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select

from app import models
from app.database import Base, SessionLocal, engine
from app.feedback_models import Feedback
from app.order_models import Order, OrderItem
from app.payment_models import Payment
from app.table_models import DiningTable

DEMO_LABEL = "Demo table"
DAYS = 30
HOURS = list(range(11, 23))
HOUR_WEIGHTS = [3, 6, 8, 5, 2, 1, 1, 3, 6, 8, 6, 2]  # lunch and dinner peaks


def to_utc(local_naive: datetime) -> datetime:
    return local_naive.astimezone(timezone.utc).replace(tzinfo=None)


def clear(db) -> None:
    # Demo feedback must go first. Its payment ids could otherwise be reused later and
    # would block a real customer's feedback.
    pay_ids = list(db.scalars(select(Payment.id).where(Payment.is_demo.is_(True))).all())
    if pay_ids:
        db.execute(delete(Feedback).where(Feedback.payment_id.in_(pay_ids)))
    for order in db.scalars(select(Order).where(Order.is_demo.is_(True))).all():
        db.delete(order)
    for pay in db.scalars(select(Payment).where(Payment.is_demo.is_(True))).all():
        db.delete(pay)
    db.flush()
    table = db.scalar(select(DiningTable).where(DiningTable.label == DEMO_LABEL))
    if table is not None:
        db.delete(table)
    db.commit()


def generate(db) -> None:
    dishes = db.scalars(select(models.Dish)).all()
    if not dishes:
        sys.exit("Add some dishes in the owner dashboard first.")

    clear(db)
    table = DiningTable(label=DEMO_LABEL, is_active=False)
    db.add(table)
    db.flush()

    rng = random.Random(42)
    weights = [rng.uniform(0.5, 3.0) for _ in dishes]
    now = datetime.now()
    made = 0

    for back in range(DAYS - 1, -1, -1):
        day = (now - timedelta(days=back)).date()
        busy = day.weekday() >= 5
        count = max(3, int(rng.gauss(22 if busy else 14, 3)))
        for _ in range(count):
            hour = rng.choices(HOURS, weights=HOUR_WEIGHTS)[0]
            when = datetime(day.year, day.month, day.day, hour, rng.randint(0, 59))
            if when > now:
                continue

            wanted: dict[int, int] = {}
            for dish in rng.choices(dishes, weights=weights, k=rng.randint(1, 4)):
                wanted[dish.id] = wanted.get(dish.id, 0) + rng.choice([1, 1, 1, 2, 2, 3])
            by_id = {d.id: d for d in dishes}
            items = [
                OrderItem(
                    dish_id=i,
                    dish_name=by_id[i].name,
                    unit_price=by_id[i].price,
                    quantity=q,
                    modifications="",
                    has_allergy=False,
                )
                for i, q in wanted.items()
            ]
            total = sum(i.unit_price * i.quantity for i in items)

            db.add(
                Order(
                    table_id=table.id,
                    status="served",
                    source="customer",
                    created_at=to_utc(when),
                    is_settled=True,
                    is_demo=True,
                    items=items,
                )
            )
            db.add(
                Payment(
                    table_id=table.id,
                    amount=total,
                    method="upi" if rng.random() < 0.7 else "cash",
                    status="confirmed",
                    created_at=to_utc(when + timedelta(minutes=40)),
                    decided_at=to_utc(when + timedelta(minutes=45)),
                    decided_by="Demo",
                    is_demo=True,
                )
            )
            made += 1

    db.commit()
    print(f"Created {made} demo orders over {DAYS} days.")
    print("Remove them any time with: python seed_demo.py --clear")


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        if "--clear" in sys.argv:
            clear(session)
            print("Demo data removed.")
        else:
            generate(session)