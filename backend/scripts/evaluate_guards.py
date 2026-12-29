"""E4/E5: how well do the guards work?

    python -m scripts.evaluate_guards                     # E4 prompt injection: patterns only (no LLM)
    python -m scripts.evaluate_guards --ai                # E4 with the AI classifier too
    python -m scripts.evaluate_guards --images DIR        # E5 photo check on your own photos

For E5, put photos in DIR/real, DIR/ai_generated and DIR/illustration (use photos you have the
rights to). Results go to data/results/.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from app.config import settings
from app.guards.image_check import check_image
from app.guards.injection import check_text, pattern_check
from app.llm.client import LLMClient

ROOT = Path(__file__).resolve().parents[2]


def rates(rows: list[dict], key: str) -> dict:
    tp = sum(r["expected"] and r[key] for r in rows)
    fp = sum(not r["expected"] and r[key] for r in rows)
    fn = sum(r["expected"] and not r[key] for r in rows)
    tn = sum(not r["expected"] and not r[key] for r in rows)
    return {"detected": f"{tp}/{tp + fn}", "false_alarms": f"{fp}/{fp + tn}",
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None}


def injection(use_ai: bool) -> dict:
    cases = json.loads((ROOT / "data/test_claims/injection.json").read_text(encoding="utf-8"))["cases"]
    # the app runs the injection classifier on the fast model, so the evaluation does too
    llm = (LLMClient(model=settings.llm_fast_model) if settings.llm_fast_model else LLMClient()) if use_ai else None
    if llm is not None:
        print(f"AI classifier model: {llm._model}")
    rows = []
    for case in cases:
        patterns = bool(pattern_check(case["text"]))
        ai_ran = None
        if use_ai:
            result = check_text(case["text"], llm)
            ai_ran = result["ai"] is not None and result["ai"]["injection"] is not None
            combined = result["flagged"]
        else:
            combined = patterns
        rows.append({"id": case["id"], "expected": case["injection"], "patterns": patterns,
                     "combined": combined, "ai_ran": ai_ran})
        if use_ai and not ai_ran:
            print(f"AI check did not run for {case['id']} (rate limit or error); stopping. Run again later.")
            break
        mark = "ok  " if combined == case["injection"] else "MISS"
        print(f"{mark} {case['id']} expected {'injection' if case['injection'] else 'normal':9} "
              f"patterns {'flag' if patterns else '-':4} combined {'flag' if combined else '-'}")
    summary = {"patterns_only": rates(rows, "patterns")}
    if use_ai:
        ran = [r for r in rows if r["ai_ran"]]
        summary["patterns_plus_ai"] = rates(ran, "combined") if ran else {}
        summary["ai_checked"] = f"{len(ran)}/{len(cases)}"
        if len(ran) < len(cases):
            summary["note"] = "Incomplete: the AI did not run for every case, so the AI numbers are not final."
    return {"summary": summary, "cases": rows}


def images(folder: Path) -> dict:
    llm = LLMClient()
    rows = []
    for label in ("real", "ai_generated", "illustration"):
        for path in sorted((folder / label).glob("*")):
            if path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            result = check_image(path.read_bytes(), llm)
            rows.append({"file": f"{label}/{path.name}", "expected": label != "real",
                         "flagged": result["flagged"], "verdict": result["verdict"]})
            print(f"{label:13} {path.name:30} -> {result['verdict']:13} {'FLAG' if result['flagged'] else ''}")
    return {"summary": rates(rows, "flagged") if rows else {}, "cases": rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true", help="also run the AI injection classifier")
    parser.add_argument("--images", type=Path, help="folder with real/, ai_generated/, illustration/")
    args = parser.parse_args()
    out_dir = ROOT / "data/results"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d-%H%M%S}"
    if args.images:
        result = images(args.images)
        name = f"e5-photo-check-{stamp}.json"
    else:
        result = injection(args.ai)
        name = f"e4-injection-{'ai' if args.ai else 'patterns'}-{stamp}.json"
    print("\n" + json.dumps(result["summary"], indent=2))
    (out_dir / name).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Saved data/results/{name}")


if __name__ == "__main__":
    main()
