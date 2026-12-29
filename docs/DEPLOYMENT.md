# Deployment

ClaimAssist runs anywhere Docker runs. Two ways are set up.

## Locally with Docker Compose

```bash
docker compose up --build
```

- App: http://localhost:8080
- API docs: http://localhost:8000/docs
- Database: PostgreSQL 16 with pgvector, in a Docker volume

`backend/.env` must contain `GROQ_API_KEY` and `LLM_MODEL`. The compose file sets `DATABASE_URL` itself.

## On Render (free tier)

The live demo runs at https://claimassist-web.onrender.com, with the API at https://claimassist-api-mics.onrender.com. If Render gives a service a different address than the one you entered (it adds a suffix when a name is taken), update `VITE_API_URL` or `CORS_ORIGINS` and redeploy: the website reads `VITE_API_URL` only when it is built.

`render.yaml` describes three parts: a PostgreSQL database, the API (built from `backend/Dockerfile`) and the frontend as a static site.

1. In Render, choose **New > Blueprint** and select this repository.
2. Fill in the values Render asks for:
   - `GROQ_API_KEY` for the API (the models are already filled in)
   - `CORS_ORIGINS`: the frontend's URL, for example `https://claimassist-web.onrender.com`
   - `VITE_API_URL`: the API's URL, for example `https://claimassist-api.onrender.com`
3. Render creates the database. The API enables pgvector and indexes the demo policies on first start.

Groq's free tier allows about 100 requests a day per model. When that runs out, demo mode keeps the site working: claims are read by simple rules and clearly marked *Demo mode*, and the other AI steps fall back to their non-AI versions.

Limits of the free tier, which are fine for a demo:
- The API sleeps after 15 minutes without traffic, so the first request after that takes about a minute.
- Uploaded photos are stored on the container's disk and are lost when it restarts. A production setup would store them in object storage such as S3 or Azure Blob Storage.
- Free databases expire after 30 days.

## Configuration

| Setting | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY`, `LLM_MODEL` | (required) | The LLM used for extraction, follow-up questions, summaries and the policy check |
| `DATABASE_URL` | `sqlite:///./claimassist.db` | SQLite for development, PostgreSQL + pgvector in Docker and production |
| `JWT_SECRET_KEY` | development value | Signs sign-in tokens. Set a long random value outside local development |
| `EMBEDDER` | `hashing` | `hashing` (word matching, no downloads) or `fastembed` (semantic model, install `requirements-semantic.txt`) |
| `DEMO_FALLBACK` | `false` (`true` on Render) | If the AI is unavailable (no key, rate limit), read claims with simple rules instead of failing, and label those claims "Demo mode" |
| `LLM_FAST_MODEL` | empty | Optional second model for light tasks (injection check, follow-up questions, summaries), so they don't use up `LLM_MODEL`'s daily limit |
| `VISION_MODEL` | `qwen/qwen3.8-27b` | Groq vision model for the photo check |
| `CHECK_PHOTOS_WITH_AI`, `CHECK_TEXT_WITH_AI` | `true` | Turn the AI parts of the guards off (the metadata and pattern checks always run) |
| `CORS_ORIGINS` | empty | Frontend origins allowed to call the API from another domain |
| `AUTO_INDEX_POLICIES` | `true` | Index `data/policies` on first start |
| `UPLOAD_DIR`, `MAX_PHOTO_BYTES` | `backend/uploads`, 5 MB | Where photos are stored and how large they can be |
