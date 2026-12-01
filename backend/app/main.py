"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import inspect, text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import Lead
from app.routers.leads import _ingest_csv_text, router as leads_router
from pathlib import Path


def _add_missing_columns() -> None:
    """Lightweight additive migration so older local databases gain newly added Lead columns."""
    existing = {col["name"] for col in inspect(engine).get_columns(Lead.__tablename__)}
    with engine.begin() as conn:
        for column in Lead.__table__.columns:
            if column.name in existing:
                continue
            col_type = column.type.compile(dialect=engine.dialect)
            default = column.default.arg if column.default is not None and not callable(column.default.arg) else None
            if isinstance(default, bool):
                literal = str(int(default)) if engine.dialect.name == "sqlite" else str(default).upper()
                default_sql = f" NOT NULL DEFAULT {literal}"
            elif isinstance(default, (int, float)):
                default_sql = f" NOT NULL DEFAULT {default}"
            elif isinstance(default, str):
                default_sql = f" NOT NULL DEFAULT '{default}'"
            else:
                default_sql = ""
            conn.execute(text(f"ALTER TABLE {Lead.__tablename__} ADD COLUMN {column.name} {col_type}{default_sql}"))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables and seed sample leads on first run."""
    Base.metadata.create_all(bind=engine)
    _add_missing_columns()
    db = SessionLocal()
    try:
        if db.query(Lead).count() == 0:
            sample_path = Path(settings.sample_csv_path)
            if sample_path.exists():
                _ingest_csv_text(sample_path.read_text(encoding="utf-8"), db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Lead deduplication, live HTTP/SSL/MX verification, and explainable ICP scoring API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(leads_router)


@app.get("/api/health")
def health_check():
    """Service health endpoint for container orchestration and uptime probes."""
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}
