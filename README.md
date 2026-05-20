# WooCommerce Webhook Sync Service

Real-time product sync between WordPress / WooCommerce stores and a MongoDB catalog. Connect a store once and every product create, update, or delete in WooCommerce shows up in your database within seconds. 

Well, this is not a complete end-to-end project, but I tried to cover the basic operations via a simple GUI. Hope it serves your purpose.


![screenshot placeholder](docs/screenshot.jpeg)

## What's in the box

- **Backend** — FastAPI service that registers WooCommerce webhooks, verifies signatures, and upserts products into MongoDB.
- **Frontend** — small React admin UI to connect stores and watch products sync in real time.

## Quick start

You'll need Python 3.12+, [uv](https://docs.astral.sh/uv/), Node 18+, and a MongoDB instance.

```bash
# 1. Backend
uv sync
cp .env.example .env          # fill in MONGODB_URI, ENCRYPTION_KEY, PUBLIC_BASE_URL
uv run python -m app.scripts.create_indexes
uv run uvicorn app.main:app --reload

# 2. Frontend (in a second terminal)
cd frontend
cp .env.example .env
npm install
npm run dev                   # http://localhost:5173
```

Generate a Fernet key for `ENCRYPTION_KEY` with:

```bash
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

For local development, expose the backend with ngrok and point `PUBLIC_BASE_URL` at the public URL so WooCommerce can reach your webhooks:

```bash
ngrok http 8000
```

Then open <http://localhost:5173> and connect a store.

## Tests

```bash
uv run pytest -q
```

