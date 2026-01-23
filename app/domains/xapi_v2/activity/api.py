"""Activity API endpoints."""

from fastapi import APIRouter, Depends, Query, Response

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.xapi_v2.activity.repository import ActivityRepository
from app.domains.xapi_v2.activity.service import ActivityService

router = APIRouter(prefix="/activities", tags=["activities"])


def get_activity_service(session: AsyncSession = Depends(get_db)) -> ActivityService:
    repository = ActivityRepository(session)
    return ActivityService(repository)


@router.api_route("", methods=["GET", "HEAD"])
async def get_activity(
    activityId: str = Query(..., description="Activity IRI"),
    service: ActivityService = Depends(get_activity_service),
):
    """Get the complete Activity Object for an activity ID."""
    return await service.get_activity(activityId)
