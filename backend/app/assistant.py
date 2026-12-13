"""Rule-based food assistant, grounded in the restaurant's own dish data.

Every sentence it returns is built from the database (dish names, prices, ingredients,
allergen tags) through fixed templates. It never makes up an ingredient. If it cannot
answer, it says so. Whether a dish matches an allergy is decided by allergy.check_dish,
the same tested code the menu and the order check use.
"""
import re
from dataclasses import dataclass, field
from difflib import get_close_matches

from . import allergy, models
from .note_parser import TRIGGER, _phrases, _scan, parse_note

MAX_QUESTION = 200
FOOTER = (
    "I only know what the restaurant has entered. If your allergy is severe, "
    "please tell your server."
)
NO_INFO = (
    "I don't have that information. I can tell you what is in a dish, check dishes "
    "against your allergies, or find cheaper dishes. For anything else, please ask staff."
)

PRICE_Q = re.compile(r"\b(?:price|cost|costs|how much|rate|kitne|kitna)\b")
CHEAP = re.compile(r"\b(?:cheap|cheapest|budget|lowest price|least expensive|sasta|sabse sasta)\b")
CAP = re.compile(r"\b(?:under|below|less than|within|upto|up to|max|maximum)\s*(?:rs\.?|inr)?\s*(\d{1,5})\b")
CONTAINS_VERB = re.compile(
    r"\b(?:contain|contains|containing|include|includes|including|made with|uses|using|has|have)\b"
)
CONTAIN_LIST = re.compile(
    r"\b(?:which|what|any)\b.*\b(?:contain|contains|containing|include|includes|made with|uses|using)\b"
)
RECOMMEND = re.compile(
    r"\b(?:good|safe|suggest|recommend|suitable|options?|without|free|allerg\w*|avoid|"
    r"can i (?:eat|have|order)|what can i|something|eat|best)\b"
)
MENU = re.compile(r"\b(?:menu|everything|all dishes|full list|what do you (?:have|serve)|list)\b")
GREETING = re.compile(r"^(?:hi|hello|hey|namaste|help)\b")
# Things the restaurant does not enter, so the assistant must not guess about them.
ATTRIBUTE = re.compile(
    r"\b(?:spicy|spice|hot|mild|sweet|vegan|vegetarian|veg|jain|halal|calories|calorie|"
    r"healthy|portion|serves|fresh|organic)\b"
)
NEGATED_TERM = re.compile(r"^\s*(?:no|without|not)\b")


@dataclass
class Pick:
    dish_id: int
    name: str
    price: float
    status: str
    modifications: list[str] = field(default_factory=list)


@dataclass
class Reply:
    text: str
    dishes: list[Pick] = field(default_factory=list)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z]+", text.lower())


def _present(token: str, qtokens: list[str]) -> bool:
    if token in qtokens:
        return True
    return len(token) >= 4 and bool(get_close_matches(token, qtokens, n=1, cutoff=0.8))


def _mentioned(q: str, dishes: list[models.Dish]) -> list[models.Dish]:
    """Dishes the question is about. Prefers the most specific (longest) name, so that
    "paneer tikka masala" is never answered with "Paneer Tikka". More than one result
    means the question is ambiguous."""
    qtokens = _tokens(q)
    squashed = "".join(qtokens)
    full: list[tuple[int, models.Dish]] = []
    for d in dishes:
        name = _tokens(d.name)
        if not name:
            continue
        joined = "".join(name)
        if (len(joined) >= 6 and joined in squashed) or all(_present(t, qtokens) for t in name):
            full.append((len(name), d))
    if full:
        top = max(n for n, _ in full)
        return [d for n, d in full if n == top]
    # Partial name, e.g. "tikka masala" for "Paneer Tikka Masala" (long names only).
    partial = []
    for d in dishes:
        name = _tokens(d.name)
        hits = sum(_present(t, qtokens) for t in name)
        if len(name) >= 3 and hits >= 2 and hits >= len(name) - 1:
            partial.append(d)
    return partial


def _terms_after(q: str, rx: re.Pattern) -> list[str]:
    m = rx.search(q)
    if not m:
        return []
    rest = q[m.end():]
    terms: list[str] = []
    for part in re.split(r"[,;?.!]|\b(?:and|or|aur|ya)\b", rest):
        terms += _phrases(part)
    return terms


