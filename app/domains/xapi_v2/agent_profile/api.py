"""Agent Profile API endpoints."""

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.xapi_v2.agent_profile.service import AgentProfileService
from app.domains.xapi_v2.agent_profile.repository import AgentProfileRepository
from app.domains.xapi_v2.agent.repository import AgentRepository

router = APIRouter(prefix="/agents/profile", tags=["agent-profile"])


def get_service(session: AsyncSession = Depends(get_db)) -> AgentProfileService:
    repository = AgentProfileRepository(session)
    agent_repository = AgentRepository(session)
    return AgentProfileService(repository, agent_repository)


@router.api_route("", methods=["GET", "HEAD"])
async def get_agent_profile(
    agent: str = Query(..., description="Agent JSON"),
    profileId: str = Query(None, description="Profile ID"),
    since: str = Query(None, description="ISO 8601 timestamp"),
    service: AgentProfileService = Depends(get_service),
):
    """Get agent profile(s). Returns document if profileId given, else list of IDs."""
    result = await service.get(agent, profileId, since)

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
async def post_agent_profile(
    request: Request,
    agent: str = Query(..., description="Agent JSON"),
    profileId: str = Query(..., description="Profile ID"),
    service: AgentProfileService = Depends(get_service),
):
    """Save agent profile document (POST merges JSON documents)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    await service.merge(
        agent,
        profileId,
        content,
        content_type,
        if_match=if_match,
        if_none_match=if_none_match,
    )
    return Response(status_code=204)


@router.put("", status_code=204)
async def put_agent_profile(
    request: Request,
    agent: str = Query(..., description="Agent JSON"),
    profileId: str = Query(..., description="Profile ID"),
    service: AgentProfileService = Depends(get_service),
):
    """Save agent profile document (PUT)."""
    content = await request.body()
    content_type = request.headers.get("content-type", "application/octet-stream")
    if_match = request.headers.get("if-match")
    if_none_match = request.headers.get("if-none-match")
    xapi_version = request.headers.get("x-experience-api-version", "1.0.3")
    await service.save(
        agent,
        profileId,
        content,
        content_type,
        if_match=if_match,
        if_none_match=if_none_match,
        xapi_version=xapi_version,
    )
    return Response(status_code=204)


@router.delete("", status_code=204)
async def delete_agent_profile(
    request: Request,
    agent: str = Query(..., description="Agent JSON"),
    profileId: str = Query(..., description="Profile ID"),
    service: AgentProfileService = Depends(get_service),
):
    """Delete agent profile document."""
    if_match = request.headers.get("if-match")
    await service.delete(agent, profileId, if_match=if_match)
    return Response(status_code=204)
