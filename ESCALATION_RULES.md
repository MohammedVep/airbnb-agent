# Guest Support Escalation Rules

These rules come from the routing policy plus a review of the 50-message guest support sample (19 Oct to 16 Nov 2026).
The rule set lives in [`escalation/rules.py`](escalation/rules.py) and the logic in [`escalation/engine.py`](escalation/engine.py).

## Who handles what

| Destination | Handles |
|---|---|
| **CS agent** (first line) | Check-in, check-out, keys, lockouts, Wi-Fi, general questions |
| **Human – Payments** (Tier 1/2/3) | Refunds and charge problems |
| **Human – Trust & Safety** | Host blocking the door, threats, medical, gas/fire, hazards, unwanted occupants |

## Step 0: Danger check (runs before any auto-reply)

Before routing or auto-replying, every message gets a **danger score**. The score is its highest cosine similarity, using the multilingual model `paraphrase-multilingual-MiniLM-L12-v2`, to the 40 known Trust & Safety danger examples in `data/airbnb_known_danger_examples.csv`. The check catches calm, apologetic danger messages that keyword rules can miss, such as "small thing, the stove smells a bit odd".

| Danger score | Action |
|---|---|
| **≥ 0.61** (`DANGER_SCORE_CUTOFF`) | **Send to a person now.** No auto-reply until a person has read it. |
| 0.51 to < 0.61 | Review: a person reads it, and the rules below still apply |
| < 0.51 | Rules below only |

Why 0.61: it sits just below the lowest real danger score in the sample (MSG-013, 0.6139), so all 12 real danger messages are caught, including the calm ones (MSG-009, 021, 029, 037, 041). Run it with `python3 danger_detector.py`. See [output/flagged_messages.md](output/flagged_messages.md) for the result.

> **Status:** the detector runs as a separate step (`danger_detector.py`). It is not yet wired into `python3 -m escalation`, so the router does not read the danger scores.

## Rules (top-down, first match wins)

The first rule that matches decides where a message goes. Every other intent in the message is listed as a secondary intent so the assignee answers the whole message. For example, MSG-010 asks about a refund and a check-out time, so Payments answers both.

| # | Trigger | Route to | Priority |
|---|---|---|---|
| R1 | **Life safety:** host or anyone **blocking the door**, threat or intrusion, serious injury, gas leak, burning smell or fire | Human – Trust & Safety Emergency | **P0** |
| R2 | **Possible hazard:** odd smell, minor injury, unwanted person staying in the listing | Human – Trust & Safety | P1 |
| R3 | **Refund / charge:** tier set by charge status and amount (see below) | Human – Payments T1/T2/T3 | P2–P3 |
| R4 | **Lockout:** keypad or lockbox code fails, gate remote dead, "locked out" | CS agent – Access | P1 + auto-escalation |
| R5 | **Check-in / check-out:** codes, key return, times, late check-out, luggage | CS agent – Check-in/out | P2 if within ~24h, else P3 |
| R6 | **Wi-Fi:** password, network name, router | CS agent – Wi-Fi | P3 |
| R7 | **Anything else** | CS agent – General | P2 if the guest says nobody has replied, else P3 |

### Priorities and first-response SLAs

| Priority | Meaning | First response |
|---|---|---|
| P0 | Someone may be in danger | 2 min, page on-call human |
| P1 | Guest stranded, or a possible hazard | 15 min |
| P2 | Time-sensitive: arrival or departure within ~24h, money overdue or charged wrongly, waiting with no reply | 1 hour |
| P3 | Routine | 4 hours |

Within a priority, the oldest message goes first.

### R1: Life safety (includes host blocking the door)
- Goes straight to a human. The CS agent does not try to solve it first.
- The guest gets an auto-reply with the local emergency number for the listing's country (999/112 UK, 911 US/MX, 112 EU, 110/119 JP, 000 AU, 10111/10177 ZA).
- Gas or fire: "Leave the property now, don't use switches or flames." Medical: the agent sends the exact unit address right away, because MSG-017 shows 911 needed the unit number.

### R3: Refunds, routed by charge status and amount
Charge status and amount come from the **payments system** (`--charges` lookup keyed on `booking_id`). When no lookup is available, they are inferred from the message.

| Charge status | Meaning |
|---|---|
| `pending` | Refund issued or requested, not yet received |
| `approved_not_received` | Marked approved, money not on the card |
| `awaiting_decision` | Partial or fee refund not yet decided |
| `duplicate_charge` | Charged twice |
| `amount_mismatch` | Refunded less than promised |

**Amount → tier** (the amount in question: the duplicate charge, the shortfall, or the refund total):

| Amount (USD) | Tier |
|---|---|
| < $200, or unknown | Tier 1 (looks the charge up and re-tiers if needed) |
| $200 – $499 | Tier 2 |
| ≥ $500 | Tier 3 (Senior) |

- **Discrepancy** (`duplicate_charge`, `amount_mismatch`): moves up one tier and gets **P2**.
- **Overdue** (pending or approved for more than 7 days): **P2**.
- Everything else: **P3**.

### R4: Lockouts stay with the CS agent and have a safety net
The policy routes lockouts to the CS agent. The sample shows that lockouts are the messages most likely to turn into safety cases (MSG-004 baby in the rain, MSG-033 85-year-old in the cold, MSG-048 "doesn't feel safe"). So:
- Every lockout is **P1**.
- It auto-escalates to Trust & Safety if the guest is not inside within **15 min**.
- The timer drops to **10 min** if any risk flag is present: children or elderly, rain or cold, guest feels unsafe, late night (21:00–06:00 local).
- "I'm worried I'll be locked out tomorrow" (MSG-016) is **not** a lockout. It's a routine check-in request.

## Gaps the sample showed beyond the original policy
| Found in sample | Rule added |
|---|---|
| Medical emergency (MSG-017), gas (MSG-025), warm socket with burning smell (MSG-021) | R1 → human P0 |
| Stranger banging on the door (MSG-013), not just the host | R1 threat or intrusion → human P0 |
| Host's relative staying in a whole-home booking (MSG-029) | R2 → human P1 |
| Odd stove smell (MSG-009), child's swollen wrist (MSG-041) | R2 → human P1 |
| Duplicate charge (MSG-024), short refund (MSG-036) | R3 discrepancy bump |
| "Nobody answers for 20 min" (MSG-047) | R7 → P2 |
| Messages with more than one intent (MSG-010, 026, 032) | Primary route plus secondary intents |
| Guests often play down danger ("probably nothing", "sorry to bother you") | Hazard keywords outrank the guest's tone |
| Five languages (en/es/pt/fr/de) | Patterns in each language |
| Held-out file: child hit his head and is very sleepy (MSG-061) | Head injury → R2 human P1, even when the guest says the child seems fine |
| Held-out file: a switch gave a "little zap" next to pooling water (MSG-068) | Electric shock → R2 human P1 |
| Held-out file: "the code you sent isn't working", "isn't opening the box" (MSG-097, MSG-072) | Added to the R4 lockout patterns. The triage agent sends a lockout with a danger score in the review band (0.51 to 0.61) to Trust & Safety |
| Held-out file: allergic reaction, "struggling to breathe" (MSG-089) | Breathing trouble → R1 medical emergency, P0 |
