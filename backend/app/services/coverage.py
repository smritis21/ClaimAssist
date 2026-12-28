"""US-07 / US-09: check a claim against the policy with retrieval-augmented generation (RAG).

1. Retrieve: find the policy clauses most similar to the claim (only in the policy for its claim type).
2. Generate: the LLM says which clauses cover, exclude or set conditions, quoting them.
3. Verify: code drops clause ids that were not retrieved and quotes that are not in the clause text,
   so the handler only sees grounded explanations. The handler makes the decision.
"""
import re

from sqlalchemy.orm import Session

from app.config import settings
from app.llm.client import LLMClient, LLMError
from app.rag.embeddings import Embedder
from app.rag.policies import SearchHit, search
from app.schemas.claim import ExtractedClaim
from app.guards.injection import wrap_untrusted
from app.services.prompts import COVERAGE_SYSTEM_PROMPT

INDICATIONS = {"likely_covered", "possible_exclusion", "unclear"}
EFFECTS = {"covers", "excludes", "condition"}
DISCLAIMER = "AI suggestion based on the policy text. The claims handler decides."


def _squash(text: str) -> str:
    return re.sub(r"[^a-z0-9€]+", " ", text.lower()).strip()


def build_query(claim: ExtractedClaim, original_text: str, answers_text: str | None) -> str:
    parts = [original_text, answers_text or "", claim.damage_description or ""]
    if claim.third_party_involved.value == "yes":
        parts.append("another party caused the damage")
    if claim.injuries.value == "yes":
        parts.append("people were injured")
    return " ".join(p for p in parts if p)


class CoverageService:
    def __init__(self, llm: LLMClient, embedder: Embedder, top_k: int | None = None):
        self.llm = llm
        self.embedder = embedder
        self.top_k = top_k or settings.retrieval_top_k

    def assess(self, db: Session, claim: ExtractedClaim, original_text: str,
               answers_text: str | None = None) -> dict:
        claim_type = claim.claim_type.value if claim.claim_type else None
        hits = search(db, self.embedder, build_query(claim, original_text, answers_text), claim_type, self.top_k)
        base = {
            "retrieved": [{"clause_id": h.clause_id, "title": h.title, "document": h.document,
                           "score": round(h.score, 3)} for h in hits],
            "embedding_model": self.embedder.name,
            "disclaimer": DISCLAIMER,
        }
        if not hits:
            return {**base, "indication": "unclear", "clauses": [], "dropped": 0,
                    "explanation": "No policy clauses are indexed for this claim type, so no check was done."}

        clause_list = "\n\n".join(f"[{h.clause_id}] {h.title}\n{h.text}" for h in hits)
        facts = claim.model_dump(mode="json")
        customer_words = wrap_untrusted(f"{original_text} {answers_text or ''}".strip(), "customer_text")
        user_prompt = f"Claim facts: {facts}\nCustomer's words:\n{customer_words}\n\nPolicy clauses:\n{clause_list}"
        try:
            data = self.llm.complete_json(COVERAGE_SYSTEM_PROMPT, user_prompt)
        except LLMError:
            return {**base, "indication": "unclear", "dropped": 0,
                    "explanation": "The AI check failed. The most relevant clauses are listed for manual review.",
                    "clauses": [{"clause_id": h.clause_id, "title": h.title, "effect": "unknown", "quote": None}
                                for h in hits]}
        return {**base, **self._verify(data, hits)}

    @staticmethod
    def _verify(data: dict, hits: list[SearchHit]) -> dict:
        """Keep only what is grounded in the retrieved clauses."""
        by_id = {h.clause_id: h for h in hits}
        clauses, dropped = [], 0
        for item in data.get("clauses") or []:
            if not isinstance(item, dict):
                dropped += 1
                continue
            hit = by_id.get(str(item.get("clause_id", "")).strip())
            effect = item.get("effect")
            if hit is None or effect not in EFFECTS:
                dropped += 1  # an invented clause id, or a nonsense effect
                continue
            quote = str(item.get("quote") or "").strip().strip('"')
            if quote and _squash(quote) not in _squash(hit.text):
                quote = None  # the quote is not in the clause text, so don't show it
            clauses.append({"clause_id": hit.clause_id, "title": hit.title, "effect": effect, "quote": quote or None})
        indication = data.get("indication")
        if indication not in INDICATIONS:
            indication = "unclear"
        if indication == "possible_exclusion" and not any(c["effect"] == "excludes" for c in clauses):
            indication = "unclear"  # an exclusion claim must point to an exclusion clause
        explanation = str(data.get("explanation") or "").strip()[:600]
        return {"indication": indication, "explanation": explanation, "clauses": clauses, "dropped": dropped}
