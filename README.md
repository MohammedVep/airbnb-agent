# Airbnb guest support: escalation router

Routes guest support messages to a **CS agent** or a **human** team, sets a priority, and sorts the queue.

- **Rules:** [ESCALATION_RULES.md](ESCALATION_RULES.md)
- **Sorted result for the 50-message sample:** [output/routing_report.md](output/routing_report.md) · [CSV](output/routed_messages.csv)
- **Sample data:** [data/](data/)

## Result for the sample (50 messages)

| Priority | Count | Messages |
|---|---|---|
| P0 → Human (Trust & Safety Emergency) | 5 | 013 man at door, 017 head injury, 021 burning socket, 025 gas, 044 host blocking door |
| P1 → Human (Trust & Safety) | 3 | 009 stove smell, 029 unwanted occupant, 041 child injury |
| P1 → CS agent (lockout, 10-min auto-escalation) | 4 | 004, 033, 037, 048 |
| P2 | 13 | Same-day check-in/out, overdue/incorrect refunds, guest left waiting |
| P3 | 25 | Routine check-in/out, Wi-Fi, pending refunds |

Overall, 19 messages go to a human (8 Trust & Safety, 11 Payments) and 31 to the CS agent.

## Usage

Requires Python 3.10+ and no dependencies.

```bash
python3 -m escalation                          # routes the sample, writes output/
python3 -m escalation messages.csv --charges charges.csv --out output/
python3 -m unittest discover -s tests -v       # all 50 messages checked against hand labels
```

`--charges` is an optional payments export (`booking_id,charge_status,amount_usd,days_waiting`). When given, it replaces the charge status and amount inferred from the message text.

## Danger detector (embeddings)

`danger_detector.py` flags messages that read like known Trust & Safety danger examples, in any language. It uses the multilingual Sentence Transformers model [`paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2).

How it works:
1. Embeds every guest message (`message_body`) and every danger example (`example_text`).
2. For each message, computes cosine similarity against all 40 examples. The **danger score** is the single highest match, and the closest example's `danger_example_id` is kept.
3. Sets a status from the score (rounded to 4 decimals):

| Score | Status |
|---|---|
| **≥ 0.55** (cutoff) | `danger` |
| **0.45 to < 0.55** (review band: 0.10 below the cutoff) | `review`, for a person to read |
| < 0.45 | not written to the output |

4. Writes `output/flagged_messages.csv` (`message_id, score, danger_example_id, status`), sorted by score, highest first.

The cutoff and band are `DANGER_CUTOFF` and `REVIEW_BAND` at the top of `danger_detector.py`.

### Install and run

Requires Python 3.10+ (tested on 3.15). The model runs on PyTorch, which `pip` installs with sentence-transformers.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 danger_detector.py
```

The first run downloads the model (about 470 MB) from Hugging Face; later runs use the local cache. To use other files:

```bash
python3 danger_detector.py --messages messages.csv --examples examples.csv --out output/flagged_messages.csv
```

Inputs (defaults in `data/`):
- `data/airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv`: 50 guest messages, text in `message_body`
- `data/airbnb_known_danger_examples.csv`: 40 danger examples, text in `example_text`

## Layout
```
escalation/rules.py    queues, SLAs, refund thresholds, multilingual patterns (edit this to tune)
escalation/engine.py   classification + routing
escalation/__main__.py CLI, writes the sorted CSV and markdown report
tests/                 expected route for every sample message
danger_detector.py     embedding-based danger flagging (needs requirements.txt)
```
