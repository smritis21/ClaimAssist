from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.auth import router as auth_router
from app.api.claims import router as claims_router
from app.db import SessionLocal, init_db
from app.seed import ensure_demo_users


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        ensure_demo_users(db)
    yield


app = FastAPI(
    title="ClaimAssist API",
    description="AI-assisted claims intake. AI structures claims, humans decide.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(claims_router)


@app.get("/health")
def health_check():
    """Simple check that the API is running."""
    return {"status": "ok", "service": "claimassist-api"}
