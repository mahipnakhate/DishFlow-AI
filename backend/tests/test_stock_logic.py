from datetime import date, timedelta

from app.stock_logic import predict_runout

WED = date(2026, 12, 16)  # a Wednesday


def flat(per_day, days=28, today=WED):
    return {today - timedelta(days=n): per_day for n in range(1, days + 1)}


def test_nothing_left_is_out():
    r = predict_runout(flat(10), 0, WED)
    assert r.status == "out" and r.days_until == 0


def test_too_little_history_gives_no_prediction():
    r = predict_runout(flat(10, days=5), 100, WED)
    assert r.status == "unknown" and "7 days" in r.note


def test_runs_out_within_three_days_is_soon():
    r = predict_runout(flat(10), 25, WED)
    assert r.status == "soon" and r.days_until == 2
    assert r.runout_date == WED + timedelta(days=2)


def test_runs_out_within_a_week_is_low():
    r = predict_runout(flat(10), 55, WED)
    assert r.status == "low" and r.days_until == 5


def test_runs_out_after_a_week_is_ok_but_dated():
    r = predict_runout(flat(10), 100, WED)
    assert r.status == "ok" and r.days_until == 9


def test_plenty_of_stock_has_no_run_out_date():
    r = predict_runout(flat(10), 1000, WED)
    assert r.status == "ok" and r.runout_date is None


def test_busy_weekend_is_taken_into_account():
    usage = {}
    for n in range(1, 29):
        d = WED - timedelta(days=n)
        usage[d] = 70.0 if d.weekday() >= 5 else 10.0
    r = predict_runout(usage, 100, WED)
    # Wed 10 + Thu 10 + Fri 10 + Sat 70 = 100: runs out on Saturday, 3 days away
    assert r.status == "low" and r.runout_date == WED + timedelta(days=3)


def test_use_already_counted_today_is_not_predicted_twice():
    usage = flat(10)
    usage[WED] = 8.0
    r = predict_runout(usage, 12, WED)
    # today still expects 2 more, tomorrow 10 more: 12 is reached tomorrow
    assert r.days_until == 1