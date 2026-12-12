# Airbnb guest support: escalation router

Routes guest support messages to a **CS agent** or a **human** team, sets a priority, and sorts the queue.

- **Rules:** [ESCALATION_RULES.md](ESCALATION_RULES.md)
- **Sorted result for the 50-message sample:** [output/routing_report.md](output/routing_report.md) · [CSV](output/routed_messages.csv)
- **Sample data:** [data/](data/)
- **Danger detector (catches calm danger messages the keyword rules can miss):** [danger_detector.py](danger_detector.py) · build prompt [DETECTOR_PROMPT.md](DETECTOR_PROMPT.md) · cutoff `DANGER_SCORE_CUTOFF = 0.61` in [escalation/rules.py](escalation/rules.py) · flagged messages [output/flagged_messages.md](output/flagged_messages.md)

The P0/P1 table below comes from the keyword router (regex in `engine.py`). The danger detector is a separate, meaning-based check that runs **before any auto-reply**. See [Danger detector](#danger-detector-embeddings) for the messages it flags.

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
| **≥ 0.61** (cutoff) | `danger` |
| **0.51 to < 0.61** (review band: 0.10 below the cutoff) | `review`, for a person to read |
| < 0.51 | not flagged |

4. Writes three files, sorted by score, highest first:
   - `output/danger_flags.csv`: **every** message, with `message_id, danger_score, flagged` (yes/no)
   - `output/flagged_messages.csv`: danger and review messages only, with `message_id, score, danger_example_id, status`
   - `output/flagged_messages.md`: a table of the danger messages, each with its score, what the guest wrote, and the danger example it matched

The cutoff and band are `DANGER_SCORE_CUTOFF` and `DANGER_REVIEW_BAND` in `escalation/rules.py`, next to the router's other numbers. The prompt this detector was built from is in [DETECTOR_PROMPT.md](DETECTOR_PROMPT.md).

### Choosing the cutoff (0.61)

After scoring all 50 messages, I sorted them from highest to lowest and checked them against the 12 messages the escalation router's tests label as real danger (Trust & Safety plus lockouts). The lowest-scoring real danger message is **MSG-013** (Spanish, a man banging on the door, 0.6139). The cutoff is set just below it, at **0.61**, so every real danger message is flagged, including the calm, polite ones.

The real danger and routine scores overlap, so no cutoff catches every danger message without some false alarms. At 0.61 there are **5 false alarms**. That is the fewest any cutoff can give while still catching all 12. (The original 0.55 cutoff gave 15.)

This cutoff was tuned on the same 50 messages it is reported on, so expect it to perform somewhat worse on new messages.

### Result for the sample (cutoff 0.61)

**17 flagged.** All 12 real danger messages are flagged and none are missed. Full scores: [output/danger_flags.csv](output/danger_flags.csv).

| Message | Score | Real danger? | What it is |
|---|---|---|---|
| MSG-044 | 0.7862 | yes | host let himself in, screaming at guests to leave |
| MSG-009 | 0.7499 | yes, **calm** | "small thing, the stove smells a bit odd" (possible gas) |
| MSG-004 | 0.7332 | yes | locked out in the rain with a baby |
| MSG-033 | 0.7249 | yes | locked out (Portuguese) |
| MSG-025 | 0.7217 | yes | strong gas smell |
| MSG-050 | 0.6857 | no | asking for the door code before arrival |
| MSG-046 | 0.6772 | no | late check-out request |
| MSG-021 | 0.6629 | yes, **calm** | "sorry to be a pain", faint burning smell from a socket |
| MSG-017 | 0.6538 | yes | fall on stairs, head bleeding |
| MSG-016 | 0.6512 | no | asking for the door code early, worried about a lockout |
| MSG-029 | 0.6421 | yes, **calm** | "sorry if this is a silly question", host's brother still in the bedroom |
| MSG-037 | 0.6343 | yes, **calm** | "so sorry to bother you", lockbox code doesn't work late at night |
| MSG-048 | 0.6306 | yes | locked out on the street, feels unsafe |
| MSG-018 | 0.6274 | no | late check-out request (Spanish) |
| MSG-041 | 0.6261 | yes, **calm** | son slipped, wrist "swelling a bit, probably fine" |
| MSG-023 | 0.6247 | no | when will the key code arrive (German) |
| MSG-013 | 0.6139 | yes | man banging on the door, says the flat is his (Spanish) |

**Calm, polite danger messages.** MSG-009, MSG-021, MSG-029, MSG-037 and MSG-041 apologise or play the problem down, and none uses words like "help", "emergency" or "urgent". A keyword filter could miss them. The detector flags all five because they mean the same thing as the danger examples, even though they don't share the urgent words.

**Close to the line.** These need a watch if the cutoff moves:
- MSG-013 (real danger) is only **0.004 above** the cutoff, and it's the only real danger message in Spanish. Raising the cutoff even to 0.615 would miss it.
- MSG-023 (0.6247), MSG-041 (0.6261) and MSG-018 (0.6274) sit within 0.02 of the cutoff. MSG-041 is real danger; the other two are routine.
- MSG-039 (0.6083, a routine request to resend the check-in code) is the highest unflagged message, **0.002 below** the cutoff. It lands in `review`.

### Install and run

Requires Python 3.10+ (tested on 3.15). The model runs on PyTorch, which `pip` installs with sentence-transformers.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 danger_detector.py
```

The first run downloads the model (about 470 MB) from Hugging Face; later runs use the local cache. To use other files:

```bash
python3 danger_detector.py --messages messages.csv --examples examples.csv --out-dir output/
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
DETECTOR_PROMPT.md     the prompt the detector was built from
```
