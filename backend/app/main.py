import hashlib
import json
import uuid
from datetime import datetime, timezone
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy import select
from .config import settings
from .database import Base, engine, SessionLocal
from . import models
from .routes import router
from .security import decode_token

production = settings.environment.lower() in {"production", "prod"}
app = FastAPI(
    title="Digital Democracy API", version="1.3.0",
    description="Civic participation MVP API. Advisory consultation only; not an election-grade voting system.",
    docs_url=None if production else "/docs",
    redoc_url=None if production else "/redoc",
    openapi_url=None if production else "/openapi.json",
)
origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
                   allow_headers=["Authorization", "Content-Type", "X-Request-ID"])
if settings.trusted_hosts.strip() != "*":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[x.strip() for x in settings.trusted_hosts.split(",") if x.strip()])

@app.middleware("http")
async def security_and_audit_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/auth") else "no-cache"
    if production:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    if request.method in {"POST", "PATCH", "PUT", "DELETE"} and request.url.path.startswith("/api/admin/"):
        actor_id = None
        authorization = request.headers.get("authorization", "")
        if authorization.lower().startswith("bearer "):
            payload = decode_token(authorization[7:])
            try:
                actor_id = int(payload.get("sub")) if payload else None
            except (TypeError, ValueError):
                actor_id = None
        body = {
            "request_id": request_id, "method": request.method, "path": request.url.path,
            "status_code": response.status_code, "actor_id": actor_id,
            "occurred_at": datetime.now(timezone.utc).isoformat(),
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
        with SessionLocal() as db:
            previous = db.scalar(select(models.SecurityAuditLog).order_by(models.SecurityAuditLog.id.desc()).limit(1))
            previous_hash = previous.record_hash if previous else "0" * 64
            digest = hashlib.sha256((previous_hash + canonical).encode("utf-8")).hexdigest()
            db.add(models.SecurityAuditLog(
                request_id=request_id, actor_id=actor_id, method=request.method,
                path=request.url.path, status_code=response.status_code,
                occurred_at=datetime.now(timezone.utc), previous_hash=previous_hash,
                record_hash=digest, record_json=body,
            ))
            db.commit()
    return response

app.include_router(router)

@app.get("/health")
def health():
    return {"status": "ok", "service": "digital-democracy-api"}

@app.get("/ready")
def readiness():
    from sqlalchemy import text
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ready", "database": "reachable"}
