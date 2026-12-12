from datetime import date, timedelta

from app.forecast_routes import recent_avg, weekday_avg

START = date(2026, 1, 1)


def make(n, f):
    return {START + timedelta(days=i): f(i) for i in range(n)}


def test_weekday_avg_uses_the_same_weekday():
    series = make(28, lambda i: 100.0 if i % 7 == 0 else 10.0)
    day = START + timedelta(days=28)  # same weekday as day 0
    assert weekday_avg(series, day, last=START + timedelta(days=27)) == 100.0


def test_weekday_avg_works_for_days_far_in_the_future():
    series = make(28, lambda i: 100.0 if i % 7 == 0 else 10.0)
    day = START + timedelta(days=28 + 14)
    assert weekday_avg(series, day, last=START + timedelta(days=27)) == 100.0


def test_weekday_avg_needs_two_values():
    series = make(8, lambda i: 5.0)
    assert weekday_avg(series, START + timedelta(days=8), last=START + timedelta(days=7)) is None


def test_recent_avg_is_the_last_seven_days():
    series = make(10, lambda i: float(i))
    assert recent_avg(series, START + timedelta(days=10), last=START + timedelta(days=9)) == 6.0