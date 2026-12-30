from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text
from .config import settings
from .database import Base, engine
from . import models
from .routes import router

# create_all creates new workflow/evidence tables. The guarded ALTERs also
# upgrade existing MVP databases because create_all does not add columns.
Base.metadata.create_all(bind=engine)
with engine.begin() as connection:
    existing_columns = {column["name"] for column in inspect(engine).get_columns("proposals")}
    if "workflow_stage" not in existing_columns:
        connection.execute(text("ALTER TABLE proposals ADD COLUMN workflow_stage VARCHAR(40) NOT NULL DEFAULT 'intake'"))
    if "workflow_version" not in existing_columns:
        connection.execute(text("ALTER TABLE proposals ADD COLUMN workflow_version INTEGER NOT NULL DEFAULT 1"))

app = FastAPI(title="Digital Democracy API", version="1.1.0",
              description="Civic participation MVP API. Advisory consultation only; not an election-grade voting system.")
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok", "service": "digital-democracy-api"}
