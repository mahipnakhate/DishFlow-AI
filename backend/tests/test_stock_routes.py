from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models
from app.database import Base
from app.order_models import Order, OrderItem
from app.stock_models import RecipeAmount, StockCount  # noqa: F401
from app.stock_routes import (
    RecipeIn, RecipeItemIn, StockIn, get_recipe, save_count, save_recipe, stock_overview,
)
from app.table_models import DiningTable


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        yield session


def seed(db):
    paneer = models.Ingredient(name="Paneer")
    onion = models.Ingredient(name="Onion")
    dish = models.Dish(
        name="Paneer Masala", price=200,
        ingredients=[
            models.DishIngredient(ingredient=paneer),
            models.DishIngredient(ingredient=onion),
        ],
    )
    table = DiningTable(label="T1")
    db.add_all([paneer, onion, dish, table])
    db.commit()
    return paneer, onion, dish, table


def add_orders(db, dish, table, per_day, days=14, demo=False, status="served"):
    now = datetime.now(timezone.utc)
    for n in range(1, days + 1):
        db.add(Order(
            table_id=table.id, status=status, source="customer", is_demo=demo,
            created_at=now - timedelta(days=n),
            items=[OrderItem(dish_id=dish.id, dish_name=dish.name, unit_price=200, quantity=per_day)],
        ))
    db.commit()


def test_full_flow_gives_a_run_out_prediction(db):
    paneer, onion, dish, table = seed(db)
    add_orders(db, dish, table, per_day=4)            # 4 servings a day, 14 days
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    # 400 g a day, 1000 g left: out within 3 days
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.status == "soon" and row.days_until == 2
    assert row.daily_avg == 400


def test_ingredient_without_a_count_is_untracked(db):
    seed(db)
    assert {r.status for r in stock_overview(True, db).rows} == {"untracked"}


def test_counted_ingredient_without_recipe_amounts_is_unknown(db):
    paneer, *_ = seed(db)
    save_count(paneer.id, StockIn(quantity=500, unit="g"), db)
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.status == "unknown" and "recipe" in row.note


def test_new_orders_after_the_count_reduce_remaining(db):
    paneer, onion, dish, table = seed(db)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    db.add(Order(table_id=table.id, status="served", source="staff",
                 created_at=datetime.now(timezone.utc) + timedelta(seconds=5),
                 items=[OrderItem(dish_id=dish.id, dish_name="x", unit_price=1, quantity=3)]))
    db.commit()
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.remaining == 700


def test_pending_and_cancelled_orders_do_not_use_stock(db):
    paneer, onion, dish, table = seed(db)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    for status in ("pending_approval", "cancelled"):
        db.add(Order(table_id=table.id, status=status, source="customer",
                     created_at=datetime.now(timezone.utc) + timedelta(seconds=5),
                     items=[OrderItem(dish_id=dish.id, dish_name="x", unit_price=1, quantity=5)]))
    db.commit()
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.remaining == 1000


def test_demo_orders_never_reduce_a_real_count(db):
    paneer, onion, dish, table = seed(db)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    db.add(Order(table_id=table.id, status="served", source="customer", is_demo=True,
                 created_at=datetime.now(timezone.utc) + timedelta(seconds=5),
                 items=[OrderItem(dish_id=dish.id, dish_name="x", unit_price=1, quantity=9)]))
    db.commit()
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.remaining == 1000


def test_demo_toggle_changes_the_history_used(db):
    paneer, onion, dish, table = seed(db)
    add_orders(db, dish, table, per_day=4, demo=True)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    with_demo = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    without = next(r for r in stock_overview(False, db).rows if r.name == "Paneer")
    assert with_demo.status == "soon" and without.status == "unknown"


def test_recipe_amount_needs_a_stock_count_first(db):
    paneer, onion, dish, table = seed(db)
    with pytest.raises(HTTPException) as e:
        save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    assert e.value.status_code == 400 and "stock count" in e.value.detail


def test_recipe_rejects_an_ingredient_that_is_not_in_the_dish(db):
    paneer, onion, dish, table = seed(db)
    other = models.Ingredient(name="Sugar")
    db.add(other)
    db.commit()
    save_count(other.id, StockIn(quantity=10, unit="kg"), db)
    with pytest.raises(HTTPException) as e:
        save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=other.id, quantity=5)]), db)
    assert e.value.status_code == 400


def test_unit_cannot_change_once_recipe_amounts_exist(db):
    paneer, onion, dish, table = seed(db)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    with pytest.raises(HTTPException) as e:
        save_count(paneer.id, StockIn(quantity=1, unit="kg"), db)
    assert e.value.status_code == 400


def test_bad_unit_and_unknown_ingredient_are_refused(db):
    paneer, *_ = seed(db)
    with pytest.raises(HTTPException):
        save_count(paneer.id, StockIn(quantity=1, unit="stones"), db)
    with pytest.raises(HTTPException):
        save_count(999, StockIn(quantity=1, unit="g"), db)


def test_zero_amount_removes_the_recipe_row(db):
    paneer, onion, dish, table = seed(db)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    out = save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=0)]), db)
    assert [r.quantity for r in out.rows] == [None, None]
    assert db.query(RecipeAmount).count() == 0


def test_removing_an_ingredient_from_a_dish_stops_it_counting(db):
    paneer, onion, dish, table = seed(db)
    add_orders(db, dish, table, per_day=4)
    save_count(paneer.id, StockIn(quantity=1000, unit="g"), db)
    save_recipe(dish.id, RecipeIn(items=[RecipeItemIn(ingredient_id=paneer.id, quantity=100)]), db)
    dish.ingredients = [di for di in dish.ingredients if di.ingredient_id != paneer.id]
    db.commit()
    row = next(r for r in stock_overview(True, db).rows if r.name == "Paneer")
    assert row.status == "unknown"