"""E2: retrieval quality. Does the search put a correct clause in the top k?

    python -m scripts.evaluate_retrieval                 # uses EMBEDDER from .env
    python -m scripts.evaluate_retrieval --embedder fastembed

No LLM calls. Results go to data/results/e2-retrieval-<embedder>-<time>.json.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.db import Base
from app.rag.embeddings import FastEmbedEmbedder, HashingEmbedder
from app.rag.policies import index_folder, search
import app.models  # noqa: F401

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedder", default=settings.embedder, choices=["hashing", "fastembed"])
    parser.add_argument("--k", type=int, default=3)
    args = parser.parse_args()
    embedder = FastEmbedEmbedder(settings.fastembed_model) if args.embedder == "fastembed" else HashingEmbedder()

    # A separate in-memory database, so the evaluation never touches your real data.
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    index_folder(db, embedder, settings.policies_dir)

    cases = json.loads((ROOT / "data/test_claims/retrieval.json").read_text(encoding="utf-8"))["cases"]
    rows, hits_at_1, hits_at_k, reciprocal_ranks = [], 0, 0, []
    for case in cases:
        found = [h.clause_id for h in search(db, embedder, case["text"], case["claim_type"], k=10)]
        rank = next((i + 1 for i, c in enumerate(found) if c in case["expected"]), None)
        hits_at_1 += rank == 1
        hits_at_k += rank is not None and rank <= args.k
        reciprocal_ranks.append(1 / rank if rank else 0.0)
        rows.append({"id": case["id"], "expected": case["expected"], "top": found[: args.k], "rank": rank})
        mark = "ok  " if rank and rank <= args.k else "MISS"
        print(f"{mark} {case['id']} expected {'/'.join(case['expected']):12} got {', '.join(found[:args.k])}")

    n = len(cases)
    summary = {"embedder": embedder.name, "cases": n, "k": args.k,
               "hit_at_1": round(hits_at_1 / n, 3), f"hit_at_{args.k}": round(hits_at_k / n, 3),
               "mrr": round(sum(reciprocal_ranks) / n, 3)}
    print(f"\n{embedder.name}: hit@1 {summary['hit_at_1']:.0%}, hit@{args.k} {summary[f'hit_at_{args.k}']:.0%}, "
          f"MRR {summary['mrr']:.2f} on {n} cases")
    out = ROOT / "data/results" / f"e2-retrieval-{args.embedder}-{datetime.now():%Y%m%d-%H%M%S}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "cases": rows}, indent=2), encoding="utf-8")
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
