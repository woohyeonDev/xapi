"""Repository for Agent Profile operations."""

from datetime import datetime, timezone

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models.generated import AgentProfile
from app.domains.xapi_v2.shared.utils import generate_etag


class AgentProfileRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, agent_id: int, profile_id: str) -> AgentProfile | None:
        result = await self.session.execute(
            select(AgentProfile).where(
                AgentProfile.agent_id == agent_id, AgentProfile.profile_id == profile_id
            )
        )
        return result.scalar_one_or_none()

    async def get_ids(self, agent_id: int, since: datetime | None = None) -> list[str]:
        query = select(AgentProfile.profile_id).where(AgentProfile.agent_id == agent_id)
        if since:
            query = query.where(AgentProfile.updated_at > since)

        result = await self.session.execute(query)
        return [row[0] for row in result.all()]

    async def save(
        self, agent_id: int, profile_id: str, content: bytes, content_type: str
    ) -> AgentProfile:
        etag = generate_etag(content)
        stmt = insert(AgentProfile).values(
            agent_id=agent_id,
            profile_id=profile_id,
            content=content,
            content_type=content_type,
            etag=etag,
            updated_at=datetime.now(timezone.utc),
        )
        stmt = stmt.on_conflict_do_update(
            constraint="agent_profile_pkey",
            set_={
                "content": content,
                "content_type": content_type,
                "etag": etag,
                "updated_at": datetime.now(timezone.utc),
            },
        )
        await self.session.execute(stmt)
        return await self.get(agent_id, profile_id)

    async def delete(self, agent_id: int, profile_id: str) -> bool:
        result = await self.session.execute(
            delete(AgentProfile).where(
                AgentProfile.agent_id == agent_id, AgentProfile.profile_id == profile_id
            )
        )
        return result.rowcount > 0

    async def commit(self) -> None:
        await self.session.commit()

    async def flush(self) -> None:
        await self.session.flush()
