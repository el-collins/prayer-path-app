from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.config import Settings, get_settings
from app.schemas.health import Liveness, Readiness
from app.services.health import HealthService

router = APIRouter(tags=["health"])


def get_health_service(settings: Annotated[Settings, Depends(get_settings)]) -> HealthService:
    return HealthService(settings)


@router.get("/health", response_model=Liveness)
def health(settings: Annotated[Settings, Depends(get_settings)]) -> Liveness:
    return Liveness(service=settings.app_name)


@router.get("/health/ready", response_model=Readiness, responses={503: {"model": Readiness}})
def readiness(
    response: Response, service: Annotated[HealthService, Depends(get_health_service)]
) -> Readiness:
    result = service.readiness()
    response.headers["Cache-Control"] = "no-store"
    if result.status != "ready":
        response.status_code = 503
    return result
