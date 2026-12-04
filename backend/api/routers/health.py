from fastapi import APIRouter

from api.services.health import build_health
from shared.config import get_settings
from shared.schemas.jobs import HealthReport

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthReport)
async def health() -> HealthReport:
    return await build_health(get_settings())
