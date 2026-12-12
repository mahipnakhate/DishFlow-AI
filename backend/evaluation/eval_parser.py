"""Measures the allergy-note parser on a labelled set.

Run from the backend folder:
    python -m evaluation.eval_parser evaluation/dev_set.json
"""
import json
import sys

from app.note_parser import parse_note


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def main(path: str) -> None:
    with open(path, encoding="utf-8") as fh:
        cases = json.load(fh)

    counts = {"allergen": [0, 0, 0], "custom": [0, 0, 0]}
    exact = 0
    missed_allergies = 0  # an allergy the customer stated that was NOT found: the dangerous kind
    failures = []

    for case in cases:
        got = parse_note(case["text"])
        for kind, want, have in (
            ("allergen", set(case["allergens"]), set(got.allergens)),
            ("custom", {c.lower() for c in case["custom"]}, set(got.custom_items)),
        ):
            counts[kind][0] += len(want & have)
            counts[kind][1] += len(have - want)
            counts[kind][2] += len(want - have)
            if kind == "allergen":
                missed_allergies += len(want - have)
        ok = set(case["allergens"]) == set(got.allergens) and {
            c.lower() for c in case["custom"]
        } == set(got.custom_items)
        exact += ok
        if not ok:
            failures.append((case, got))

    print(f"Sentences: {len(cases)}")
    print(f"Exact match: {exact}/{len(cases)} ({exact / len(cases):.0%})")
    for kind, (tp, fp, fn) in counts.items():
        p, r, f = prf(tp, fp, fn)
        print(f"{kind:9s} precision {p:.2f}  recall {r:.2f}  F1 {f:.2f}  (tp {tp}, fp {fp}, fn {fn})")
    print(f"Allergies stated but NOT found: {missed_allergies}")
    for case, got in failures:
        print("\nFAIL:", case["text"])
        print("  expected:", case["allergens"], case["custom"])
        print("  got:     ", list(got.allergens), got.custom_items)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "evaluation/dev_set.json")