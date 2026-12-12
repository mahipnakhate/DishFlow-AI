import calendar
from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .analytics_routes import BILLABLE, _local, _order_total
from .database import get_db
from .order_models import Order
from .payment_models import AppSetting

router = APIRouter()

WEEKS = 4
MIN_HISTORY_DAYS = 21
BACKTEST_DAYS = 7
HORIZON = 7
LOOKBACK_DAYS = 60


class ForecastDay(BaseModel):
    date: str
    predicted: float


class Backtest(BaseModel):
    days: int
    weekday_wape: float | None
    recent_wape: float | None
    better: str | None


class TargetOut(BaseModel):
    target: float | None
    month_label: str
    month_sales: float
    percent: float | None
    days_left: int
    projected: float | None
    needed_per_day: float | None


class ForecastOut(BaseModel):
    ready: bool
    message: str | None
    history_days: int
    has_demo: bool
    method: str | None
    forecast: list[ForecastDay]
    backtest: Backtest | None
    target: TargetOut


class TargetIn(BaseModel):
    amount: float


# ---------- The two prediction methods (plain functions, easy to test) ----------


def weekday_avg(series: dict[date, float], day: date, last: date) -> float | None:
    """Average of the same weekday over the last WEEKS weeks, using data up to `last`."""
    d = day
    while d > last:
        d -= timedelta(days=7)
    values = [
        series[x]
        for x in (d - timedelta(days=7 * k) for k in range(WEEKS))
        if x in series
    ]
    return sum(values) / len(values) if len(values) >= 2 else None


def recent_avg(series: dict[date, float], day: date, last: date) -> float | None:
    """Flat average of the 7 days up to `last`. This is the baseline."""
    values = [
        series[x]
        for x in (last - timedelta(days=k) for k in range(7))
        if x in series
    ]
    return sum(values) / len(values) if len(values) >= 3 else None


METHODS = {"weekday": weekday_avg, "recent": recent_avg}


def _wape(pairs: list[tuple[float, float]]) -> float | None:
    actual = sum(a for a, _ in pairs)
    if not pairs or actual <= 0:
        return None
    return round(sum(abs(a - p) for a, p in pairs) / actual * 100, 1)


# ---------- Data ----------


def _raw_daily(db: Session, demo: bool, start_day: date) -> dict[date, float]:
    start_local = datetime.combine(start_day, time.min).astimezone()
    start_utc = start_local.astimezone(timezone.utc).replace(tzinfo=None)
    query = select(Order).where(
        Order.status.in_(BILLABLE), Order.created_at >= start_utc
    )
    if not demo:
        query = query.where(Order.is_demo.is_(False))
    out: dict[date, float] = defaultdict(float)
    for o in db.scalars(query).all():
        out[_local(o.created_at).date()] += _order_total(o)
    return out


def _target_value(db: Session) -> float | None:
    row = db.get(AppSetting, "monthly_target")
    try:
        return float(row.value) if row else None
    except ValueError:
        return None


# ---------- Routes ----------


@router.put("/settings/target")
def save_target(data: TargetIn, db: Session = Depends(get_db)):
    if not (0 < data.amount <= 100_000_000):
        raise HTTPException(status_code=400, detail="Enter a target above 0")
    db.merge(AppSetting(key="monthly_target", value=str(round(data.amount, 2))))
    db.commit()
    return {"target": round(data.amount, 2)}


@router.get("/forecast", response_model=ForecastOut)
def forecast(demo: bool = True, db: Session = Depends(get_db)):
    today = datetime.now().astimezone().date()
    yesterday = today - timedelta(days=1)
    raw = _raw_daily(db, demo, today - timedelta(days=LOOKBACK_DAYS))

    # history = complete days only, starting at the first day with sales
    active = [d for d, v in raw.items() if d < today and v > 0]
    series: dict[date, float] = {}
    if active:
        day = min(active)
        while day <= yesterday:
            series[day] = raw.get(day, 0.0)
            day += timedelta(days=1)

    month_start = today.replace(day=1)
    month_end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    month_sales = sum(v for d, v in raw.items() if month_start <= d <= today)
    days_left = (month_end - today).days

    has_demo = (
        db.scalar(select(Order.id).where(Order.is_demo.is_(True)).limit(1))
        is not None
    )
    target_amount = _target_value(db)

    def build_target(method: str | None) -> TargetOut:
        projected = None
        if method is not None:
            predict = METHODS[method]
            parts = [
                predict(series, today + timedelta(days=n), yesterday)
                for n in range(1, days_left + 1)
            ]
            if all(p is not None for p in parts):
                projected = round(month_sales + sum(parts), 2)  # type: ignore[arg-type]
        needed = None
        if target_amount is not None and days_left > 0:
            needed = round(max(0.0, target_amount - month_sales) / days_left, 2)
        return TargetOut(
            target=target_amount,
            month_label=today.strftime("%B %Y"),
            month_sales=round(month_sales, 2),
            percent=(
                round(month_sales / target_amount * 100, 1) if target_amount else None
            ),
            days_left=days_left,
            projected=projected,
            needed_per_day=needed,
        )

    if len(series) < MIN_HISTORY_DAYS:
        return ForecastOut(
            ready=False,
            message=(
                f"The forecast needs at least {MIN_HISTORY_DAYS} days of sales "
                f"history. You have {len(series)}. Run seed_demo.py to try it "
                "with demo data."
            ),
            history_days=len(series),
            has_demo=has_demo,
            method=None,
            forecast=[],
            backtest=None,
            target=build_target(None),
        )

    # backtest: predict each of the last days using only earlier data
    pairs: dict[str, list[tuple[float, float]]] = {"weekday": [], "recent": []}
    for n in range(1, BACKTEST_DAYS + 1):
        day = today - timedelta(days=n)
        for name, predict in METHODS.items():
            p = predict(series, day, day - timedelta(days=1))
            if p is not None:
                pairs[name].append((series[day], p))
    w_wape, r_wape = _wape(pairs["weekday"]), _wape(pairs["recent"])
    method = "weekday"
    if w_wape is not None and r_wape is not None and r_wape < w_wape:
        method = "recent"
    elif w_wape is None and r_wape is not None:
        method = "recent"

    predict = METHODS[method]
    days_out: list[ForecastDay] = []
    for n in range(HORIZON):
        day = today + timedelta(days=n)
        p = predict(series, day, yesterday)
        if p is not None:
            days_out.append(ForecastDay(date=day.isoformat(), predicted=round(p, 2)))

    return ForecastOut(
        ready=True,
        message=None,
        history_days=len(series),
        has_demo=has_demo,
        method=method,
        forecast=days_out,
        backtest=Backtest(
            days=BACKTEST_DAYS,
            weekday_wape=w_wape,
            recent_wape=r_wape,
            better=method,
        ),
        target=build_target(method),
    )