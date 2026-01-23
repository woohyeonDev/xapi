"""Agent API endpoints."""

from fastapi import APIRouter, Depends, Query

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.domains.xapi_v2.agent.repository import AgentRepository
from app.domains.xapi_v2.agent.service import AgentService

router = APIRouter(prefix="/agents", tags=["agents"])


def get_agent_service(session: AsyncSession = Depends(get_db)) -> AgentService:
    repository = AgentRepository(session)
    return AgentService(repository)


@router.api_route("", methods=["GET", "HEAD"])
async def get_agent(
    agent: str = Query(..., description="Agent JSON"),
    service: AgentService = Depends(get_agent_service),
):
    """Get Person Object for an agent."""
    return await service.get_person(agent)
