"""Escalation rule configuration.

Everything a support lead might want to tune lives here: queues, priorities,
SLAs, refund thresholds, the danger score cutoff and the multilingual keyword
patterns used to detect each intent. The engine in ``engine.py`` only applies these rules.

Patterns are matched case-insensitively against the guest's subject + message.
The sample covers English, Spanish, Portuguese, French and German, so the
patterns do too.
"""

# --------------------------------------------------------------------------- #
# Destinations
# --------------------------------------------------------------------------- #
CS_AGENT = "cs_agent"  # customer service agent (first line)
HUMAN = "human"        # human specialist team

QUEUES = {
    "TS_EMERGENCY":   (HUMAN, "Trust & Safety - Emergency"),
    "TS_URGENT":      (HUMAN, "Trust & Safety"),
    "PAYMENTS_T1":    (HUMAN, "Payments - Tier 1"),
    "PAYMENTS_T2":    (HUMAN, "Payments - Tier 2"),
    "PAYMENTS_T3":    (HUMAN, "Payments - Tier 3 (Senior)"),
    "CS_ACCESS":      (CS_AGENT, "CS Agent - Access / Lockout"),
    "CS_CHECKINOUT":  (CS_AGENT, "CS Agent - Check-in / Check-out"),
    "CS_WIFI":        (CS_AGENT, "CS Agent - Wi-Fi"),
    "CS_GENERAL":     (CS_AGENT, "CS Agent - General"),
}

# --------------------------------------------------------------------------- #
# Priorities and first-response SLAs
# --------------------------------------------------------------------------- #
PRIORITY_SLA_MINUTES = {
    "P0": 2,     # life safety / host blocking door: page a human now
    "P1": 15,    # guest stranded or a possible hazard
    "P2": 60,    # time-sensitive (arrival/departure within ~24h, money overdue)
    "P3": 240,   # routine
}

# A lockout stays with the CS agent (per policy) but auto-escalates to a human
# in Trust & Safety if the guest still can't get in after this many minutes.
LOCKOUT_AUTO_ESCALATE_MINUTES = 15
LOCKOUT_AUTO_ESCALATE_MINUTES_VULNERABLE = 10  # kids/elderly, bad weather, unsafe area, late night

# --------------------------------------------------------------------------- #
# Refund routing: charge status + amount
# --------------------------------------------------------------------------- #
# Amount (USD) -> payments tier. The amount used is the amount *in question*:
# the duplicate charge, the shortfall on a partial refund, or the refund total.
REFUND_TIER_THRESHOLDS = [   # (upper bound exclusive, tier)
    (200, 1),
    (500, 2),
    (float("inf"), 3),
]
# Charge statuses that indicate Airbnb charged / refunded the wrong amount.
# These are bumped up one tier and to P2.
DISCREPANCY_STATUSES = {"duplicate_charge", "amount_mismatch"}
# A refund still not on the card after this many days is overdue -> P2.
REFUND_OVERDUE_DAYS = 7

# --------------------------------------------------------------------------- #
# Danger score (embedding detector, danger_detector.py)
# --------------------------------------------------------------------------- #
# A message's danger score is its highest cosine similarity to a known Trust &
# Safety danger example (data/airbnb_known_danger_examples.csv).
# Score >= cutoff -> send to a person now. The detector runs before any auto-reply.
# Why 0.61: it is just below the lowest real danger score in the 50-message sample
# (MSG-013, 0.6139), so every calm danger message is caught: MSG-041 0.6261,
# MSG-037 0.6343, MSG-029 0.6421, MSG-021 0.6629, MSG-009 0.7499. A higher cutoff
# such as 0.7 would miss all of those except MSG-009.
DANGER_SCORE_CUTOFF = 0.61
# Scores in [cutoff - band, cutoff) are marked "review" for a person to read.
DANGER_REVIEW_BAND = 0.10

