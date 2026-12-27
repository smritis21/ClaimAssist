from fastapi import FastAPI

app = FastAPI(
    title="ClaimAssist API",
    description="AI-assisted claims intake. AI structures claims, humans decide.",
    version="0.1.0",
)

@app.get("/health")
def health_check():
    """Simple check that the API is running."""
    return {"status": "ok","service":"ClaimAssist-API"}
