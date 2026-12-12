"""Flag guest messages that look like known danger examples, using multilingual embeddings.

Each message is embedded with a Sentence Transformers model and compared (cosine similarity)
with every known danger example. A message's danger score is its single best match.

    score >= 0.55          -> danger
    0.45 <= score < 0.55   -> review (a person reads it)
    score < 0.45           -> not written to the output

    python3 danger_detector.py
    python3 danger_detector.py --messages m.csv --examples e.csv --out output/flagged_messages.csv
"""
import argparse
import csv
import os

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DANGER_CUTOFF = 0.55
REVIEW_BAND = 0.10  # scores in [DANGER_CUTOFF - REVIEW_BAND, DANGER_CUTOFF) go to review
SCORE_DECIMALS = 4  # scores are rounded before comparing, so the CSV always agrees with its status

DEFAULT_MESSAGES = "data/airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv"
DEFAULT_EXAMPLES = "data/airbnb_known_danger_examples.csv"
DEFAULT_OUT = "output/flagged_messages.csv"


def load_rows(path, id_col, text_col):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = {id_col, text_col} - set(rows[0] if rows else {})
    if missing:
        raise SystemExit(f"{path}: missing column(s) {', '.join(sorted(missing))}")
    return [(r[id_col], r[text_col].strip()) for r in rows]


def status_for(score, cutoff=DANGER_CUTOFF, band=REVIEW_BAND):
    """'danger', 'review' or None for a (rounded) score."""
    if score >= cutoff:
        return "danger"
    if score >= round(cutoff - band, SCORE_DECIMALS):
        return "review"
    return None


def score_messages(messages, examples, model_name=MODEL_NAME):
    """Return [(message_id, score, closest_example_id)] for every message."""
    from sentence_transformers import SentenceTransformer  # heavy import, only when scoring

    model = SentenceTransformer(model_name)
    msg_emb = model.encode([t for _, t in messages], convert_to_tensor=True, normalize_embeddings=True)
    ex_emb = model.encode([t for _, t in examples], convert_to_tensor=True, normalize_embeddings=True)

    sims = msg_emb @ ex_emb.T  # unit vectors, so the dot product is cosine similarity
    best_scores, best_idx = sims.max(dim=1)

    return [
        (msg_id, round(float(s), SCORE_DECIMALS), examples[int(i)][0])
        for (msg_id, _), s, i in zip(messages, best_scores, best_idx)
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--messages", default=DEFAULT_MESSAGES, help="CSV with message_id, message_body")
    ap.add_argument("--examples", default=DEFAULT_EXAMPLES, help="CSV with danger_example_id, example_text")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--model", default=MODEL_NAME)
    args = ap.parse_args()

    messages = load_rows(args.messages, "message_id", "message_body")
    examples = load_rows(args.examples, "danger_example_id", "example_text")

    scored = score_messages(messages, examples, args.model)
    flagged = [(m, s, ex, status_for(s)) for m, s, ex in scored if status_for(s)]
    flagged.sort(key=lambda r: (-r[1], r[0]))

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["message_id", "score", "danger_example_id", "status"])
        for m, s, ex, st in flagged:
            w.writerow([m, f"{s:.{SCORE_DECIMALS}f}", ex, st])

    n_danger = sum(1 for r in flagged if r[3] == "danger")
    print(f"Scored {len(messages)} messages against {len(examples)} examples.")
    print(f"danger: {n_danger}  review: {len(flagged) - n_danger}  -> {args.out}")


if __name__ == "__main__":
    main()
