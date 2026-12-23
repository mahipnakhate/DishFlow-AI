from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import models
from .analytics_routes import BILLABLE, _local
from .database import get_db
from .order_models import Order
from .stock_logic import predict_runout
from .stock_models import UNITS, RecipeAmount, StockCount

router = APIRouter()

LOOKBACK_DAYS = 60
SEVERITY = {"out": 0, "soon": 1, "low": 2, "unknown": 3, "ok": 4, "untracked": 5}


class StockRow(BaseModel):
    ingredient_id: int
    name: str
    unit: str | None = None
    counted_quantity: float | None = None
    counted_at: datetime | None = None
    remaining: float | None = None
    status: str
    daily_avg: float | None = None
    days_until: int | None = None
    runout_date: str | None = None
    note: str | None = None
    recipe_dishes: int = 0


class StockOut(BaseModel):
    rows: list[StockRow]
    has_demo: bool


class StockIn(BaseModel):
    quantity: float = Field(ge=0, le=10_000_000)
    unit: str


class RecipeRowOut(BaseModel):
    ingredient_id: int
    name: str
    unit: str | None
    quantity: float | None


class RecipeOut(BaseModel):
    dish_name: str
    rows: list[RecipeRowOut]


class RecipeItemIn(BaseModel):
    ingredient_id: int
    quantity: float = Field(ge=0, le=1_000_000)


class RecipeIn(BaseModel):
    items: list[RecipeItemIn] = Field(max_length=50)


