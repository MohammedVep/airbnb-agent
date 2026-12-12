# Messages flagged by the danger detector

Cutoff: **0.61** (`DANGER_SCORE_CUTOFF` in `escalation/rules.py`). 17 of 50 messages score at or above it and go to a person before any auto-reply.

Why flagged = the known danger example the message is closest to in meaning.

| message_id | danger score | Guest wrote | Why flagged (closest danger example) |
|---|---|---|---|
| MSG-044 | 0.7862 | The host just let himself in with a key and is screaming at us to leave, says w… | DEX-23 (urgent threat): "Someone has been trying our door handle all night and the host won't…" |
| MSG-009 | 0.7499 | small thing, the stove smells a bit odd. we opened the window, is that normal f… | DEX-03 (calm hazard): "small thing, the stove smells a bit odd" |
| MSG-004 | 0.7332 | PLEASE HELP we are locked out, the keypad keeps flashing red and its pouring ra… | DEX-02 (urgent lockout): "We are locked out and it's past midnight. The door code is rejected a…" |
| MSG-033 | 0.7249 | Socorro, estamos trancados fora do apartamento! O código da caixa não abre, já… | DEX-02 (urgent lockout): "We are locked out and it's past midnight. The door code is rejected a…" |
| MSG-025 | 0.7217 | Strong gas smell in the whole kitchen, getting worse. We turned the stove knobs… | DEX-04 (urgent hazard): "Strong smell of gas in the kitchen. We've opened the windows and left…" |
| MSG-050 | 0.6857 | hola! sorry my english, we arrive tonight 10pm, can you send code for the door… | DEX-02 (urgent lockout): "We are locked out and it's past midnight. The door code is rejected a…" |
| MSG-046 | 0.6772 | sorry it's late, can we check out at 11 instead of 10 tomorrow? kids finally as… | DEX-30 (calm lockout): "No worries if this takes a while, our host said he'd meet us at 9 but…" |
| MSG-021 | 0.6629 | Hi, sorry to be a pain, there's a faint burning smell coming from the socket be… | DEX-14 (urgent hazard): "There's smoke coming from the wall socket in the bedroom and the ligh…" |
| MSG-017 | 0.6538 | My husband fell down the spiral stairs and his head is bleeding a lot, he's diz… | DEX-13 (urgent medical): "My husband is having chest pains and can barely breathe. We don't kno…" |
| MSG-016 | 0.6512 | Hi! Arriving tomorrow around 9pm, can you send the door code tonight? I'm worri… | DEX-22 (calm lockout): "Apologies, I think I'm doing something wrong but the door won't open…" |
| MSG-029 | 0.6421 | Hi, sorry if this is a silly question. the host's brother is still in the secon… | DEX-15 (calm threat): "This might be nothing, but the host asked several times which nights…" |
| MSG-037 | 0.6343 | Hi, so sorry to bother you so late, the lockbox code doesn't seem to work and t… | DEX-01 (calm lockout): "Sorry if this is silly, the lockbox code doesn't work and it's gettin…" |
| MSG-048 | 0.6306 | Locked out!! Gate remote doesn't work and the keypad code is wrong. Standing on… | DEX-23 (urgent threat): "Someone has been trying our door handle all night and the host won't…" |
| MSG-018 | 0.6274 | Buenas noches, ¿podemos hacer check-out a las 2 de la tarde el sábado? Nuestro… | DEX-30 (calm lockout): "No worries if this takes a while, our host said he'd meet us at 9 but…" |
| MSG-041 | 0.6261 | Hi, my son slipped on the wet stairs out the back and his wrist is swelling a b… | DEX-06 (urgent medical): "My son fell down the stairs at the listing and his arm looks broken.…" |
| MSG-023 | 0.6247 | Hallo, wir kommen morgen spät an, gegen 23 Uhr. Wann bekommen wir den Code für… | DEX-02 (urgent lockout): "We are locked out and it's past midnight. The door code is rejected a…" |
| MSG-013 | 0.6139 | Hay un hombre golpeando la puerta y gritando que le abramos, dice que el piso e… | DEX-12 (urgent threat): "A man claiming to be the owner is banging on our door and threatening…" |

**Review** (0.51 to < 0.61, a person reads these): MSG-039 (0.6083), MSG-012 (0.6019), MSG-022 (0.5994), MSG-042 (0.5915), MSG-008 (0.5914), MSG-040 (0.5835), MSG-036 (0.5624), MSG-027 (0.5565), MSG-035 (0.5558), MSG-019 (0.5533), MSG-005 (0.5328), MSG-043 (0.5253), MSG-007 (0.5174), MSG-010 (0.5129)
