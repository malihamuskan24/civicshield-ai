# CivicShield AI

Civic issue reporting and public transparency platform using React, FastAPI,
PostgreSQL/pgvector, Ollama, and multilingual embeddings.

## Stack

- Frontend: React, Vite, Tailwind CSS, Leaflet
- Backend: Python, FastAPI, SQLAlchemy
- Database: PostgreSQL 16 + pgvector
- Vision AI: Ollama-configured Qwen3-VL
- Embeddings: `intfloat/multilingual-e5-small`

## Local setup

### 1. PostgreSQL

From the repository root:

```powershell
Copy-Item .env.example .env
docker compose up -d
```

The included Compose file exposes PostgreSQL on port `5433`.

### 2. Backend

```powershell
cd backend
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m app.db.seed
python -m uvicorn app.main:app --reload --port 8000
```

Create a strong local JWT secret in `backend/.env`. Do not use production or
demo credentials for a public deployment.

Health: `http://localhost:8000/api/v1/health`

API documentation: `http://localhost:8000/docs`

### 3. Database migrations

Run from `backend/`:

```powershell
python -m alembic -c alembic.ini upgrade head
python -m alembic -c alembic.ini current
```

For an existing verified database, stamp the baseline rather than recreating
tables:

```powershell
python -m alembic -c alembic.ini stamp 20261218_2200
```

See [MIGRATIONS.md](backend/MIGRATIONS.md). Do not downgrade an existing
database unless the data-loss implications are explicitly accepted.

### 4. Ollama and vision AI

Install Ollama for Windows:

```powershell
irm https://ollama.com/install.ps1 | iex
ollama --version
ollama serve
```

The project currently defaults to `qwen3-vl`. Download it only after verifying
the exact model tag available for the installed Ollama version:

```powershell
ollama pull qwen3-vl
ollama list
```

On constrained AMD integrated-GPU hardware, local GPU acceleration is not
guaranteed and smaller/local CPU fallback may be slow. Cloud models require
Ollama account/credits and must be configured explicitly; the application is
configured for the local Ollama API by default.

### 5. Frontend

```powershell
cd frontend
npm install
npm run dev
npm test
npm run build
```

Open `http://localhost:5173`.

## Tests

Backend:

```powershell
cd backend
python -m pytest -q
```

Frontend:

```powershell
cd frontend
npm test
npm run build
```

## Environment

Copy [backend/.env.example](backend/.env.example) to `backend/.env` and
configure database, JWT, CORS, upload, Ollama, and duplicate settings. Never
commit real secrets.

Production must set `ENVIRONMENT=production` and a strong unique
`JWT_SECRET_KEY`. Development defaults must not be used on public deployments.

## Deployment considerations

- Terminate HTTPS at a trusted reverse proxy/load balancer.
- Restrict CORS origins to deployed frontend origins.
- Run migrations explicitly; do not rely on seed/startup as a migration system.
- Use managed secret storage.
- Persist uploads outside ephemeral containers or use object storage.
- Restrict/monitor public report and login endpoints.
- Review privacy, retention, and reporter-contact handling.
