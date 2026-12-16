# CivicShield AI

AI-powered civic issue reporting and public transparency platform built for a 3-member hackathon team.

## Stack
- **Frontend**: React (Vite) + Tailwind CSS + Leaflet (OpenStreetMap)
- **Backend**: Python + FastAPI + SQLAlchemy
- **Database**: PostgreSQL + `pgvector`
- **AI**: Qwen3-VL via Ollama + Multilingual E5 (`intfloat/multilingual-e5-small`)

## Quick Start (Milestone 1 Foundation)

### 1. Start PostgreSQL (`pgvector`)
```bash
cp .env.example .env
docker compose up -d
```

### 2. Backend Setup
```bash
cd backend
cp .env.example .env
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```
Health check: http://localhost:8000/api/v1/health  
API Docs: http://localhost:8000/docs

### 3. AI Smoke Tests (Member B)
```bash
# Ensure Ollama is running with qwen3-vl pulled: ollama pull qwen3-vl
python backend/scripts/test_ollama.py path/to/sample.jpg
python backend/scripts/test_e5.py
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173