def _now_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _naive_utc(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _usage(db: Session, demo: bool, counted_at: dict[int, datetime]):
    """Ingredient use worked out from orders and recipe amounts.

    Returns (daily use per ingredient for the forecast, use since each ingredient's last
    count, number of dishes that have a recipe amount for each ingredient)."""
    valid = {
        (di.dish_id, di.ingredient_id)
        for di in db.scalars(select(models.DishIngredient)).all()
    }
    per_dish: dict[int, list[tuple[int, float]]] = defaultdict(list)
    in_recipes: dict[int, int] = defaultdict(int)
    for r in db.scalars(select(RecipeAmount)).all():
        if (r.dish_id, r.ingredient_id) in valid:
            per_dish[r.dish_id].append((r.ingredient_id, r.quantity))
            in_recipes[r.ingredient_id] += 1

    start = _now_utc() - timedelta(days=LOOKBACK_DAYS)
    orders = db.scalars(
        select(Order).where(Order.status.in_(BILLABLE), Order.created_at >= start)
    ).all()

    history: dict[int, dict[date, float]] = defaultdict(lambda: defaultdict(float))
    since_count: dict[int, float] = defaultdict(float)
    for o in orders:
        created = _naive_utc(o.created_at)
        day = _local(o.created_at).date()
        for item in o.items:
            for ing_id, qty in per_dish.get(item.dish_id, []):
                used = qty * item.quantity
                if demo or not o.is_demo:
                    history[ing_id][day] += used
                counted = counted_at.get(ing_id)
                # demo orders never reduce a real count
                if counted is not None and not o.is_demo and created > counted:
                    since_count[ing_id] += used
    return history, since_count, in_recipes


@router.get("/stock", response_model=StockOut)
def stock_overview(demo: bool = True, db: Session = Depends(get_db)):
    today = datetime.now().astimezone().date()
    ingredients = db.scalars(
        select(models.Ingredient).order_by(models.Ingredient.name)
    ).all()
    counts = {c.ingredient_id: c for c in db.scalars(select(StockCount)).all()}
    history, since_count, in_recipes = _usage(
        db, demo, {i: c.counted_at for i, c in counts.items()}
    )

    rows: list[StockRow] = []
    for ing in ingredients:
        c = counts.get(ing.id)
        if c is None:
            rows.append(
                StockRow(
                    ingredient_id=ing.id, name=ing.name, status="untracked",
                    recipe_dishes=in_recipes.get(ing.id, 0),
                )
            )
            continue
        remaining = c.quantity - since_count.get(ing.id, 0.0)
        if in_recipes.get(ing.id, 0) == 0 and remaining > 0:
            status, note = "unknown", "Add recipe amounts for the dishes that use it."
            days_until = runout = avg = None
        else:
            result = predict_runout(dict(history.get(ing.id, {})), remaining, today)
            status, note = result.status, result.note
            days_until = result.days_until
            runout = result.runout_date.isoformat() if result.runout_date else None
            avg = result.daily_avg
            if status == "out" and c.quantity > 0:
                note = "The last count is used up on paper. Count again to update."
        rows.append(
            StockRow(
                ingredient_id=ing.id, name=ing.name, unit=c.unit,
                counted_quantity=c.quantity, counted_at=c.counted_at,
                remaining=round(remaining, 2), status=status,
                daily_avg=round(avg, 2) if avg is not None else None,
                days_until=days_until, runout_date=runout, note=note,
                recipe_dishes=in_recipes.get(ing.id, 0),
            )
        )

    rows.sort(
        key=lambda r: (
            SEVERITY[r.status],
            r.days_until if r.days_until is not None else 99,
            r.name.lower(),
        )
    )
    has_demo = (
        db.scalar(select(Order.id).where(Order.is_demo.is_(True)).limit(1)) is not None
    )
    return StockOut(rows=rows, has_demo=has_demo)


@router.put("/stock/{ingredient_id}")
def save_count(ingredient_id: int, data: StockIn, db: Session = Depends(get_db)):
    if data.unit not in UNITS:
        raise HTTPException(status_code=400, detail="Choose a unit from the list")
    if db.get(models.Ingredient, ingredient_id) is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    existing = db.get(StockCount, ingredient_id)
    if existing is not None and existing.unit != data.unit:
        used = db.scalar(
            select(RecipeAmount.dish_id)
            .where(RecipeAmount.ingredient_id == ingredient_id)
            .limit(1)
        )
        if used is not None:
            raise HTTPException(
                status_code=400,
                detail=f"Recipe amounts for this ingredient are in {existing.unit}. "
                "Keep the same unit, or clear the recipe amounts first.",
            )
    if existing is None:
        db.add(
            StockCount(
                ingredient_id=ingredient_id, quantity=data.quantity,
                unit=data.unit, counted_at=_now_utc(),
            )
        )
    else:
        existing.quantity = data.quantity
        existing.unit = data.unit
        existing.counted_at = _now_utc()
    db.commit()
    return {"ok": True}


def _recipe_out(db: Session, dish: models.Dish) -> RecipeOut:
    units = {c.ingredient_id: c.unit for c in db.scalars(select(StockCount)).all()}
    amounts = {
        r.ingredient_id: r.quantity
        for r in db.scalars(select(RecipeAmount).where(RecipeAmount.dish_id == dish.id)).all()
    }
    return RecipeOut(
        dish_name=dish.name,
        rows=[
            RecipeRowOut(
                ingredient_id=di.ingredient_id,
                name=di.ingredient.name,
                unit=units.get(di.ingredient_id),
                quantity=amounts.get(di.ingredient_id),
            )
            for di in dish.ingredients
        ],
    )


@router.get("/recipes/{dish_id}", response_model=RecipeOut)
def get_recipe(dish_id: int, db: Session = Depends(get_db)):
    dish = db.get(models.Dish, dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")
    return _recipe_out(db, dish)


@router.put("/recipes/{dish_id}", response_model=RecipeOut)
def save_recipe(dish_id: int, data: RecipeIn, db: Session = Depends(get_db)):
    dish = db.get(models.Dish, dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")
    in_dish = {di.ingredient_id: di.ingredient.name for di in dish.ingredients}
    ids = [i.ingredient_id for i in data.items]
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=400, detail="An ingredient appears twice")
    units = {c.ingredient_id for c in db.scalars(select(StockCount)).all()}
    for item in data.items:
        if item.ingredient_id not in in_dish:
            raise HTTPException(status_code=400, detail="That ingredient is not in this dish")
        if item.quantity > 0 and item.ingredient_id not in units:
            raise HTTPException(
                status_code=400,
                detail=f"Set a stock count for {in_dish[item.ingredient_id]} first. "
                "It also sets the unit.",
            )
    db.execute(delete(RecipeAmount).where(RecipeAmount.dish_id == dish_id))
    for item in data.items:
        if item.quantity > 0:
            db.add(
                RecipeAmount(
                    dish_id=dish_id, ingredient_id=item.ingredient_id,
                    quantity=item.quantity,
                )
            )
    db.commit()
    return _recipe_out(db, dish)