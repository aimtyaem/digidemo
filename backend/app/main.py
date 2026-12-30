from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from .config import settings
from .database import Base, engine
from . import models
from .routes import router

# Create new tables and add missing columns to existing MVP databases.
# Use versioned Alembic migrations before production deployment.
Base.metadata.create_all(bind=engine)
proposal_columns = {
    "workflow_stage": "VARCHAR(40) NOT NULL DEFAULT 'intake'",
    "workflow_version": "INTEGER NOT NULL DEFAULT 1",
    "content_version": "INTEGER NOT NULL DEFAULT 1",
    "quorum_minimum": "INTEGER NOT NULL DEFAULT 1",
    "consensus_high_threshold": "FLOAT NOT NULL DEFAULT 0.8",
    "consensus_medium_threshold": "FLOAT NOT NULL DEFAULT 0.5",
}
with engine.begin() as connection:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("proposals")}
    for name, definition in proposal_columns.items():
        if name not in existing_columns:
            connection.execute(text(f"ALTER TABLE proposals ADD COLUMN {name} {definition}"))

app = FastAPI(title="Digital Democracy API", version="1.2.0",
              description="Civic participation MVP API. Advisory consultation only; not an election-grade voting system.")
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok", "service": "digital-democracy-api"}
