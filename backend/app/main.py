from contextlib import asynccontextmanager

import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import get_db, init_db
from app.models import Department

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    # Note: DB init can also be run explicitly via `python -m app.db.seed`.
    # We keep startup resilient if PostgreSQL isn't up yet during local frontend-only tests.
    try:
        init_db()
    except Exception as exc:  # noqa: BLE001
        print(f"[startup] Skipping DB auto-init (PostgreSQL unreachable): {exc}")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

settings.upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(settings.upload_path)), name="uploads")

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["system"])
async def health_check(db: Session = Depends(get_db)):
    """Check API, PostgreSQL, and Ollama connectivity."""
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "unreachable"

    ollama_status = "unreachable"
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.get(f"{settings.OLLAMA_BASE_URL}/api/tags")
            if resp.status_code == 200:
                ollama_status = "ok"
    except Exception:  # noqa: BLE001
        ollama_status = "unreachable"

    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "db": db_status,
        "ollama": ollama_status,
    }


@app.get(f"{settings.API_V1_PREFIX}/departments", tags=["departments"])
def list_departments(db: Session = Depends(get_db)):
    """Return all civic departments for public display and admin assignment."""
    departments = db.scalars(select(Department).order_by(Department.id.asc())).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "slug": d.slug,
            "description": d.description,
        }
        for d in departments
    ]
