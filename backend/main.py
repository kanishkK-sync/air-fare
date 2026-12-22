"""FastAPI entrypoint for VayuIndex — India Airfare CPI (SIH26056)."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from backend.config import settings
from backend.database import Base, SessionLocal, engine
from backend.routers.index_routes import router as index_router
from backend.services.scheduler import start_scheduler, stop_scheduler
from backend.services.seed_and_scrape import seed_historical_snapshots_if_empty


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_historical_snapshots_if_empty(db)
    finally:
        db.close()

    scheduler = start_scheduler()
    try:
        yield
    finally:
        if scheduler is not None:
            stop_scheduler()


app = FastAPI(
    title="VayuIndex — India Airfare CPI API",
    description="SIH26056 (MOSPI) Real-Time Airfare Price Index for CPI Augmentation",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(index_router)


def _database_dialect() -> str:
    return "sqlite" if engine.dialect.name == "sqlite" else "postgresql"


@app.get("/health")
def root_health_check() -> dict[str, str]:
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    finally:
        db.close()
    return {"status": "ok", "database": _database_dialect(), "version": "1.0.0"}


@app.get("/api/health")
def health_check() -> dict[str, object]:
    db_ok = False
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    finally:
        db.close()
    return {
        "status": "ok",
        "db_ok": db_ok,
        "database": _database_dialect(),
        "version": "1.0.0",
        "service": "vayuindex-api",
    }