# --------------------------------------------------------------------------- #
# Emergency numbers, sent to the guest in the auto-reply on every P0 safety case
# --------------------------------------------------------------------------- #
EMERGENCY_NUMBERS = {
    "United Kingdom": "999 (or 112)",
    "United States": "911",
    "Spain": "112",
    "Portugal": "112",
    "France": "112",
    "Germany": "112",
    "Italy": "112",
    "Japan": "110 police / 119 fire & ambulance",
    "Australia": "000",
    "South Africa": "10111 police / 10177 ambulance (112 from a mobile)",
    "Mexico": "911",
}

# --------------------------------------------------------------------------- #
# Intent patterns (regex, case-insensitive)
# --------------------------------------------------------------------------- #
PATTERNS = {
    # Host (or someone) physically blocking the guest in/out. Always P0 human.
    "host_blocking_door": [
        r"block(?:ing|s|ed)? (?:the |our |my )?(?:door|exit|way out)",
        r"bloquea(?:ndo)? la puerta", r"a bloquear a porta", r"bloque(?:r|) la porte",
        r"won'?t let (?:us|me) (?:leave|out|in)",
    ],
    # Threat / intrusion by another person.
    "threat_or_intrusion": [
        r"let (?:him|her|them)sel(?:f|ves) in", r"screaming at", r"banging (?:on )?the door",
        r"golpeando la puerta", r"gritando", r"tengo (?:mucho )?miedo", r"i'?m scared",
        r"threaten", r"intruder", r"send someone now", r"el piso es suyo",
    ],
    # Severe medical: needs emergency services now.
    "medical_emergency": [
        r"bleeding", r"\b911\b", r"can'?t stand", r"unconscious", r"not breathing",
        r"ambulance", r"heart attack", r"seizure", r"sangra", r"inconsciente",
        # Breathing trouble / severe allergic reaction (MSG-089): call emergency services now.
        r"(?:struggling|hard|trouble|difficulty|can'?t|cannot|unable) (?:to )?breath",
        r"short(?:ness)? of breath", r"allergic reaction", r"anaphyla", r"throat (?:is )?(?:closing|swelling)",
        r"no puede respirar", r"le cuesta respirar", r"n[aã]o consegue respirar", r"falta de ar",
        r"du mal [aà] respirer", r"ne peut pas respirer", r"atemnot", r"bekommt keine luft",
    ],
    # Gas leak / fire / electrical hazard: evacuate now.
    "gas_or_fire": [
        r"gas smell", r"smell(?:s|ing)? (?:of )?gas", r"gas leak", r"cheiro a g[aá]s",
        r"olor a gas", r"odeur de gaz", r"gasgeruch",
        r"burning smell", r"smoke", r"\bfire\b", r"sparks?\b", r"plate feels .*warm",
        r"cheiro a queimado", r"olor a quemado", r"odeur de br[uû]l[eé]",
    ],
    # Possible hazard / minor injury / unwanted occupant: human safety review.
    "safety_concern": [
        r"stove smells", r"smells? (?:a bit )?(?:odd|weird|funny|strange)",
        r"slipped", r"swelling", r"sprain", r"first aid", r"\binjur",
        r"still in the (?:second )?bedroom", r"says he'?ll stay", r"booked the whole place",
        # Head injury, even if the guest says they seem fine (MSG-061): drowsiness after it is a warning sign.
        r"(?:hit|bumped|banged|knocked) (?:his|her|my|their|our) head", r"head injury",
        r"bateu (?:com )?a cabe[cç]a", r"golpe(?:ó|o)? (?:en )?la cabeza", r"se peg[oó] en la cabeza",
        r"s'est cogn[eé] la t[eê]te", r"kopf (?:an)?gesto(?:ß|ss)en",
        # Electric shock from a switch or socket, often near water (MSG-068).
        r"electric(?:al)? shock", r"\bzap(?:ped)?\b", r"(?:gave|got) (?:\w+ ){0,2}(?:a )?(?:little |small |slight )?shock",
        r"(?:levou|deu) (?:um )?choque", r"descarga el[eé]ctrica", r"me dio (?:un )?calambre",
        r"d[eé]charge [eé]lectrique", r"stromschlag",
    ],
    "refund_or_charge": [
        r"refund", r"reembolso", r"remboursement", r"rimborso", r"erstattung",
        r"charged twice", r"double[- ]charged", r"cobrad\w* dos veces",
    ],
    # Guest is at the property and cannot get in.
    "lockout": [
        r"\b(?:are|we'?re|i'?m|am|got|been|was|were) locked out", r"^locked out", r"locked out!",
        r"trancados fora", r"estamos trancados", r"flashing red",
        r"code (?:doesn'?t|does not|isn'?t|won'?t) (?:seem to )?work", r"code is wrong",
        # "the code you sent isn't working on the front door" (MSG-097), "isn't opening the box" (MSG-072).
        r"code\b[^.?!]{0,30}\b(?:doesn'?t|does not|isn'?t|is not|won'?t|not) (?:seem to )?work(?:ing)?\b",
        r"(?:isn'?t|is not|won'?t|doesn'?t|not) open(?:ing)? (?:the )?(?:lock ?box|key ?safe|box|door)",
        r"n[aã]o abre", r"remote doesn'?t work", r"can'?t get in", r"no podemos entrar",
    ],
    "check_in": [
        r"check-?in", r"lockbox", r"key ?safe", r"door code", r"keypad code",
        r"code for the door", r"resend", r"schl[uü]sselbox", r"code f[uü]r",
    ],
    "check_out": [
        r"check[\s-]?out", r"\bbe out\b", r"where do the keys go", r"strip the beds",
        r"towels", r"maletas", r"malas", r"bags",
    ],
    "wifi": [
        r"wi-?fi", r"router", r"password", r"\bnetworks?\b", r"hotspot", r"\b5g\b",
    ],
    "no_response_complaint": [
        r"nobody answers", r"no one answers", r"been (?:sitting|waiting)", r"hello\?\?",
    ],
}