def _split_terms(terms: list[str], allergen_map: dict[str, int]) -> tuple[set[int], list[str]]:
    ids: set[int] = set()
    custom: list[str] = []
    for term in terms:
        found, blanked = _scan(term)
        for name, _ in found:
            if name in allergen_map:
                ids.add(allergen_map[name])
        for left in _phrases(blanked):
            if left not in custom:
                custom.append(left)
    return ids, custom


def _rupees(n: float) -> str:
    return f"₹{n:g}"


def _describe_ingredients(d: models.Dish) -> str:
    if not d.ingredients:
        return (
            f"The restaurant has not entered ingredient details for {d.name}. "
            "Please ask staff."
        )
    parts = []
    for di in d.ingredients:
        tags = [a.name for a in di.ingredient.allergens]
        if di.is_removable:
            tags.append("can be left out")
        parts.append(di.ingredient.name + (f" ({', '.join(tags)})" if tags else ""))
    return f"{d.name} ({_rupees(d.price)}) lists: " + ", ".join(parts) + "."


def _unverified(custom: list[str], ingredient_names: list[str]) -> list[str]:
    return [c for c in custom if not any(c in n.lower() for n in ingredient_names)]


def _contains(d, terms, allergen_map, ingredient_names) -> Reply:
    if not d.ingredients:
        return Reply(_describe_ingredients(d))
    ids, custom = _split_terms(terms, allergen_map)
    result = allergy.check_dish(d, ids, custom)
    hits = [i for i in result.ingredients if i.flagged]
    asked = ", ".join(terms)
    lines = []
    if hits:
        shown = ", ".join(
            i.name + (f" ({', '.join(i.allergens)})" if i.allergens else "")
            + (" - can be left out" if i.removable else "")
            for i in hits
        )
        lines.append(f"Yes. According to the restaurant, {d.name} lists: {shown}.")
    else:
        lines.append(f"The restaurant has not listed {asked} in {d.name}.")
    missing = _unverified(custom, ingredient_names)
    if missing and not hits:
        lines.append(
            f"I can't verify {', '.join(missing)} because it is not in the restaurant's "
            "ingredient list. Please ask staff."
        )
    lines.append(FOOTER)
    return Reply("\n".join(lines))


def _dishes_containing(available, terms, allergen_map) -> Reply:
    ids, custom = _split_terms(terms, allergen_map)
    if not ids and not custom:
        return Reply(NO_INFO)
    picks, names = [], []
    for d in available:
        r = allergy.check_dish(d, ids, custom)
        if any(i.flagged for i in r.ingredients):
            names.append(f"{d.name} ({_rupees(d.price)})")
            picks.append(Pick(d.id, d.name, d.price, "contains"))
    asked = ", ".join(terms)
    if not picks:
        return Reply(f"No dish on the menu lists {asked}.\n{FOOTER}")
    return Reply(f"Dishes that list {asked}: " + ", ".join(names) + f".\n{FOOTER}", picks)


def _suggest(available, ids, custom, allergen_names, ingredient_names, cap, by_price) -> Reply:
    has_profile = bool(ids or custom)
    results = [allergy.check_dish(d, ids, custom) for d in available]
    if cap is not None:
        results = [r for r in results if r.price <= cap]
    if by_price:
        results.sort(key=lambda r: r.price)

    fine = [r for r in results if r.status == "safe"]
    changed = [r for r in results if r.status == "modifiable"]
    blocked = [r for r in results if r.status == "not_suitable"]
    nodata = [r for r in results if r.status == "unknown"]
    if not has_profile:
        fine = fine + nodata
        nodata = []

    lines = []
    if has_profile:
        bits = []
        if allergen_names:
            bits.append("Checking for: " + ", ".join(allergen_names))
        if custom:
            bits.append("also avoiding: " + ", ".join(custom))
        lines.append(". ".join(bits) + ".")
    if cap is not None:
        lines.append(f"Dishes up to {_rupees(cap)}.")

    if fine:
        head = "No listed ingredient matches your allergies" if has_profile else "Dishes"
        lines.append(head + ": " + ", ".join(f"{r.name} ({_rupees(r.price)})" for r in fine[:8]) + ".")
    if changed:
        lines.append(
            "Can be ordered with changes: "
            + ", ".join(f"{r.name} ({'; '.join(r.modifications)})" for r in changed[:8])
            + "."
        )
    if not fine and not changed:
        lines.append("I couldn't find a dish that fits. Please ask staff what they can prepare.")
    if blocked:
        lines.append(f"{len(blocked)} dish(es) are not suitable for you.")
    if nodata:
        lines.append(f"{len(nodata)} dish(es) have no ingredient details, so I can't check them.")
    missing = _unverified(custom, ingredient_names)
    if missing:
        lines.append(
            f"I can't verify {', '.join(missing)} against the ingredient list. Please ask staff."
        )
    if not has_profile:
        lines.append("Tell me your allergies and I will check each dish.")
    lines.append(FOOTER)

    picks = [Pick(r.dish_id, r.name, r.price, r.status, r.modifications) for r in (fine + changed)[:8]]
    return Reply("\n".join(lines), picks)


