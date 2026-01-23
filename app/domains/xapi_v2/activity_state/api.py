"""Activity State API endpoints."""

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.xapi_v2.activity_state.service import ActivityStateService
from app.domains.xapi_v2.activity_state.repository import ActivityStateRepository
from app.domains.xapi_v2.agent.repository import AgentRepository

router = APIRouter(prefix="/activities/state", tags=["activity-state"])


def get_service(session: AsyncSession = Depends(get_db)) -> ActivityStateService:
    repository = ActivityStateRepository(session)
    agent_repository = AgentRepository(session)
    return ActivityStateService(repository, agent_repository)


@router.api_route("", methods=["GET", "HEAD"])
async def get_activity_state(
    activityId: str = Query(..., description="Activity IRI"),
    agent: str = Query(..., description="Agent JSON"),
    stateId: str = Query(None, description="State ID"),
    registration: str = Query(None, description="Registration UUID"),
    since: str = Query(None, description="ISO 8601 timestamp"),
    service: ActivityStateService = Depends(get_service),
):
    """Get activity state(s). Returns document if stateId given, else list of IDs."""
    result = await service.get(activityId, agent, stateId, registration, since)

    if stateId:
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
async def post_activity_state(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    agent: str = Query(..., description="Agent JSON"),
    stateId: str = Query(..., description="State ID"),
    registration: str = Query(None, description="Registration UUID"),
    service: ActivityStateService = Depends(get_service),
):
    """Save activity state document (POST merges JSON documents)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    await service.merge(
        activityId,
        agent,
        stateId,
        content,
        content_type,
        registration,
        if_match=if_match,
        if_none_match=if_none_match,
    )
    return Response(status_code=204)


@router.put("", status_code=204)
async def put_activity_state(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    agent: str = Query(..., description="Agent JSON"),
    stateId: str = Query(..., description="State ID"),
    registration: str = Query(None, description="Registration UUID"),
    service: ActivityStateService = Depends(get_service),
):
    """Save activity state document (PUT)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    await service.save(
        activityId,
        agent,
        stateId,
        content,
        content_type,
        registration,
        if_match=if_match,
        if_none_match=if_none_match,
    )
    return Response(status_code=204)


@router.delete("", status_code=204)
async def delete_activity_state(
    request: Request,
    activityId: str = Query(..., description="Activity IRI"),
    agent: str = Query(..., description="Agent JSON"),
    stateId: str = Query(None, description="State ID (if None, deletes all)"),
    registration: str = Query(None, description="Registration UUID"),
    service: ActivityStateService = Depends(get_service),
):
    """Delete activity state document(s)."""
    if_match = request.headers.get("if-match")
    await service.delete(activityId, agent, stateId, registration, if_match=if_match)
    return Response(status_code=204)