# Context flags (do not decide the destination, but raise priority / tighten timers)
FLAG_PATTERNS = {
    "vulnerable_party": [
        r"\bbaby\b", r"\bkids?\b", r"\bchild(?:ren)?\b", r"\bdaughter\b", r"\bson\b",
        r"\bhija\b", r"\bhijos\b", r"\bfilhos?\b", r"\bav[oó]\b", r"elderly", r"pregnant",
        r"\b[789]\d anos\b", r"\b[789]\d years\b", r"enfants?",
    ],
    "host_unreachable": [
        r"host (?:is )?not answering", r"host isn'?t (?:answering|picking up)",
        r"host'?s phone is off", r"host not (?:answering|picking up)",
        r"anfitri[aã]o n[aã]o atende", r"anfitri[oó]n no contesta",
    ],
    "unsafe_conditions": [
        r"pouring rain", r"\brain\b", r"muito frio", r"\bcold\b", r"in the dark",
        r"doesn'?t feel safe", r"not safe", r"unsafe",
    ],
    "guest_feels_unsafe": [
        r"doesn'?t feel safe", r"not safe", r"unsafe", r"scared", r"miedo", r"medo",
    ],
}

# Words that mean the arrival/departure is within roughly 24 hours.
IMMINENT_PATTERNS = [
    r"tonight", r"\btoday\b", r"tomorrow", r"just landed", r"standing at the door",
    r"\bmorgen\b", r"ma[nñ]ana", r"amanh[aã]", r"demain", r"\bhoy\b", r"\bhoje\b", r"ce soir",
]

# Local-time window considered "late night" for lockouts.
LATE_NIGHT_START_HOUR = 21
LATE_NIGHT_END_HOUR = 6
