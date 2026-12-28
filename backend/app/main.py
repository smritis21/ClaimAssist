from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.admin import router as admin_router
from app.api.claims import router as claims_router
from app.api.handler import router as handler_router
from app.config import settings
from app.db import SessionLocal, init_db
from app.seed import ensure_demo_users, ensure_policies


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        ensure_demo_users(db)
        ensure_policies(db)
    yield


app = FastAPI(
    title="ClaimAssist API",
    description="AI-assisted claims intake. AI structures claims, humans decide.",
    version="0.1.0",
    lifespan=lifespan,
)

if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.include_router(auth_router)
app.include_router(claims_router)
app.include_router(handler_router)
app.include_router(admin_router)


@app.get("/health")
def health_check():
    """Simple check that the API is running."""
    return {"status": "ok", "service": "claimassist-api"}
