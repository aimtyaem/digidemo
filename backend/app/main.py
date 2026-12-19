from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import settings
from .database import Base, engine
from . import models
from .routes import router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Digital Democracy API", version="1.0.0",
              description="Civic participation MVP API. Advisory consultation only; not an election-grade voting system.")
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type"])
app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok", "service": "digital-democracy-api"}
