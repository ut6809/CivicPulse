"""Protected admin API router aggregating incident and operational sub-routers."""

from fastapi import APIRouter

from backend.api.routes_admin_incidents import router as incidents_router
from backend.api.routes_admin_ops import router as ops_router


router = APIRouter(prefix="/api/admin", tags=["admin"])
router.include_router(ops_router)
router.include_router(incidents_router)
