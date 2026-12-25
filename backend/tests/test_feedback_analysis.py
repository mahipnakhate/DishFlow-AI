from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.database import Base
from app.feedback_analysis import Item, analyze_comment, item_topics, summarize
from app.feedback_analysis_routes import feedback_analysis
from app.feedback_models import Feedback
from app.payment_models import Payment
from app.table_models import DiningTable

TODAY = date(2026, 12, 16)


def pairs(text):
    r = analyze_comment(text)
    return {(t, p) for t, ps in r.topics.items() for p in ps}


def test_praise_and_complaint_in_one_comment():
    r = analyze_comment("Great taste, but we waited a long time")
    assert r.sentiment == "mixed"
    assert pairs("Great taste, but we waited a long time") == {("taste", "pos"), ("wait_time", "neg")}


def test_negation_flips_the_word():
    assert pairs("Food was not good") == {("taste", "neg")}
    assert pairs("Service wasn't good") == {("service", "neg")}


def test_not_worth_is_a_complaint_not_praise():
    assert pairs("Not worth the money") == {("price", "neg")}
    assert pairs("Worth the money") == {("price", "pos")}


def test_didnt_like_is_a_complaint():
    assert pairs("Didn't like the food") == {("taste", "neg")}


def test_fast_is_about_time_not_taste():
    assert pairs("No waiting at all, food came fast") == {("wait_time", "pos")}


def test_explicit_long_wait_counts_but_a_short_one_does_not():
    assert pairs("Waited 40 minutes for a simple dish") == {("wait_time", "neg")}
    assert ("wait_time", "neg") not in pairs("We waited 5 minutes")


def test_hinglish_comments():
    assert pairs("khana bahut accha tha") == {("taste", "pos")}
    assert pairs("service achhi thi lekin khana kharab") == {("service", "pos"), ("taste", "neg")}
    assert pairs("bahut der lagi khana aane mein") == {("wait_time", "neg")}


def test_would_not_recommend_is_negative():
    assert analyze_comment("I would not recommend this place").sentiment == "negative"


def test_empty_and_odd_comments_do_not_crash():
    for text in ["", "   ", "😀", "." * 500, None]:
        assert analyze_comment(text or "").sentiment == "neutral"


def test_ticks_count_even_without_a_comment():
    item = Item(TODAY, 2, good={"taste"}, bad={"wait_time"}, comment=None)
    assert item_topics(item) == {"taste": {"pos"}, "wait_time": {"neg"}}


def test_ticks_and_comment_are_combined():
    item = Item(TODAY, 3, good={"taste"}, bad=set(), comment="The waiter was rude")
    assert item_topics(item) == {"taste": {"pos"}, "service": {"neg"}}


def review(days_ago, bad=(), comment=None, rating=3):
    return Item(TODAY - timedelta(days=days_ago), rating, set(), set(bad), comment)


def test_a_real_jump_in_complaints_is_flagged_rising_with_examples():
    items = [review(1, ["wait_time"], "We waited a long time"), review(2, ["wait_time"]),
             review(3, ["wait_time"]), review(4, ["wait_time"]), review(9, ["wait_time"])]
    out = summarize(items, TODAY)
    wait = next(t for t in out["topics"] if t["topic"] == "wait_time")
    assert wait["trend"] == "rising" and wait["complaints_this"] == 4 and wait["complaints_prev"] == 1
    assert wait["examples"] == ["We waited a long time"]
    assert any("Waiting time complaints are rising" in s for s in out["insights"])


def test_small_changes_are_not_called_a_trend():
    items = [review(1, ["price"]), review(2, ["price"]), review(3, ["price"]), review(10, ["price"]),
             review(11, ["price"]), review(12, ["price"]), review(13, ["price"]), review(14, ["price"])]
    price = next(t for t in summarize(items, TODAY)["topics"] if t["topic"] == "price")
    assert price["trend"] == "steady"


def test_falling_complaints_are_reported():
    items = [review(d, ["hygiene"]) for d in (8, 9, 10, 11, 12)] + [review(1, ["hygiene"])]
    hyg = next(t for t in summarize(items, TODAY)["topics"] if t["topic"] == "hygiene")
    assert hyg["trend"] == "falling"


def test_window_edges():
    # day 7 ago is still "this week"; day 8 ago belongs to the week before
    out = summarize([review(6, ["price"]), review(7, ["price"])], TODAY)
    price = next(t for t in out["topics"] if t["topic"] == "price")
    assert price["complaints_this"] == 1 and price["complaints_prev"] == 1


def test_few_reviews_get_a_caution():
    out = summarize([review(1, ["price"])], TODAY)
    assert any("only 1 review" in s for s in out["insights"])


def test_empty_input():
    out = summarize([], TODAY)
    assert out["reviews"] == 0 and out["insights"] == []


# ---------- the route, against a real (in-memory) database ----------


@pytest.fixture()
def db():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with sessionmaker(bind=engine)() as session:
        yield session


def add_feedback(db, demo, comment, bad="", good="", rating=3, payment=True):
    table = db.query(DiningTable).first()
    if table is None:
        table = DiningTable(label="T1")
        db.add(table)
        db.flush()
    pay = Payment(table_id=table.id, amount=100, method="upi", status="confirmed", is_demo=demo,
                  decided_at=datetime.now(timezone.utc).replace(tzinfo=None))
    db.add(pay)
    db.flush()
    db.add(Feedback(payment_id=pay.id if payment else 9999, table_label="T1", rating=rating,
                    good_topics=good, bad_topics=bad, comment=comment))
    db.commit()


def test_route_counts_ticks_and_comments(db):
    add_feedback(db, False, "The waiter was rude", bad="wait_time")
    out = feedback_analysis(True, db)
    topics = {t.topic: t for t in out.topics}
    assert out.reviews == 1 and out.commented == 1
    assert topics["service"].complaints_total == 1 and topics["wait_time"].complaints_total == 1


def test_route_demo_switch(db):
    add_feedback(db, True, "Great service")
    add_feedback(db, False, "Food was bland")
    assert feedback_analysis(True, db).reviews == 2
    only_real = feedback_analysis(False, db)
    assert only_real.reviews == 1 and only_real.has_demo is True


def test_route_ignores_feedback_whose_payment_is_gone(db):
    add_feedback(db, False, "Great service", payment=False)
    assert feedback_analysis(True, db).reviews == 0