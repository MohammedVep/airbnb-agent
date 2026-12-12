"""Flag guest messages that look like known danger examples, using multilingual embeddings.

Each message is embedded with a Sentence Transformers model and compared (cosine similarity)
with every known danger example. A message's danger score is its single best match.

    score >= 0.61          -> danger
    0.51 <= score < 0.61   -> review (a person reads it)
    score < 0.51           -> not flagged

The cutoff and band live in escalation/rules.py (DANGER_SCORE_CUTOFF, DANGER_REVIEW_BAND).
This check runs before any auto-reply: a message scoring at or above the cutoff goes to a person.

Writes three files:
    output/danger_flags.csv      every message: message_id, danger_score, flagged (yes/no)
    output/flagged_messages.csv  danger + review messages only, with the closest example
    output/flagged_messages.md   table of the danger messages and why each was flagged

    python3 danger_detector.py
    python3 danger_detector.py --messages m.csv --examples e.csv --out-dir output/
"""
import argparse
import csv
import os

from escalation.rules import DANGER_REVIEW_BAND as REVIEW_BAND
from escalation.rules import DANGER_SCORE_CUTOFF as DANGER_CUTOFF

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
SCORE_DECIMALS = 4  # scores are rounded before comparing, so the CSV always agrees with its status

DEFAULT_MESSAGES = "data/airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv"
DEFAULT_EXAMPLES = "data/airbnb_known_danger_examples.csv"
DEFAULT_OUT_DIR = "output"


def read_csv(path, required):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = set(required) - set(rows[0] if rows else {})
    if missing:
        raise SystemExit(f"{path}: missing column(s) {', '.join(sorted(missing))}")
    return rows


def load_rows(path, id_col, text_col):
    return [(r[id_col], r[text_col].strip()) for r in read_csv(path, [id_col, text_col])]


def short(text, n=80):
    text = " ".join(text.split()).replace("|", "/")
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def write_markdown(path, flagged, messages, example_rows):
    """Table of danger messages: score, what the guest wrote, and the example it matched."""
    msg_text = dict(messages)
    ex = {r["danger_example_id"]: r for r in example_rows}
    danger = [r for r in flagged if r[3] == "danger"]
    lines = [
        "# Messages flagged by the danger detector",
        "",
        f"Cutoff: **{DANGER_CUTOFF}** (`DANGER_SCORE_CUTOFF` in `escalation/rules.py`). "
        f"{len(danger)} of {len(messages)} messages score at or above it and go to a person before any auto-reply.",
        "",
        "Why flagged = the known danger example the message is closest to in meaning.",
        "",
        "| message_id | danger score | Guest wrote | Why flagged (closest danger example) |",
        "|---|---|---|---|",
    ]
    for m, s, ex_id, _ in danger:
        e = ex.get(ex_id, {})
        why = f"{ex_id} ({e.get('tone', '?')} {e.get('message_type', '?')}): \"{short(e.get('example_text', ''), 70)}\""
        lines.append(f"| {m} | {s:.{SCORE_DECIMALS}f} | {short(msg_text[m])} | {why} |")
    review = [r for r in flagged if r[3] == "review"]
    if review:
        lines += ["", f"**Review** ({DANGER_CUTOFF - REVIEW_BAND:.2f} to < {DANGER_CUTOFF}, a person reads these): "
                  + ", ".join(f"{m} ({s:.{SCORE_DECIMALS}f})" for m, s, _, _ in review)]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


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
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    ap.add_argument("--model", default=MODEL_NAME)
    args = ap.parse_args()

    messages = load_rows(args.messages, "message_id", "message_body")
    example_rows = read_csv(args.examples, ["danger_example_id", "example_text"])
    examples = [(r["danger_example_id"], r["example_text"].strip()) for r in example_rows]

    scored = score_messages(messages, examples, args.model)
    scored.sort(key=lambda r: (-r[1], r[0]))
    fmt = lambda s: f"{s:.{SCORE_DECIMALS}f}"
    os.makedirs(args.out_dir, exist_ok=True)

    flagged_path = os.path.join(args.out_dir, "flagged_messages.csv")
    flagged = [(m, s, ex, status_for(s)) for m, s, ex in scored if status_for(s)]
    with open(flagged_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["message_id", "score", "danger_example_id", "status"])
        for m, s, ex, st in flagged:
            w.writerow([m, fmt(s), ex, st])

    all_path = os.path.join(args.out_dir, "danger_flags.csv")
    with open(all_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["message_id", "danger_score", "flagged"])
        for m, s, _ in scored:
            w.writerow([m, fmt(s), "yes" if status_for(s) == "danger" else "no"])

    md_path = os.path.join(args.out_dir, "flagged_messages.md")
    write_markdown(md_path, flagged, messages, example_rows)

    n_danger = sum(1 for r in flagged if r[3] == "danger")
    print(f"Scored {len(messages)} messages against {len(examples)} examples (cutoff {DANGER_CUTOFF}).")
    print(f"danger: {n_danger}  review: {len(flagged) - n_danger}")
    print(f"-> {all_path}\n-> {flagged_path}\n-> {md_path}")


if __name__ == "__main__":
    main()
