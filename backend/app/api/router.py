"""Central API router — registers all endpoint routers."""

from fastapi import APIRouter

from app.api.endpoints import health, listings, findings, reviews, batch

router = APIRouter(prefix="/api")

router.include_router(health.router)
router.include_router(listings.router)
router.include_router(findings.router)
router.include_router(reviews.router)
router.include_router(batch.router)
