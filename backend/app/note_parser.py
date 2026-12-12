"""Rule-based allergy note parser.

Reads free text like "no mustard, I get a rash from cashews" and returns allergen
names plus extra items to avoid. It uses fixed word lists only (no AI model), so
the same text always gives the same answer. The customer must confirm the result.
Deciding whether a dish is safe is NOT done here: that stays in allergy.py.
"""
import re
from dataclasses import dataclass, field

# Names must match the allergens table (see seed.py).
# Over-flagging is the safe direction, so related foods map to the allergen.
SYNONYMS: dict[str, list[str]] = {
    "Milk": [
        "milk", "dairy", "doodh", "dudh", "lactose", "paneer", "cheese", "butter",
        "ghee", "cream", "malai", "curd", "dahi", "yogurt", "yoghurt", "khoya",
        "mawa", "whey", "casein", "buttermilk", "chaas", "lassi",
    ],
    "Egg": ["egg", "anda", "ande", "mayonnaise", "mayo", "omelette", "omelet"],
    "Gluten": [
        "gluten", "wheat", "gehu", "gehun", "maida", "atta", "suji", "sooji",
        "rava", "semolina", "barley", "rye", "seitan",
    ],
    "Peanut": [
        "peanut", "peanut butter", "groundnut", "ground nut", "moongfali",
        "mungfali", "moongphali", "mungphali", "singdana", "shengdana", "pea nut",
    ],
    "Tree nuts": [
        "tree nut", "cashew", "kaju", "almond", "badam", "walnut", "akhrot",
        "pistachio", "pista", "hazelnut", "pecan", "macadamia", "brazil nut",
        "almond milk", "chilgoza", "pine nut",
    ],
    "Soy": [
        "soy", "soya", "soybean", "soyabean", "tofu", "soy sauce", "soya sauce",
        "soy milk", "soya milk", "edamame", "soya chunks",
    ],
    "Fish": [
        "fish", "machhli", "machli", "machchi", "tuna", "salmon", "pomfret",
        "surmai", "bangda", "rohu", "anchovy", "anchovies", "hilsa",
    ],
    "Shellfish": [
        "shellfish", "prawn", "shrimp", "crab", "lobster", "jhinga", "kekda",
        "squid", "oyster", "mussel", "clam", "kolambi", "crustacean",
    ],
    "Sesame": ["sesame", "til", "tahini", "gingelly"],
    "Mustard": ["mustard", "sarson", "sarso", "rai", "mohri"],
    "Sulphite": ["sulphite", "sulfite", "sulphur dioxide"],
}

# One word can mean several allergens: pick all of them.
MULTI: dict[str, tuple[str, ...]] = {
    "nut": ("Peanut", "Tree nuts"),
    "seafood": ("Fish", "Shellfish"),
}

# Look like an allergen word but are not one. Matched first, then ignored.
NEUTRAL = ["coconut milk", "oat milk", "rice milk", "cocoa butter", "egg plant"]


def _compile() -> list[tuple[re.Pattern, tuple[str, ...]]]:
    entries: list[tuple[str, tuple[str, ...]]] = []
    for name, words in SYNONYMS.items():
        entries += [(w, (name,)) for w in words]
    entries += [(w, a) for w, a in MULTI.items()]
    entries += [(w, ()) for w in NEUTRAL]
    entries.sort(key=lambda e: len(e[0]), reverse=True)  # longest phrase first
    out = []
    for phrase, names in entries:
        body = r"\s+".join(re.escape(p) for p in phrase.split())
        out.append((re.compile(rf"(?<![a-z]){body}(?:s|es)?(?![a-z])"), names))
    return out


PATTERNS = _compile()

NOT_ALLERGIC = re.compile(
    r"\b(?:not|never|isnt|arent|wasnt)\s+(?:\w+\s+)?allergic\b"
    r"|\bno\s+(?:\w+\s+)?allerg(?:y|ies)\b"
    r"|\b(?:dont|doesnt|didnt|do\s+not|does\s+not)\s+have\s+(?:an?\s+|any\s+)?(?:\w+\s+)?allerg"
    r"|\ballerg\w*\s+(?:\w+\s+)?(?:nahi|nahin|nhi|nai)\b"
    r"|\b(?:can|could)\s+eat\b"
    r"|\b(?:is|are)\s+(?:fine|ok|okay|safe)\b"
    r"|\b(?:no|not\s+a)\s+(?:problem|issue|trouble)\b"
    r"|\b(?:fine|ok|okay)\s+with\b"
    r"|^\s*(?:not|nor)\b(?!\s+(?:eat|have|take|tolerate|digest)\b)"
)
HINDI_CAN_EAT = re.compile(r"\bkha\s+sakt[aie]\b")
HINDI_NEG = re.compile(r"\b(?:nahi|nahin|nhi|nai)\b")

TRIGGER = re.compile(
    r"\b(?:allerg\w*|intoleran\w*|sensitiv\w*|avoid\w*|without|no|not|cant|cannot|"
    r"dont|rash|reaction|hives|swelling|itch\w*|vomit\w*|problem|issue|dikkat|"
    r"nahi|nahin|nhi|mat|bina|bagair)\b"
)

