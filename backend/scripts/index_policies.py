"""Index (or re-index) every policy in data/policies.

    python -m scripts.index_policies
"""
from app.config import settings
from app.db import SessionLocal, init_db
from app.rag.embeddings import get_embedder
from app.rag.policies import index_folder


def main():
    init_db()
    embedder = get_embedder()
    with SessionLocal() as db:
        documents = index_folder(db, embedder, settings.policies_dir)
        db.commit()
        for doc in documents:
            print(f"{doc.name:10} {doc.claim_type:8} {len(doc.chunks)} clauses: "
                  + ", ".join(c.clause_id for c in doc.chunks))
    print(f"Indexed with {embedder.name}")


if __name__ == "__main__":
    main()
