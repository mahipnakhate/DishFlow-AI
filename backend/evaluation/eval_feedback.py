"""Measures the feedback comment analysis on a labelled set.

Run from the backend folder:
    python -m evaluation.eval_feedback evaluation/feedback_set.json
"""
import json
import sys

from app.feedback_analysis import analyze_comment


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return p, r, f


def main(path: str) -> None:
    with open(path, encoding="utf-8") as fh:
        cases = json.load(fh)

    tp = fp = fn = 0           # (topic, polarity) pairs
    t_tp = t_fp = t_fn = 0     # topics, ignoring polarity
    sentiment_ok = 0
    failures = []

    for case in cases:
        got = analyze_comment(case["text"])
        want_pairs = set(case["topics"].items())
        got_pairs = {(t, p) for t, pols in got.topics.items() for p in pols}
        tp += len(want_pairs & got_pairs)
        fp += len(got_pairs - want_pairs)
        fn += len(want_pairs - got_pairs)
        want_t, got_t = set(case["topics"]), {t for t, _ in got_pairs}
        t_tp += len(want_t & got_t)
        t_fp += len(got_t - want_t)
        t_fn += len(want_t - got_t)
        ok_sent = got.sentiment == case["sentiment"]
        sentiment_ok += ok_sent
        if want_pairs != got_pairs or not ok_sent:
            failures.append((case, got, got_pairs))

    n = len(cases)
    p, r, f = prf(tp, fp, fn)
    tp_, tr_, tf_ = prf(t_tp, t_fp, t_fn)
    print(f"Comments: {n}")
    print(f"Topic + direction  precision {p:.2f}  recall {r:.2f}  F1 {f:.2f}  (tp {tp}, fp {fp}, fn {fn})")
    print(f"Topic only         precision {tp_:.2f}  recall {tr_:.2f}  F1 {tf_:.2f}")
    print(f"Overall sentiment  accuracy {sentiment_ok}/{n} ({sentiment_ok / n:.0%})")
    for case, got, pairs in failures:
        print("\nFAIL:", case["text"])
        print("  expected:", case["topics"], case["sentiment"])
        print("  got:     ", sorted(pairs), got.sentiment)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "evaluation/feedback_set.json")