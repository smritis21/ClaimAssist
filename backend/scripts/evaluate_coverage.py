"""E3: policy check quality, with the real LLM.

    python -m scripts.evaluate_coverage
    python -m scripts.evaluate_coverage --embedder fastembed

For each synthetic claim, runs retrieval + the AI check and measures:
- indication accuracy: likely_covered / possible_exclusion as a handler would expect
- key clause cited: the clause that decides the case is among the cited clauses
- retrieval recall: the key clause was among the retrieved clauses at all
- invented references removed: clause ids the AI made up (dropped by the verifier)
- unverified quotes: quotes the verifier could not find in the clause text
Results go to data/results/e3-coverage-<embedder>-<time>.json.
"""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.db import Base
from app.llm.client import LLMClient
from app.rag.embeddings import FastEmbedEmbedder, HashingEmbedder
from app.rag.policies import index_folder
from app.schemas.claim import ExtractedClaim
from app.services.coverage import CoverageService
import app.models  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedder", default=settings.embedder, choices=["hashing", "fastembed"])
    parser.add_argument("--cases", help="comma-separated case ids to run, e.g. V13,V14 (default: all)")
    args = parser.parse_args()
    embedder = FastEmbedEmbedder(settings.fastembed_model) if args.embedder == "fastembed" else HashingEmbedder()

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    index_folder(db, embedder, settings.policies_dir)
    service = CoverageService(LLMClient(), embedder)

    data = json.loads((ROOT / "data/test_claims/coverage.json").read_text(encoding="utf-8"))
    cases = data["cases"]
    if args.cases:
        wanted = {c.strip().upper() for c in args.cases.split(",")}
        cases = [c for c in cases if c["id"].upper() in wanted]
    rows = []
    for n, case in enumerate(cases, start=1):
        claim = ExtractedClaim.model_validate(case["claim"])
        start = time.perf_counter()
        result = service.assess(db, claim, case["text"])
        seconds = time.perf_counter() - start
        if result["explanation"].startswith("The AI check failed"):
            remaining = [c["id"] for c in cases[n - 1:]]
            print(f"[{n}/{len(cases)}] AI did not answer for {case['id']} (rate limit or error). Stopping here.")
            print(f"Run the rest later with: python -m scripts.evaluate_coverage --cases {','.join(remaining)}")
            break
        cited = [c["clause_id"] for c in result["clauses"]]
        retrieved = [r["clause_id"] for r in result["retrieved"]]
        row = {
            "id": case["id"],
            "expected": case["expected_indication"],
            "got": result["indication"],
            "indication_ok": result["indication"] == case["expected_indication"],
            "key_retrieved": any(c in retrieved for c in case["must_cite"]),
            "key_cited": any(c in cited for c in case["must_cite"]),
            "cited": cited,
            "dropped": result.get("dropped", 0),
            "unverified_quotes": sum(1 for c in result["clauses"] if not c["quote"]),
            "explanation": result["explanation"],
            "seconds": round(seconds, 2),
        }
        rows.append(row)
        mark = "ok  " if row["indication_ok"] and row["key_cited"] else "MISS"
        print(f"[{n}/{len(cases)}] {mark} {case['id']} expected {row['expected']:18} got {row['got']:18} "
              f"cited {', '.join(cited) or '-'}")

    total = len(rows)
    if not total:
        print("No cases were answered by the AI, so there is nothing to report.")
        return
    clauses = sum(len(r["cited"]) for r in rows) or 1
    summary = {
        "embedder": embedder.name, "model": settings.llm_model, "cases": total, "of_cases": len(cases),
        "indication_accuracy": round(sum(r["indication_ok"] for r in rows) / total, 3),
        "key_clause_cited": round(sum(r["key_cited"] for r in rows) / total, 3),
        "key_clause_retrieved": round(sum(r["key_retrieved"] for r in rows) / total, 3),
        "invented_references_removed": sum(r["dropped"] for r in rows),
        "unverified_quote_rate": round(sum(r["unverified_quotes"] for r in rows) / clauses, 3),
        "median_seconds": sorted(r["seconds"] for r in rows)[total // 2],
    }
    print("\n" + "\n".join(f"{k:28} {v}" for k, v in summary.items()))
    out = ROOT / "data/results" / f"e3-coverage-{args.embedder}-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "cases": rows}, indent=2), encoding="utf-8")
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
