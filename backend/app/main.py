"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import QCAgentError
from app.core.logging import configure_logging, get_logger
from app.repositories.batch_repository import batch_repository

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown lifecycle (schema is managed by Alembic)."""
    configure_logging()
    if not settings.MOCK_AI and not settings.HAS_REAL_GROQ_KEY:
        logger.warning(
            "WARNING: GROQ_API_KEY is missing or a placeholder! Falling back to mock AI mode (mock_ai=true)."
        )
    db = SessionLocal()
    try:
        interrupted = batch_repository.mark_stale_interrupted(db)
        if interrupted:
            logger.warning("Marked %d stale batch job(s) as 'interrupted' on startup.", interrupted)
    except Exception as exc:
        logger.warning("Could not check stale batch jobs on startup: %s", exc)
    finally:
        db.close()
    yield
    # Shutdown (nothing needed for now)


app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered Quality Control for e-commerce product listings.",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register all API routes under /api
app.include_router(router)


# Root redirect
@app.get("/", tags=["Root"])
def root():
    return {
        "message": f"{settings.APP_NAME} API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/api/health",
    }


# Global exception handler for domain errors
@app.exception_handler(QCAgentError)
async def qc_error_handler(request: Request, exc: QCAgentError):
    return JSONResponse(
        status_code=400,
        content={"detail": exc.message},
    )
