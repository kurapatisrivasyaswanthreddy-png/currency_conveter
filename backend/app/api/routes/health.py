"""GET /api/health — is the API running (and, optionally, is the rate provider reachable)?"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_frankfurter
from app.core.config import Settings, get_settings
from app.core.errors import GlobeTaxError
from app.schemas.currency import HealthResponse
from app.services.frankfurter import FrankfurterClient

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse, summary="Service health check")
async def health(
    check_upstream: bool = Query(False, description="Also test the Frankfurter API"),
    settings: Settings = Depends(get_settings),
    client: FrankfurterClient = Depends(get_frankfurter),
) -> HealthResponse:
    upstream = None
    if check_upstream:
        try:
            await client.get_currencies()
            upstream = {"frankfurter": "ok"}
        except GlobeTaxError as exc:
            upstream = {"frankfurter": f"error: {exc.code}"}

    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        server_time=datetime.now(timezone.utc),
        upstream=upstream,
    )
