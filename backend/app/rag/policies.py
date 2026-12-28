"""Split policy documents into clauses, index them, and search them."""
import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import Float, bindparam, select
from sqlalchemy.orm import Session

from app.models import PolicyChunk, PolicyDocument
from app.models.types import Embedding
from app.rag.embeddings import Embedder, cosine

CLAUSE_HEADING = re.compile(r"^##\s+([A-Z]+-\d+(?:\.\d+)*)\s+(.+?)\s*$", re.MULTILINE)
CLAIM_TYPE_LINE = re.compile(r"^claim_type:\s*(\w+)\s*$", re.MULTILINE)


@dataclass
class Clause:
    clause_id: str
    title: str
    text: str


@dataclass
class SearchHit:
    clause_id: str
    title: str
    text: str
    document: str
    score: float


def split_into_clauses(content: str) -> list[Clause]:
    """One chunk per clause ('## M-2.1 Title'). Documents without clause headings are split by paragraph."""
    headings = list(CLAUSE_HEADING.finditer(content))
    if not headings:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", content) if len(p.strip()) > 40]
        return [Clause(f"P{i}", p[:60], p) for i, p in enumerate(paragraphs, start=1)]
    clauses = []
    for i, match in enumerate(headings):
        end = headings[i + 1].start() if i + 1 < len(headings) else len(content)
        body = content[match.end():end].strip()
        clauses.append(Clause(match.group(1), match.group(2), body))
    return clauses


def index_document(db: Session, embedder: Embedder, name: str, claim_type: str, content: str) -> PolicyDocument:
    """Add or replace a policy document and its clause vectors."""
    existing = db.scalar(select(PolicyDocument).where(PolicyDocument.name == name))
    if existing is not None:
        db.delete(existing)
        db.flush()
    clauses = split_into_clauses(content)
    if not clauses:
        raise ValueError("No clauses found in the document")
    vectors = embedder.embed([f"{c.title}. {c.text}" for c in clauses])
    document = PolicyDocument(name=name, claim_type=claim_type, content=content)
    document.chunks = [
        PolicyChunk(clause_id=c.clause_id, title=c.title, text=c.text,
                    embedding=v, embedding_model=embedder.name)
        for c, v in zip(clauses, vectors)
    ]
    db.add(document)
    db.flush()
    return document


def index_folder(db: Session, embedder: Embedder, folder: Path) -> list[PolicyDocument]:
    documents = []
    for path in sorted(folder.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        match = CLAIM_TYPE_LINE.search(content)
        claim_type = match.group(1) if match else "general"
        documents.append(index_document(db, embedder, path.stem, claim_type, content))
    return documents


def search(db: Session, embedder: Embedder, query: str, claim_type: str | None, k: int) -> list[SearchHit]:
    """Find the k clauses most similar to the query, within the policy for this claim type."""
    statement = (select(PolicyChunk, PolicyDocument)
                 .join(PolicyDocument)
                 .where(PolicyChunk.embedding_model == embedder.name))
    if claim_type:
        statement = statement.where(PolicyDocument.claim_type.in_([claim_type, "general"]))
    query_vector = embedder.embed([query])[0]

    if db.get_bind().dialect.name == "postgresql":
        # pgvector: let the database rank by cosine distance (<=>) and return only the top k.
        distance = PolicyChunk.embedding.op("<=>", return_type=Float)(
            bindparam("query_vector", query_vector, type_=Embedding))
        rows = db.execute(statement.add_columns(distance.label("distance")).order_by(distance).limit(k)).all()
        return [SearchHit(chunk.clause_id, chunk.title, chunk.text, doc.name, 1.0 - float(dist))
                for chunk, doc, dist in rows]

    rows = db.execute(statement).all()
    hits = [SearchHit(chunk.clause_id, chunk.title, chunk.text, doc.name, cosine(query_vector, chunk.embedding))
            for chunk, doc in rows]
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:k]
