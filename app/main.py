from fastapi import FastAPI
from app.middleware.request_id import request_id_middleware
from app.logging_config import setup_logging
from app.api.v1.auth import router as auth_router
from app.api.v1.failures import router as failures_router
from app.api.v1.jobs import router as jobs_router
from app.api.v1.patches import router as patches_router
from app.api.v1.search import router as search_router
from app.api.v1.stats import router as stats_router
from app.api.v1.audit import router as audit_router
from app.api.v1.webhooks import router as webhooks_router

setup_logging()

app = FastAPI(
    title="Self-Healing Software Engineering Platform",
    description="API for failure investigation and automated patch validation.",
    version="0.2.0",
)

app.middleware("http")(request_id_middleware)

@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "service": "self-healing-platform",
    }

app.include_router(auth_router, prefix="/api/v1")
app.include_router(
    failures_router,
    prefix="/api/v1",
)
app.include_router(
    jobs_router,
    prefix="/api/v1",
)
app.include_router(
    patches_router,
    prefix="/api/v1",
)
app.include_router(
    search_router,
    prefix="/api/v1",
)
app.include_router(
    stats_router,
    prefix="/api/v1",
)
app.include_router(
    audit_router,
    prefix="/api/v1",
)
app.include_router(
    webhooks_router,
    prefix="/api/v1",
)