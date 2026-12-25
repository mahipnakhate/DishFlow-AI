"""Rule-based analysis of customer feedback: topics and sentiment in comments, and trends.

It uses word lists (English and Hinglish) and no AI model, so the same comment always gives
the same answer. The customer's own ticks ("what went well" / "what could be better") count
too. This is a helper for the owner, not a verdict: the page shows the evidence next to it.
"""
import re
from dataclasses import dataclass
from datetime import date, timedelta

TOPICS = ("taste", "service", "wait_time", "price", "hygiene")
LABEL = {
    "taste": "Taste",
    "service": "Service",
    "wait_time": "Waiting time",
    "price": "Price",
    "hygiene": "Cleanliness",
}

TOPIC_WORDS: dict[str, list[str]] = {
    "taste": [
        "taste", "tasty", "tasted", "flavour", "flavor", "flavours", "delicious", "yummy",
        "bland", "food", "dish", "dishes", "meal", "spicy", "salty", "oily", "stale",
        "undercooked", "overcooked", "fresh", "swaad", "khana", "mazedaar", "lajawab",
    ],
    "service": [
        "service", "staff", "waiter", "waiters", "waitress", "server", "behaviour",
        "behavior", "manager", "attitude", "rude", "polite", "friendly", "helpful",
        "ignored", "courteous",
    ],
    "wait_time": [
        "wait", "waiting", "waited", "slow", "slowly", "late", "delay", "delayed", "quick",
        "quickly", "fast", "prompt", "promptly", "forever", "intezaar", "der", "deri", "jaldi",
    ],
    "price": [
        "price", "prices", "pricey", "expensive", "costly", "cheap", "cheaper", "affordable",
        "overpriced", "value", "money", "bill", "paisa", "paise", "mehenga", "mehnga",
        "sasta", "reasonable",
    ],
    "hygiene": [
        "clean", "cleanliness", "dirty", "hygiene", "hygienic", "unhygienic", "unclean",
        "smell", "smelly", "smells", "flies", "fly", "cockroach", "insect", "hair",
        "washroom", "toilet", "restroom", "gandagi", "ganda", "saaf", "safai",
    ],
}
TOKEN_TOPICS: dict[str, tuple[str, ...]] = {}
for _topic, _words in TOPIC_WORDS.items():
    for _w in _words:
        TOKEN_TOPICS[_w] = TOKEN_TOPICS.get(_w, ()) + (_topic,)

POS = set("""
good great excellent amazing awesome delicious tasty yummy nice best love loved perfect fresh
friendly polite helpful courteous quick quickly fast prompt promptly clean hygienic affordable
cheap cheaper reasonable worth lovely wonderful superb fantastic happy satisfied mast badhiya
accha achha acha achhi acchi achi lajawab zabardast mazedaar sasta saaf jaldi shandar liked enjoyed recommend recommended
""".split())
NEG = set("""
bad worst terrible awful poor bland stale cold rude slow slowly late delay delayed dirty
unclean unhygienic smelly expensive costly pricey overpriced long salty oily undercooked
overcooked disappointing disappointed ignored horrible disgusting bekar ganda kharab mehenga
mehnga buri bura der deri gandagi thanda thandi waste dislike disliked
""".split())

# Some polarity words are about one topic only ("fast" is about time, not taste).
BOUND = {}
for _topic, _ws in {
    "wait_time": "fast quick quickly slow slowly late delay delayed prompt promptly jaldi der deri",
    "price": "cheap cheaper expensive costly pricey overpriced affordable mehenga mehnga sasta",
    "hygiene": "clean dirty unclean hygienic unhygienic smelly saaf ganda gandagi",
    "service": "rude polite friendly helpful courteous ignored",
    "taste": "delicious tasty yummy bland stale salty oily undercooked overcooked thanda thandi",
}.items():
    for _w in _ws.split():
        BOUND[_w] = _topic

EN_NEGATORS = {
    "not", "no", "never", "isnt", "wasnt", "arent", "werent", "dont", "didnt", "doesnt",
    "cant", "couldnt", "hardly", "barely", "without",
}
HI_NEGATORS = {"nahi", "nahin", "nhi"}
MAX_DISTANCE = 5

