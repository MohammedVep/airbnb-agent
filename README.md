# Airbnb guest support: escalation router

Routes guest support messages to a **CS agent** or a **human** team, sets a priority, and sorts the queue.

- **Rules:** [ESCALATION_RULES.md](ESCALATION_RULES.md)
- **Sorted result for the 50-message sample:** [output/routing_report.md](output/routing_report.md) · [CSV](output/routed_messages.csv)
- **Sample data:** [data/](data/)
- **Triage agent (FastAPI `POST /triage`, answers or escalates):** [triage/](triage/) · build prompt [TRIAGE_PROMPT.md](TRIAGE_PROMPT.md) · [usage](#triage-agent-fastapi-post-triage)
- **Triage dashboard (Next.js, for Vercel):** [dashboard/](dashboard/). Every held-out message (`airbnb_guest_messages_holdout_*.csv`, 17 to 30 Nov 2026) run through the triage agent: escalate or answer on its own, with the Lisbon lockbox (MSG-072) as the top issue. Refresh the data with `python3 -m triage.batch`, then `cd dashboard && npm run build`.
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

## Triage agent (FastAPI, `POST /triage`)

The prompt this agent was built from, and the decisions made while building it, are in [TRIAGE_PROMPT.md](TRIAGE_PROMPT.md).

Answers a guest message itself or escalates it. Each guest's booking is read **live from Supabase on every message**, so a changed door code is used right away.

**Bookings source**
- **Supabase (main source):** set `SUPABASE_URL` and `SUPABASE_KEY` in `.env` (optional `SUPABASE_BOOKINGS_TABLE`, default `bookings`). Use a **secret** key (`sb_secret_...`), server-side only. The table holds door codes, so Row Level Security stays on with no public read access.
  1. Create the table: run [`supabase/bookings.sql`](supabase/bookings.sql) in the Supabase SQL Editor.
  2. Load the CSV: `python3 -m triage.seed_supabase` (`--dry-run` to preview). Booking IDs with conflicting rows are skipped and listed.
- **CSV backup:** `Mock Supabase bookings table for the 50-message sample.csv` (or `BOOKINGS_CSV`). It is used only when Supabase isn't configured or can't be reached. An answer from the backup is marked `needs_human_review`, since the code may be out of date. A booking that Supabase says doesn't exist is never looked up in the CSV.
- `GET /health` shows `bookings_backend` and `supabase_error`. Each `/triage` response has `booking_source` (`supabase` | `csv` | `csv_backup`) and `booking_note`.

Every message goes through these checks, in order. The first one that matches decides:
1. **Safety (keyword rules R1/R2):** life safety or a possible hazard goes to Trust & Safety (human), and the reply includes the local emergency number.
2. **Safety (danger score ≥ 0.61):** goes to Trust & Safety (human). Scores in the review band (0.51 to 0.61) can still be answered, but the result is marked `needs_human_review`.
3. **Other rules:** refunds go to Payments (human). Lockouts and Wi-Fi go to the CS agent.
4. **Auto-answer:** only when every question in the message is about **host response status, check-in code, check-in date/time, check-out date/time or booking ID**, and the booking is found. Anything else goes to the CS agent. A booking ID with no booking asks the guest for their ID. A booking ID that appears more than once in the CSV with different details is never answered and goes to the CS agent.

```bash
pip install -r requirements.txt
uvicorn triage.app:app --reload            # loads the danger model at startup (a few seconds)
python3 -m triage.chat                     # type messages as a guest, in a second terminal

curl -X POST localhost:8000/triage -H 'content-type: application/json' \
     -d '{"booking_id": "HMX5N9PB2E", "message": "What is my check-in code?"}'
```

Request: `message` (required), `booking_id` (optional; read from the message if left out), `guest_local_time` (optional `HH:MM`).
Response: `action` (`answer` | `escalate` | `ask_booking_id`), `handled_by` (`agent` | `cs_agent` | `human`), `reply` (what the guest sees), `queue`, `priority`, `sla_minutes`, `rule`, `reason`, `answered_topics`, `needs_human_review`, `reply_source`, `model_note`, `safety` (`danger_score`, `closest_danger_example`, `danger_status`, `keyword_rule`). Interactive docs are at `/docs`.

**Reply wording (OpenRouter):** when `OPENROUTER_MODEL` and `OPENROUTER_KEY` are set in `.env`, the model words the agent's **answers** only (in the guest's language). The rules above still decide everything. The model sees the guest's message and only the facts being shared. Its reply is used only if it keeps every code, date and time exactly and adds no other number. Otherwise, or if the call fails, the template reply is sent. `reply_source` in the response says which one was used, and `model_note` says why the model's wording was not used. Safety and escalation replies are always fixed text. The model is called with a single `send_reply` tool, so tool-call-only models such as `scaledown/toolcall-fast:free` work.

> The API trusts the `booking_id` it is given. Before real use, take it from the guest's signed-in session, not from the request body or the message, or anyone who knows a booking ID can get its door code.

## Layout
```
escalation/rules.py    queues, SLAs, refund thresholds, multilingual patterns (edit this to tune)
escalation/engine.py   classification + routing
escalation/__main__.py CLI, writes the sorted CSV and markdown report
tests/                 expected route for every sample message, triage agent rules
triage/                triage agent: agent.py (decisions), app.py (FastAPI), bookings.py (Supabase + CSV backup), safety.py, llm.py, chat.py, seed_supabase.py
supabase/bookings.sql  bookings table for Supabase (RLS on)
danger_detector.py     embedding-based danger flagging (needs requirements.txt)
DETECTOR_PROMPT.md     the prompt the detector was built from
TRIAGE_PROMPT.md       the prompt the triage agent was built from
```
