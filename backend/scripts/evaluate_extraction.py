"""Experiment E1: how accurately does ClaimAssist extract claim details?

Run from the backend folder:  python -m scripts.evaluate_extraction
"""
import json
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

from app.llm.client import LLMClient
from app.services.extraction import ExtractionError, ExtractionService

DATA = Path(__file__).resolve().parents[2] / "data"
CASES_FILE = DATA / "test_claims" / "claims.json"
RESULTS_DIR = DATA / "results"
FIELDS = ["claim_type", "incident_date", "location", "damage_description",
          "third_party_involved", "injuries"]


def to_str(value):
    if value is None:
        return None
    return value.value if hasattr(value, "value") else str(value)


TEXT_FIELDS = {"location", "damage_description"}


def field_correct(field, expected, predicted) -> bool:
    """Text fields: any keyword matches. Other fields: exact value, or one of a list of accepted values
    (used where more than one answer is fair, e.g. a stolen bike can be an 'other' or a 'home' claim)."""
    if isinstance(expected, list):
        if field in TEXT_FIELDS:
            return predicted is not None and any(k in predicted.lower() for k in expected)
        return predicted in expected
    return expected == predicted


class RulesOnly:
    """Baseline: the rule-based reader used in demo mode, no LLM."""

    def extract_claim(self, text, today=None):
        from app.services.rules import extract_with_rules

        return extract_with_rules(text, today)


def main():
    import sys

    use_rules = "--rules" in sys.argv
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    service = RulesOnly() if use_rules else ExtractionService(LLMClient())
    correct = defaultdict(int)
    errors, failures = [], []

    for number, case in enumerate(cases, start=1):
        print(f"  [{number}/{len(cases)}] {case['id']} ...", flush=True)
        today = date.fromisoformat(case["reference_date"])
        try:
            claim = service.extract_claim(case["text"], today=today)
        except ExtractionError as error:
            failures.append({"id": case["id"], "error": str(error)})
            continue
        for field in FIELDS:
            expected = case["expected"][field]
            predicted = to_str(getattr(claim, field))
            if field_correct(field, expected, predicted):
                correct[field] += 1
            else:
                errors.append({"id": case["id"], "field": field,
                               "expected": expected, "predicted": predicted})

    total = len(cases)
    evaluated = total - len(failures)
    print(f"\nExperiment E1 - extraction accuracy on {evaluated} of {total} claims"
          f" ({'rule-based baseline' if use_rules else 'LLM'})\n")
    if evaluated == 0:
        print("  No claims could be evaluated.")
        return
    for field in FIELDS:
        print(f"  {field:<22} {correct[field] / evaluated:6.1%}")
    overall = sum(correct.values()) / (evaluated * len(FIELDS))
    print(f"\n  OVERALL FIELD ACCURACY {overall:6.1%}   (target: 85%)")
    print(f"  Failed extractions:    {len(failures)} (not counted in the accuracy)")
    for f in failures:
        print(f"    {f['id']}: {f['error'][:120]}")

    if errors:
        print("\nMistakes:")
        for e in errors:
            print(f"  {e['id']} {e['field']}: expected {e['expected']}, got {e['predicted']}")

    RESULTS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = RESULTS_DIR / f"e1-extraction-{'rules-' if use_rules else ''}{stamp}.json"
    out.write_text(json.dumps({"total": total, "evaluated": evaluated, "overall_accuracy": overall,
                               "per_field": {f: correct[f] / evaluated for f in FIELDS},
                               "errors": errors, "failures": failures}, indent=2))
    print(f"\nSaved results to {out}")


if __name__ == "__main__":
    main()
