from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import business, export, health, meta, overview, regions

router = APIRouter()
router.include_router(health.router, tags=["health"])
router.include_router(meta.router, prefix="/meta", tags=["meta"])
router.include_router(overview.router, tags=["overview"])
router.include_router(regions.router, tags=["regions"])
router.include_router(business.router, tags=["business"])
router.include_router(export.router, tags=["export"])
