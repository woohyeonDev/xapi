"""Activity Profile API endpoints."""

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.xapi_v2.activity_profile.service import ActivityProfileService
from app.domains.xapi_v2.activity_profile.repository import ActivityProfileRepository

router = APIRouter(prefix="/activities/profile", tags=["activity-profile"])


def get_service(session: AsyncSession = Depends(get_db)) -> ActivityProfileService:
    repository = ActivityProfileRepository(session)
    return ActivityProfileService(repository)


@router.api_route("", methods=["GET", "HEAD"])
async def get_activity_profile(
    activityId: str = Query(..., description="Activity IRI"),
    profileId: str = Query(None, description="Profile ID"),
    since: str = Query(None, description="ISO 8601 timestamp"),
    service: ActivityProfileService = Depends(get_service),
):
    """Get activity profile(s). Returns document if profileId given, else list of IDs."""
    result = await service.get(activityId, profileId, since)

    if profileId:
        headers = {"ETag": f'"{result.etag}"'}
        # Add Last-Modified header (RFC 7231 format)
        if result.updated_at:
            headers["Last-Modified"] = result.updated_at.strftime("%a, %d %b %Y %H:%M:%S GMT")
        return Response(
            content=result.content,
            media_type=result.content_type,
            headers=headers,
        )
    else:
        return result


@router.post("", status_code=204)
async def post_activity_profile(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    profileId: str = Query(..., description="Profile ID"),
    service: ActivityProfileService = Depends(get_service),
):
    """Save activity profile document (POST merges JSON documents)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    await service.merge(
        activityId,
        profileId,
        content,
        content_type,
        if_match=if_match,
        if_none_match=if_none_match,
    )
    return Response(status_code=204)


@router.put("", status_code=204)
async def put_activity_profile(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    profileId: str = Query(..., description="Profile ID"),
    service: ActivityProfileService = Depends(get_service),
):
    """Save activity profile document (PUT)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    xapi_version = request.headers.get("x-experience-api-version", "1.0.3")
    await service.save(
        activityId,
        profileId,
        content,
        content_type,
        if_match=if_match,
        if_none_match=if_none_match,
        xapi_version=xapi_version,
    )
    return Response(status_code=204)


@router.delete("", status_code=204)
async def delete_activity_profile(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    profileId: str = Query(..., description="Profile ID"),
    service: ActivityProfileService = Depends(get_service),
):
    """Delete activity profile document."""
    if_match = request.headers.get("if-match")
    await service.delete(activityId, profileId, if_match=if_match)
    return Response(status_code=204)
