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

## Layout
```
escalation/rules.py    queues, SLAs, refund thresholds, multilingual patterns (edit this to tune)
escalation/engine.py   classification + routing
escalation/__main__.py CLI, writes the sorted CSV and markdown report
tests/                 expected route for every sample message
```
