"""Rule-based claim reader: the fallback when the AI is unavailable (demo mode), and a baseline for E1.

Simple keyword and pattern rules. It's much weaker than the LLM on free text, which is the point
of measuring it: it shows what the AI adds. It never invents a value it can't find.
"""
import re
from datetime import date, timedelta

from app.schemas.claim import ExtractedClaim

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
MONTH_ABBR = {m[:3]: i + 1 for i, m in enumerate(MONTHS)}
NOT_PLACES = {m.capitalize() for m in MONTHS} | {"Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                                                 "Saturday", "Sunday", "December", "I", "My", "The"}

TYPE_WORDS = {
    "motor": ["car", "van ", "bumper", "windscreen", "windshield", "headlight", "tail light", "bonnet", "parked",
              "driver", "vehicle", "wing mirror", "mirror", "boot", "grille", "tyre", "a4", "a12", "motorway"],
    "home": ["kitchen", "house", "flat", "apartment", "roof", "pipe", "burglar", "ceiling", "basement",
             "living room", "bedroom", "bathroom", "shed", "garden", "attic", "boiler", "washing machine", "home"],
    "travel": ["flight", "airline", "luggage", "suitcase", "hotel", "trip", "holiday", "abroad", "airport"],
}
KIND_WORDS = [
    ("lost_luggage", ["lost my suitcase", "lost my luggage", "luggage didn't arrive", "luggage did not arrive",
                      "suitcase didn't arrive", "delayed luggage", "lost luggage"]),
    ("cancellation", ["cancel"]),
    ("burglary", ["burglar", "broke into", "broken into", "forced the", "break-in"]),
    ("theft", ["stolen", "theft", "thief", "thieves", "took my", "robbed"]),
    ("fire", ["fire", "smoke", "burnt", "burned", "flames"]),
    ("storm", ["storm", "hail", "lightning", "wind"]),
    ("water", ["pipe", "leak", "water", "flood"]),
    ("glass", ["windscreen", "windshield", "window", "headlight", "tail light", "mirror"]),
    ("collision", ["hit", "crash", "reversed into", "collided", "drove into", "backed into", "bumped"]),
    ("medical", ["hospital", "doctor", "surgery", "broke my"]),
    ("vandalism", ["keyed", "vandal", "graffiti"]),
]
DAMAGE_WORDS = ["broken", "broke", "crack", "dent", "damag", "stolen", "ruined", "scratch", "burst", "smashed",
                "leak", "lost", "burn", "fire", "flood", "crushed", "bent", "cancel", "hurt", "injur"]
NO_INJURY = ["nobody was hurt", "no one was hurt", "nobody got hurt", "not hurt", "i'm fine", "i am fine",
             "not injured", "no injuries", "nobody was injured", "i'm okay", "i am okay", "i'm ok", "i wasn't hurt", "i was not hurt"]
INJURY = ["hurt", "injur", "bruise", "broke my arm", "broke my wrist", "broke my leg", "broken arm", "hospital",
          "pain", "bleeding", "surgery", "whiplash"]
THIRD_PARTY_YES = ["someone", "somebody", "another car", "another driver", "other driver", "hit my", "into my",
                   "thief", "thieves", "stolen", "burglar", "airline", "neighbour", "cyclist", " van ", "truck"]
THIRD_PARTY_NO = ["i hit", "i crashed", "i slid", "i reversed", "i dropped", "i slipped", "storm",
                  "hail", "lightning", "pipe", "my own fault"]


def _has(text: str, words: list[str]) -> bool:
    return any(w in text for w in words)


def _date(text: str, low: str, today: date) -> date | None:
    match = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + "|".join(m[:3] for m in MONTHS) + r")[a-z]*\.?(?:\s+(\d{4}))?",
                      low)
    found = None
    if match:
        day, month = int(match.group(1)), MONTH_ABBR[match.group(2)]
        year = int(match.group(3)) if match.group(3) else today.year
        try:
            found = date(year, month, day)
        except ValueError:
            found = None
        if found and found > today and not match.group(3):
            found = date(year - 1, month, day)
    elif _has(low, ["yesterday", "last night"]):
        found = today - timedelta(days=1)
    elif _has(low, ["today", "this morning", "this afternoon", "this evening", "tonight"]):
        found = today
    elif (days := re.search(r"\b(\d+|two|three|four|five)\s+days\s+ago", low)):
        number = {"two": 2, "three": 3, "four": 4, "five": 5}.get(days.group(1)) or int(days.group(1))
        found = today - timedelta(days=number)
    return found if found and found <= today else None


def _location(text: str) -> str | None:
    places = []
    for match in re.finditer(r"\b(?:on|in|at|near|outside)\s+((?:the\s+)?[A-Z][\w'-]+(?:\s+(?:[A-Z][\w'-]+|aan|den|de|van|der))*)",
                             text):
        place = match.group(1)
        place = re.sub(r"^the\s+", "", place)
        if place.split()[0] not in NOT_PLACES and place not in places:
            places.append(place)
    return ", ".join(places[:2])[:200] if places else None


def _damage(text: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?])\s+", text.strip()):
        if _has(sentence.lower(), DAMAGE_WORDS):
            return sentence.strip().rstrip(".")[:300]
    return None


def extract_with_rules(text: str, today: date | None = None) -> ExtractedClaim:
    today = today or date.today()
    low = f" {text.lower()} "
    claim_type = next((t for t, words in TYPE_WORDS.items() if _has(low, words)), None)
    if claim_type is None and _has(low, DAMAGE_WORDS):
        claim_type = "other"
    kind = next((k for k, words in KIND_WORDS if _has(low, words)), None)
    if _has(low, NO_INJURY):
        injuries = "no"
    elif _has(low, INJURY):
        injuries = "yes"
    else:
        injuries = "unknown"
    if _has(low, THIRD_PARTY_NO):
        third_party = "no"
    elif _has(low, THIRD_PARTY_YES):
        third_party = "yes"
    else:
        third_party = "unknown"
    report = re.search(r"report\s+(?:number|reference|no\.?|nr\.?)?\s*(?:is|was)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{4,})",
                       text, re.IGNORECASE)
    plate = re.search(r"\b([A-Z0-9]{1,3}-[A-Z0-9]{2,3}-[A-Z0-9]{1,3})\b", text)
    driver = re.search(r"(?:other driver|driver) (?:was|is|named) ([A-Z][a-z]+(?: [a-z]+)?(?: [A-Z][a-z]+)+)", text)
    other_party = ", ".join(p for p in [driver.group(1) if driver else None,
                                        f"plate {plate.group(1)}" if plate and (not report or plate.group(1) != report.group(1)) else None] if p)
    return ExtractedClaim(
        claim_type=claim_type,
        incident_date=_date(text, low, today),
        location=_location(text),
        damage_description=_damage(text),
        third_party_involved=third_party,
        injuries=injuries,
        incident_kind=kind,
        other_party=other_party or None,
        report_reference=report.group(1) if report else None,
    )