# (pattern, topic, polarity). The first match wins and its text is removed.
PHRASES: list[tuple[re.Pattern, str, int]] = [
    (re.compile(p), t, sign)
    for p, t, sign in [
        # Negated forms first: "not worth the money" must not be read as "worth the money".
        (r"\bnot worth\b|\bwaste of money\b", "price", -1),
        (r"\bwaste of time\b", "wait_time", -1),
        (r"\b(?:didnt|did not|doesnt|not)\s+(?:take|took|wait)\w*\s+(?:a\s+)?long\b", "wait_time", 1),
        (r"\bno\s+wait(?:ing)?\b|\bwithout\s+(?:any\s+)?wait(?:ing)?\b|\bon time\b", "wait_time", 1),
        (r"\b(?:took|take|takes)\s+(?:a\s+)?(?:long|forever|ages)\b|\bvery long\b|\btoo long\b"
         r"|\blong\s+(?:time|wait)\b", "wait_time", -1),
        (r"\b(?:kaafi|bahut)\s+der\b|\bder\s+lagi\b", "wait_time", -1),
        # An explicit wait of 20 minutes or more counts as a complaint.
        (r"\bwait(?:ed|ing)?\s+(?:for\s+|about\s+|around\s+)*"
         r"(?:(?:[2-9]\d|\d{3,})\s*(?:min|mins|minutes)|\d+(?:\.\d+)?\s*(?:hr|hrs|hour|hours))\b",
         "wait_time", -1),
        (r"\btoo\s+(?:spicy|salty|sweet|oily|bland)\b", "taste", -1),
        (r"\bvalue for (?:the )?money\b|\bpaisa vasool\b|\bworth (?:it|the (?:price|money))\b", "price", 1),
        (r"\b(?:price|prices|bill|rates?)\s+(?:is|are|was|were)?\s*(?:a bit |too |very |quite |bit )?(?:high|steep)\b",
         "price", -1),
        (r"\b(?:found|had|with)\s+(?:a |an )?(?:hair|cockroach|insect|fly|bug)\b|\bhair in\b", "hygiene", -1),
    ]
]

# "didn't like" becomes the single word "dislike", "I like" becomes "liked".
DISLIKE = re.compile(r"\b(?:didnt|dont|do not|did not)\s+like\b")
LIKE = re.compile(r"\b(?:i|we)\s+(?:really\s+|also\s+)?(?:like|enjoy)\b")


@dataclass
class CommentResult:
    sentiment: str                 # positive | negative | mixed | neutral
    topics: dict[str, set[str]]    # topic -> {"pos", "neg"}; an empty set means "mentioned only"


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text)


def _clauses(text: str) -> list[str]:
    t = text.lower().replace("\u2019", "'").replace("'", "")
    parts = re.split(r"[,.;!?\n]+|\b(?:but|however|though|although|lekin|magar|par)\b", t)
    return [p for p in parts if p.strip()]


def _polarities(tokens: list[str]) -> list[tuple[int, int]]:
    out = []
    for i, tok in enumerate(tokens):
        s = 1 if tok in POS else -1 if tok in NEG else 0
        if not s:
            continue
        if any(w in EN_NEGATORS for w in tokens[max(0, i - 3):i]) or any(
            w in HI_NEGATORS for w in tokens[max(0, i - 2):i + 3]
        ):
            s = -s
        out.append((i, s))
    return out


def _nearest(i: int, topic: str, tokens: list[str], pols: list[tuple[int, int]]) -> int:
    best = None
    for j, s in pols:
        bound = BOUND.get(tokens[j])
        if bound and bound != topic and not (topic == "service" and bound == "wait_time"):
            continue
        key = (abs(j - i), j < i)  # on a tie, the word after the topic wins
        if abs(j - i) <= MAX_DISTANCE and (best is None or key < best[0]):
            best = (key, s)
    return best[1] if best else 0


def analyze_comment(text: str) -> CommentResult:
    topics: dict[str, set[str]] = {}
    pos = neg = 0
    for clause in _clauses(text or ""):
        hits: list[tuple[str, int]] = []
        clause = LIKE.sub("liked", DISLIKE.sub("dislike", clause))
        for rx, topic, sign in PHRASES:
            def take(m, topic=topic, sign=sign):
                hits.append((topic, sign))
                return " "
            clause = rx.sub(take, clause)
        for topic, sign in hits:
            topics.setdefault(topic, set()).add("pos" if sign > 0 else "neg")
            pos += sign > 0
            neg += sign < 0
        tokens = _tokens(clause)
        pols = _polarities(tokens)
        for _, s in pols:
            pos += s > 0
            neg += s < 0
        for i, tok in enumerate(tokens):
            for topic in TOKEN_TOPICS.get(tok, ()):
                topics.setdefault(topic, set())
                sign = _nearest(i, topic, tokens, pols)
                if sign:
                    topics[topic].add("pos" if sign > 0 else "neg")
    if pos and neg:
        sentiment = "mixed"
    elif pos:
        sentiment = "positive"
    elif neg:
        sentiment = "negative"
    else:
        sentiment = "neutral"
    return CommentResult(sentiment, topics)