def _core(
    question: str,
    dishes: list[models.Dish],
    allergen_map: dict[str, int],
    profile_ids: set[int],
    profile_custom: list[str],
    ingredient_names: list[str],
) -> Reply:
    q = " ".join(question.lower().replace("\u2019", "'").replace("'", "").split())[:MAX_QUESTION]
    available = [d for d in dishes if d.is_available]
    if not q:
        return Reply("Ask me about a dish, or tell me your allergies.")
    if not available:
        return Reply("The menu is empty right now. Please ask a member of staff.")
    names_by_id = {v: k for k, v in allergen_map.items()}

    named = _mentioned(q, available)
    cap_match = CAP.search(q)
    cap = float(cap_match.group(1)) if cap_match else None

    if len(named) > 1:
        return Reply(
            "Which dish do you mean: " + ", ".join(d.name for d in named[:5]) + "?"
        )
    if named:
        d = named[0]
        qtokens = _tokens(q)
        guess = (
            ""
            if all(_present(t, qtokens) for t in _tokens(d.name))
            else f"I think you mean {d.name}.\n"
        )
        if PRICE_Q.search(q):
            return Reply(f"{guess}{d.name} costs {_rupees(d.price)}.")
        terms = _terms_after(q, CONTAINS_VERB)
        if terms and not any(NEGATED_TERM.match(t) for t in terms):
            r = _contains(d, terms, allergen_map, ingredient_names)
            r.text = guess + r.text
            return r
        return Reply(guess + _describe_ingredients(d) + "\n" + FOOTER)

    if CONTAIN_LIST.search(q):
        terms = _terms_after(q, CONTAINS_VERB)
        if terms:
            return _dishes_containing(available, terms, allergen_map)

    parsed = parse_note(q)
    # A question is not a list of foods: only trust extra items when it has a trigger word.
    from_question = parsed.custom_items if TRIGGER.search(q) else []
    ids = set(profile_ids) | {allergen_map[n] for n in parsed.allergens if n in allergen_map}
    custom = list(profile_custom) + [c for c in from_question if c not in profile_custom]
    allergen_names = sorted(names_by_id[i] for i in ids if i in names_by_id)

    asks_suggestion = bool(RECOMMEND.search(q)) or bool(parsed.allergens) or bool(from_question)
    if CHEAP.search(q) or cap is not None or asks_suggestion:
        return _suggest(available, ids, custom, allergen_names, ingredient_names, cap, bool(CHEAP.search(q)))

    if MENU.search(q):
        return Reply(
            "On the menu: " + ", ".join(f"{d.name} ({_rupees(d.price)})" for d in available[:20]) + ".",
            [Pick(d.id, d.name, d.price, "listed") for d in available[:20]],
        )
    if GREETING.match(q):
        return Reply(
            "Hello! Ask me what is in a dish, which dishes fit your allergies, "
            "or what the cheapest dishes are."
        )
    return Reply(NO_INFO)


def answer(
    question: str,
    dishes: list[models.Dish],
    allergen_map: dict[str, int],
    profile_ids: set[int],
    profile_custom: list[str],
    ingredient_names: list[str],
) -> Reply:
    reply = _core(question, dishes, allergen_map, profile_ids, profile_custom, ingredient_names)
    q = " ".join(question.lower().replace("\u2019", "'").replace("'", "").split())[:MAX_QUESTION]
    named = _mentioned(q, [d for d in dishes if d.is_available])
    in_names = {t for d in named for t in _tokens(d.name)}
    missing = [w for w in dict.fromkeys(ATTRIBUTE.findall(q)) if w not in in_names]
    if missing:
        reply.text = (
            f"I don't have information about {', '.join(missing)}, so I can't answer "
            "or filter by that.\n" + reply.text
        )
    return reply