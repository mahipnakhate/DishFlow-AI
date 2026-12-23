"""Works out when an ingredient is likely to run out. Plain functions, easy to test."""
from dataclasses import dataclass
from datetime import date, timedelta

from .forecast_routes import recent_avg, weekday_avg

HORIZON = 14          # days looked ahead
MIN_HISTORY_DAYS = 7  # days of usage needed before a prediction is shown
SOON_DAYS = 2         # runs out today, tomorrow or the day after
LOW_DAYS = 6          # runs out within a week


@dataclass
class RunOut:
    status: str  # out | soon | low | ok | unknown
    runout_date: date | None = None
    days_until: int | None = None
    daily_avg: float | None = None
    note: str | None = None


def complete_days(usage: dict[date, float], today: date) -> dict[date, float]:
    """Usage per finished day, from the first day with any usage, zeros filled in."""
    past = [d for d, v in usage.items() if d < today and v > 0]
    if not past:
        return {}
    series: dict[date, float] = {}
    day = min(past)
    while day < today:
        series[day] = usage.get(day, 0.0)
        day += timedelta(days=1)
    return series


def predict_runout(usage: dict[date, float], remaining: float, today: date) -> RunOut:
    if remaining <= 0:
        return RunOut("out", today, 0)
    series = complete_days(usage, today)
    if len(series) < MIN_HISTORY_DAYS:
        return RunOut(
            "unknown",
            note=f"Needs at least {MIN_HISTORY_DAYS} days of orders that use this ingredient.",
        )
    yesterday = today - timedelta(days=1)
    avg = recent_avg(series, today, yesterday)
    used_today = usage.get(today, 0.0)
    total = 0.0
    for n in range(HORIZON):
        day = today + timedelta(days=n)
        p = weekday_avg(series, day, yesterday)
        if p is None:
            p = recent_avg(series, day, yesterday)
        if p is None:
            return RunOut("unknown", note="Not enough history to predict.")
        if n == 0:
            p = max(0.0, p - used_today)  # part of today is already counted in `remaining`
        total += p
        if total >= remaining:
            status = "soon" if n <= SOON_DAYS else "low" if n <= LOW_DAYS else "ok"
            return RunOut(status, day, n, avg)
    return RunOut("ok", None, None, avg)