@dataclass
class Item:
    day: date
    rating: int
    good: set[str]
    bad: set[str]
    comment: str | None = None


def item_topics(item: Item) -> dict[str, set[str]]:
    """Topic polarities for one review: the comment's, plus the customer's own ticks."""
    topics = {t: set(p) for t, p in analyze_comment(item.comment or "").topics.items()}
    for t in item.good:
        topics.setdefault(t, set()).add("pos")
    for t in item.bad:
        topics.setdefault(t, set()).add("neg")
    return topics


def summarize(items: list[Item], today: date, window: int = 7) -> dict:
    this_start = today - timedelta(days=window)
    prev_start = today - timedelta(days=2 * window)

    stats = {
        t: {"complaints_this": 0, "complaints_prev": 0, "praise_this": 0, "praise_prev": 0,
            "complaints_total": 0, "praise_total": 0, "examples": []}
        for t in TOPICS
    }
    rating_split = {"positive": 0, "neutral": 0, "negative": 0}
    text_split = {"positive": 0, "neutral": 0, "negative": 0, "mixed": 0}

    for item in sorted(items, key=lambda i: i.day, reverse=True):
        rating_split["positive" if item.rating >= 4 else "negative" if item.rating <= 2 else "neutral"] += 1
        comment = (item.comment or "").strip()
        if comment:
            text_split[analyze_comment(comment).sentiment] += 1
        in_this = this_start < item.day <= today
        in_prev = prev_start < item.day <= this_start
        for topic, pols in item_topics(item).items():
            if topic not in stats:
                continue
            s = stats[topic]
            if "neg" in pols:
                s["complaints_total"] += 1
                s["complaints_this"] += in_this
                s["complaints_prev"] += in_prev
                if in_this and comment and len(s["examples"]) < 2:
                    s["examples"].append(comment[:160])
            if "pos" in pols:
                s["praise_total"] += 1
                s["praise_this"] += in_this
                s["praise_prev"] += in_prev

    topics = []
    insights: list[str] = []
    for t in TOPICS:
        s = stats[t]
        # A trend needs a real jump, not 5 turning into 6: at least 3 now, 1.5x as many, +2.
        if (
            s["complaints_this"] >= 3
            and s["complaints_this"] >= 1.5 * s["complaints_prev"]
            and s["complaints_this"] - s["complaints_prev"] >= 2
        ):
            trend = "rising"
            insights.append(
                f"{LABEL[t]} complaints are rising: {s['complaints_this']} in the last {window} "
                f"days, {s['complaints_prev']} in the {window} days before."
            )
        elif (
            s["complaints_prev"] >= 3
            and s["complaints_this"] <= s["complaints_prev"] * 2 / 3
            and s["complaints_prev"] - s["complaints_this"] >= 2
        ):
            trend = "falling"
            insights.append(
                f"{LABEL[t]} complaints are falling: {s['complaints_this']} in the last {window} "
                f"days, down from {s['complaints_prev']}."
            )
        else:
            trend = "steady"
        topics.append({"topic": t, "label": LABEL[t], "trend": trend, **s})

    n = len(items)
    if n:
        worst = max(TOPICS, key=lambda t: stats[t]["complaints_total"])
        best = max(TOPICS, key=lambda t: stats[t]["praise_total"])
        if stats[worst]["complaints_total"] >= 3:
            insights.append(
                f"Most common complaint overall: {LABEL[worst]} "
                f"({stats[worst]['complaints_total']} of {n} reviews)."
            )
        if stats[best]["praise_total"] >= 3:
            insights.append(
                f"Most praised overall: {LABEL[best]} ({stats[best]['praise_total']} of {n} reviews)."
            )
        if n < 20:
            insights.append(
                f"This is based on only {n} review{'s' if n != 1 else ''}, so small changes can "
                "look bigger than they are."
            )
    return {
        "reviews": n,
        "commented": sum(1 for i in items if (i.comment or "").strip()),
        "window_days": window,
        "rating_split": rating_split,
        "text_split": text_split,
        "topics": topics,
        "insights": insights,
    }