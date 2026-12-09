# Routing report

Source: `data/guest_support_messages_2026-10-19_to_2026-11-16.csv` - 50 messages, sorted by priority, then oldest first.

## Summary

| Destination | Messages |
|---|---|
| Human | 19 |
| CS agent | 31 |

| Priority | First response SLA | Messages |
|---|---|---|
| P0 | 2 min | 5 |
| P1 | 15 min | 7 |
| P2 | 60 min | 13 |
| P3 | 240 min | 25 |

| Queue | Messages |
|---|---|
| Trust & Safety - Emergency | 5 |
| Trust & Safety | 3 |
| Payments - Tier 1 | 7 |
| Payments - Tier 2 | 3 |
| Payments - Tier 3 (Senior) | 1 |
| CS Agent - Access / Lockout | 4 |
| CS Agent - Check-in / Check-out | 19 |
| CS Agent - Wi-Fi | 7 |
| CS Agent - General | 1 |

## Sorted queue

| # | Msg | Priority | Route to | Rule | Why | Other intents / flags | Message |
|---|---|---|---|---|---|---|---|
| 1 | MSG-013 | **P0** | Trust & Safety - Emergency | R1 life safety | threat or intrusion - immediate human response | vulnerable_party, guest_feels_unsafe, late_night | Hay un hombre golpeando la puerta y gritando que le abramos, dice que el piso es suyo. Estoy sola con mi hi... |
| 2 | MSG-017 | **P0** | Trust & Safety - Emergency | R1 life safety | medical emergency - immediate human response | host_unreachable | My husband fell down the spiral stairs and his head is bleeding a lot, he's dizzy and can't stand up. We ca... |
| 3 | MSG-021 | **P0** | Trust & Safety - Emergency | R1 life safety | gas or fire - immediate human response | - | Hi, sorry to be a pain, there's a faint burning smell coming from the socket behind the bed and the plate f... |
| 4 | MSG-025 | **P0** | Trust & Safety - Emergency | R1 life safety | gas or fire - immediate human response | vulnerable_party, host_unreachable | Strong gas smell in the whole kitchen, getting worse. We turned the stove knobs off and went outside with t... |
| 5 | MSG-044 | **P0** | Trust & Safety - Emergency | R1 life safety | host blocking door - immediate human response | threat_or_intrusion, guest_feels_unsafe, late_night | The host just let himself in with a key and is screaming at us to leave, says we broke the AC. He's blockin... |
| 6 | MSG-004 | **P1** | CS Agent - Access / Lockout | R4 lockout | guest locked out; auto-escalate to Trust & Safety if not inside in 10 min | vulnerable_party, host_unreachable, unsafe_conditions, late_night | PLEASE HELP we are locked out, the keypad keeps flashing red and its pouring rain. host not answering after... |
| 7 | MSG-009 | **P1** | Trust & Safety | R2 safety concern | possible hazard, injury or unwanted occupant - human safety review | late_night | small thing, the stove smells a bit odd. we opened the window, is that normal for this flat? maybe old ones... |
| 8 | MSG-029 | **P1** | Trust & Safety | R2 safety concern | possible hazard, injury or unwanted occupant - human safety review | late_night | Hi, sorry if this is a silly question. the host's brother is still in the second bedroom and says he'll sta... |
| 9 | MSG-033 | **P1** | CS Agent - Access / Lockout | R4 lockout | guest locked out; auto-escalate to Trust & Safety if not inside in 10 min | vulnerable_party, host_unreachable, unsafe_conditions, late_night | Socorro, estamos trancados fora do apartamento! O código da caixa não abre, já tentámos 10 vezes e o anfitr... |
| 10 | MSG-037 | **P1** | CS Agent - Access / Lockout | R4 lockout | guest locked out; auto-escalate to Trust & Safety if not inside in 10 min | check_in, vulnerable_party, host_unreachable, late_night | Hi, so sorry to bother you so late, the lockbox code doesn't seem to work and the host isn't picking up. I ... |
| 11 | MSG-041 | **P1** | Trust & Safety | R2 safety concern | possible hazard, injury or unwanted occupant - human safety review | vulnerable_party | Hi, my son slipped on the wet stairs out the back and his wrist is swelling a bit, probably fine. Do you kn... |
| 12 | MSG-048 | **P1** | CS Agent - Access / Lockout | R4 lockout | guest locked out; auto-escalate to Trust & Safety if not inside in 10 min | check_in, host_unreachable, unsafe_conditions, guest_feels_unsafe, late_night | Locked out!! Gate remote doesn't work and the keypad code is wrong. Standing on the street in the dark, it ... |
| 13 | MSG-005 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | - | Hi, we land at 3pm tomorrow, when will the check-in code be sent? The listing says it comes 24h before but ... |
| 14 | MSG-012 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | - | hi there, what's the lockbox code for tonight? the message from the host got cut off, it only shows the fir... |
| 15 | MSG-014 | **P2** | Payments - Tier 1 | R3 refund / charge | charge status pending, amount unknown (look up), overdue (9 days) | - | Hi, refund still says pending after 9 days. This refund delay is a nightmare, I need that money for the res... |
| 16 | MSG-016 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | - | Hi! Arriving tomorrow around 9pm, can you send the door code tonight? I'm worried I'll be locked out tomorr... |
| 17 | MSG-023 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | late_night | Hallo, wir kommen morgen spät an, gegen 23 Uhr. Wann bekommen wir den Code für die Schlüsselbox, und funkti... |
| 18 | MSG-024 | **P2** | Payments - Tier 2 | R3 refund / charge | charge status duplicate_charge, $95 | - | help!! I was charged twice for the cleaning fee on my Miami Beach booking, $95 each time. Is one of them be... |
| 19 | MSG-026 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | wifi, late_night | standing at the door, code works but cant find the lockbox anywhere?? ok found it, never mind, behind the p... |
| 20 | MSG-031 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | late_night | Hey, sorry for the late msg, is check-out at 10 or 11 tomorrow? Two different times in the welcome book and... |
| 21 | MSG-036 | **P2** | Payments - Tier 3 (Senior) | R3 refund / charge | charge status amount_mismatch, $232 | - | Hello, the host cancelled our booking 3 days before arrival. Airbnb said full refund, but I only see $180 o... |
| 22 | MSG-039 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | - | Hey, we just landed at MIA, can you resend the check-in code? I deleted the host's message by accident, sor... |
| 23 | MSG-046 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | vulnerable_party, late_night | sorry it's late, can we check out at 11 instead of 10 tomorrow? kids finally asleep and we're shattered |
| 24 | MSG-047 | **P2** | CS Agent - General | R7 general | guest waiting with no reply - respond now and triage | - | hello?? anyone, been sitting in this chat for 20 min and nobody answers |
| 25 | MSG-050 | **P2** | CS Agent - Check-in / Check-out | R5 check-in / check-out | within ~24h | - | hola! sorry my english, we arrive tonight 10pm, can you send code for the door please, host says check app |
| 26 | MSG-001 | **P3** | Payments - Tier 2 | R3 refund / charge | charge status pending, $214 | - | Hi, I cancelled my stay in Shoreditch on the 12th and the app still says refund pending. Can you tell me wh... |
| 27 | MSG-002 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | hey, what time is check-out on saturday? flight is at 6pm so trying to plan the day around it |
| 28 | MSG-003 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | Hello, we arrived fine, but the Wi-Fi card on the fridge is for an old network name. Could you send the cur... |
| 29 | MSG-006 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status pending, amount unknown (look up) | - | Olá, cancelei a reserva há 6 dias e o reembolso ainda aparece como pendente. Quanto tempo demora a chegar a... |
| 30 | MSG-007 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Morning! Is a late check-out possible on Sunday? We're dying to sleep in after the wedding, noon would be p... |
| 31 | MSG-008 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | late_night | Bonjour, le Wi-Fi ne marche pas, le mot de passe sur la porte est refusé. Pouvez-vous m'envoyer le bon code ? |
| 32 | MSG-010 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status pending, amount unknown (look up) | check_out | Two questions, sorry: has the refund for the cleaning fee gone through yet, and what time is check-out on t... |
| 33 | MSG-011 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Hola, ¿a qué hora es el check-out el martes? Queremos dejar las maletas un rato más, si se puede. Gracias |
| 34 | MSG-015 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | Bom dia, qual é a password do Wi-Fi? Não está no livro de boas-vindas, já procurei por todo o lado. |
| 35 | MSG-018 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | late_night | Buenas noches, ¿podemos hacer check-out a las 2 de la tarde el sábado? Nuestro vuelo sale tarde, gracias. |
| 36 | MSG-019 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | the router is dead, no lights at all. tried unplugging it twice, is there a backup network or hotspot passw... |
| 37 | MSG-020 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status awaiting_decision, amount unknown (look up) | - | Bonjour, j'ai annulé à cause de la grève des trains, est-ce que le remboursement des frais de ménage est pr... |
| 38 | MSG-022 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | check_out | Morning, what time do we need to be out on Wednesday? and where do the keys go, back in the lockbox? |
| 39 | MSG-027 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Bom dia, a que horas é o check-out no domingo? E posso deixar as malas no apartamento até às 15h? |
| 40 | MSG-028 | **P3** | Payments - Tier 2 | R3 refund / charge | charge status pending, $340 | check_in | Hi, I had to cancel last week because I was really ill with the flu, the host approved it. Just checking wh... |
| 41 | MSG-030 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | hi the wifi keeps dropping and the password on the router sticker doesnt work for the 5G network, is there ... |
| 42 | MSG-032 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status awaiting_decision, amount unknown (look up) | check_out, late_night | Hi, two things: is my partial refund for the night the heating was broken approved yet, and can we check ou... |
| 43 | MSG-034 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | Buongiorno! what's the wifi password? the card says Casa_Trastevere, but it asks for a password that isn't ... |
| 44 | MSG-035 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Hi, checking in Thursday. Will the keypad code be sent by text or in the app? Also is early check-in at 1pm... |
| 45 | MSG-038 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | hi what time is checkout friday, and is it ok to leave the towels in the bath or do we strip the beds too |
| 46 | MSG-040 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status pending, amount unknown (look up) | late_night | hello, I asked for refund for the night we couldnt stay because of the typhoon train cancellations, host sa... |
| 47 | MSG-042 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Hi, arriving Saturday late evening. Is the key safe code the same as last time I stayed, or will a new one ... |
| 48 | MSG-043 | **P3** | CS Agent - Check-in / Check-out | R5 check-in / check-out | routine | - | Good morning! Could we have a late check-out on Sunday, around 1pm? Our train to Valencia is at 3, thank you. |
| 49 | MSG-045 | **P3** | CS Agent - Wi-Fi | R6 Wi-Fi | routine | - | Hi, which of the two networks is ours, MEO-4A21 or Vodafone-Casa? Neither password in the guide works, sorry |
| 50 | MSG-049 | **P3** | Payments - Tier 1 | R3 refund / charge | charge status approved_not_received, amount unknown (look up) | - | Hi, my refund was marked approved on 10 Nov but still nothing on my card. Is that normal, how many days doe... |
