# Detector prompt

The prompts that built `danger_detector.py`, kept next to the code they produced. If you change the detector's behaviour, update this file too.

## The build prompt (current, complete)

Use this prompt to rebuild the detector from scratch. Sections 1 and 2 below are the original prompts it was put together from.

> Build a Python danger detector for Airbnb guest support messages, using the multilingual Sentence Transformers model `paraphrase-multilingual-MiniLM-L12-v2`. Its job is to catch danger messages that keyword rules miss, especially **calm or apologetic ones** ("small thing, the stove smells a bit odd", "sorry to be a pain, faint burning smell from the socket").
>
> - **Guest messages:** `data/airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv` (50 messages, text in `message_body`; the same data as `data/guest_support_messages_2026-10-19_to_2026-11-16.csv`).
> - **Known danger examples:** `data/airbnb_known_danger_examples.csv` (40 Trust & Safety examples, text in `example_text`, labelled by `message_type` and calm/urgent `tone`).
> - **Every message gets a danger score:** embed every message and every example, compute cosine similarity against all 40 examples, and take the single highest match as the score. Keep the closest example's `danger_example_id`.
> - **Cutoff:** `DANGER_SCORE_CUTOFF = 0.61` in `escalation/rules.py`. A score at or above it means "send to a person now". Scores 0.10 below it (`DANGER_REVIEW_BAND`) are marked review. Reason: 0.61 is just below the lowest real danger score in the sample (MSG-013, 0.6139), so every calm danger message is caught.
> - **Order:** the triage agent runs this check **before any auto-reply**. A message at or above the cutoff gets no auto-reply until a person has read it.
> - **Outputs:** `output/danger_flags.csv` (every message: score, flagged yes/no), `output/flagged_messages.csv` (danger + review, with closest example), `output/flagged_messages.md` (table of flagged messages with score and why).

## 1. Build the detector

> Build a Python danger detector in this repo using a multilingual Hugging Face Sentence Transformers model, such as paraphrase-multilingual-MiniLM-L12-v2.
>
> 1. Load airbnb_guest_messages_sample_2026-10-19_to_2026-11-16.csv (50 guest messages, text in message_body) and airbnb_known_danger_examples.csv (40 danger examples, text in example_text).
> 2. Embed every message and every example with the model.
> 3. For each message, compute cosine similarity against all 40 examples. Its danger score is the single highest match. Keep the danger_example_id of that closest example.
> 4. Flag a message as danger if its score is 0.55 or above. Mark scores within 0.10 below 0.55 as review, for a person to read.
> 5. Save flagged_messages.csv with message_id, score, closest danger_example_id and status (danger or review), sorted by score from high to low.
> 6. Add a requirements.txt and a README explaining how to install and run it, and stating the cutoff and review band used.

## 2. Score every message and calibrate the cutoff

> Output a score for every message.
>
> After the detector scores all 50 messages, pick a cutoff that catches every calm danger message without flagging lots of routine ones, and write down the number. Sort the scored messages from highest to lowest, look at where the danger ones end and the routine ones begin, set the cutoff just below the lowest real danger score, and add a note on which messages sit close to the line.
>
> Run the detector on all 50 messages and list every message at or above the cutoff, with its score next to it. Add output/danger_flags.csv with message_id, danger score and flagged yes or no for every message. Put a short list in the README of the ones it flagged, and call out any polite ones, like MSG-041 or MSG-029, that keywords might have missed.

## Decisions made while building

- **Cutoff 0.61, review band 0.51 to 0.61,** stored in `escalation/rules.py` next to the router's other thresholds. A reviewer suggested 0.7, but that would miss four of the five calm danger messages (MSG-021 0.6629, MSG-029 0.6421, MSG-037 0.6343, MSG-041 0.6261). The lowest-scoring real danger message is MSG-013 (0.6139), not MSG-021 (0.6629) as first assumed, so the cutoff sits just below MSG-013. The README explains the reasoning and lists messages near the line.
- **Ground truth:** the 12 messages that `tests/test_routing.py` routes to Trust & Safety or treats as lockouts.
- **Inputs** live in `data/`. **Outputs** go to `output/`, matching the escalation router.
- **Scores are rounded to 4 decimals before comparing with the cutoff**, so the CSV value always agrees with its status.