# English: the item comes AFTER the trigger ("allergic to X", "no X", "rash from X").
AFTER = re.compile(
    r"(?:allergic|allergy|allergies|intolerant|intolerance|sensitive|sensitivity)"
    r"(?:\s+(?:to|for|of|with|from|towards))?\b"
    r"|\bavoid\w*\b|\bwithout\b|\bbina\b|\bbagair\b|\bno\b"
    r"|\b(?:cant|cannot|dont|can\s+not|do\s+not|not)\s+(?:eat|have|take|tolerate|digest)\b"
    r"|\b(?:rash|reaction|hives|swelling|itching|vomiting)\s+(?:from|to|with|after|if|when)\b"
)
# Hinglish: the item comes BEFORE ("X se allergy hai", "X nahi chahiye").
BEFORE = [
    re.compile(r"(.+?)\s+(?:se|ki|ka|ko)\s+(?:allerg\w*|problem|dikkat|rash|reaction)"),
    re.compile(
        r"(.+?)\s+(?:nahi|nahin|nhi|mat)\s+(?:khata|khati|khate|khana|chahiye|"
        r"daalna|dalna|daalo|dalo|dena|do|lena|lete|leta|leti)"
    ),
]

CONNECTORS = re.compile(
    r"[,.;:\n!?&/]|\b(?:and|aur|but|lekin|par|magar|however|also|or|ya|plus)\b"
)
EXCEPT = re.compile(r"\b(?:except|excluding|apart\s+from|other\s+than|barring|sivay|siwaye)\b")
# Requests and chatter. Never read these as a list of foods to avoid.
REQUEST = re.compile(
    r"\b(?:can|could|would|will|do|does|what|which|how|why|where|recommend|suggest|"
    r"show|tell|give|gives|want|need|like|order|menu|hungry|spicy|sweet)\b"
)
PRONOUN_START = re.compile(r"^\s*(?:i|im|iam|my|me|mujhe|mujhko|mai|main|mera|meri|we|he|she|they)\b")

STOP = set("""
i im iam am is are was a an the to of for from with my me any all some also too very really
bit little bilkul please pls plz hi hello hey thanks thank you ok okay have has had get gets got
allergy allergic allergies allergen rash reaction hives swelling itching vomiting avoid avoiding
food foods dish dishes item items and or no not cant cannot dont do does eat take can will would
should if when after because since so but it this that things thing stuff anything something
mujhe mujhko mai main mera meri hai hain hoon hu hun ho hota hoti se ki ka ke ko nahi nahin nhi
nai mat bina bagair khata khati khate khana chahiye daalna dalna daalo dalo dena lena problem
dikkat bohot bahut thoda ek wala wali wale jyada zyada kam severe mild serious intolerant
intolerance sensitive sensitivity hoga hogi kindly bhi sirf only just na from my our
""".split())


@dataclass
class ParseResult:
    allergens: dict[str, list[str]] = field(default_factory=dict)      # name -> words heard
    not_allergic: dict[str, list[str]] = field(default_factory=dict)   # understood as safe
    custom_items: list[str] = field(default_factory=list)


def _normalize(text: str) -> str:
    t = text.lower()
    t = t.replace("\u2019", "'").replace("\u2018", "'").replace("'", "")
    t = t.replace("-", " ")
    t = EXCEPT.sub(", no ", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def _scan(text: str) -> tuple[list[tuple[str, str]], str]:
    """Find allergen words. Returns the finds and the text with those words blanked out."""
    found: list[tuple[str, str]] = []
    work = text
    for pattern, names in PATTERNS:
        def blank(m: re.Match) -> str:
            for n in names:
                found.append((n, m.group(0)))
            return " " * len(m.group(0))
        work = pattern.sub(blank, work)
    return found, work


def _is_safe_statement(s: str) -> bool:
    if NOT_ALLERGIC.search(s):
        return True
    return bool(HINDI_CAN_EAT.search(s)) and not HINDI_NEG.search(s)


def _phrases(chunk: str) -> list[str]:
    tokens = [t for t in re.findall(r"[a-z]+", chunk) if t not in STOP]
    if not tokens:
        return []
    return [" ".join(tokens)] if len(tokens) <= 3 else tokens


def _objects(blanked: str, inherited: bool) -> list[str]:
    chunks: list[str] = []
    marks = list(AFTER.finditer(blanked))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(blanked)
        chunks.append(blanked[m.end():end])
    for rx in BEFORE:
        m = rx.search(blanked)
        if m:
            chunks.append(m.group(1))
    if not chunks and inherited:
        chunks.append(blanked)
    out: list[str] = []
    for c in chunks:
        for p in _phrases(c):
            if p not in out:
                out.append(p[:50])
    return out


def parse_note(text: str) -> ParseResult:
    result = ParseResult()
    subs = [s.strip() for s in CONNECTORS.split(_normalize(text[:400])) if s and s.strip()]
    note_has_trigger = any(TRIGGER.search(s) for s in subs)
    state: str | None = None  # None | "neg" | "pos"

    for s in subs:
        found, blanked = _scan(s)
        if _is_safe_statement(s):
            state = "neg"
            for name, word in found:
                result.not_allergic.setdefault(name, []).append(word.strip())
            continue
        has_trigger = bool(TRIGGER.search(s))
        starts_new = bool(PRONOUN_START.match(s))
        if has_trigger:
            state = "pos"
        elif state == "neg" and not starts_new:
            for name, word in found:
                result.not_allergic.setdefault(name, []).append(word.strip())
            continue
        inherited = (
            not has_trigger
            and not starts_new
            and not REQUEST.search(s)
            and (state == "pos" or not note_has_trigger)
        )

        for name, word in found:
            result.allergens.setdefault(name, []).append(word.strip())
        for item in _objects(blanked, inherited):
            if item not in result.custom_items:
                result.custom_items.append(item)

    # If the customer said both, the allergy wins. That is the safe direction.
    for name in list(result.not_allergic):
        if name in result.allergens:
            del result.not_allergic[name]
    return result