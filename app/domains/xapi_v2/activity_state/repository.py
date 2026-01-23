"""Repository for Activity State operations."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models.generated import ActivityState
from app.domains.xapi_v2.shared.utils import generate_etag


class ActivityStateRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(
        self,
        activity_id: str,
        agent_id: int,
        state_id: str,
        registration: UUID | None = None,
    ) -> ActivityState | None:
        query = select(ActivityState).where(
            ActivityState.activity_id == activity_id,
            ActivityState.agent_id == agent_id,
            ActivityState.state_id == state_id,
        )
        if registration:
            query = query.where(ActivityState.registration == registration)

        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def get_ids(
        self,
        activity_id: str,
        agent_id: int,
        registration: UUID | None = None,
        since: datetime | None = None,
    ) -> list[str]:
        query = select(ActivityState.state_id).where(
            ActivityState.activity_id == activity_id, ActivityState.agent_id == agent_id
        )
        if registration:
            query = query.where(ActivityState.registration == registration)
        if since:
            query = query.where(ActivityState.updated_at > since)

        result = await self.session.execute(query)
        return [row[0] for row in result.all()]

    async def save(
        self,
        activity_id: str,
        agent_id: int,
        state_id: str,
        content: bytes,
        content_type: str,
        registration: UUID | None = None,
    ) -> ActivityState:
        etag = generate_etag(content)
        stmt = insert(ActivityState).values(
            activity_id=activity_id,
            agent_id=agent_id,
            state_id=state_id,
            registration=registration,
            content=content,
            content_type=content_type,
            etag=etag,
            updated_at=datetime.now(timezone.utc),
        )
        stmt = stmt.on_conflict_do_update(
            constraint="activity_state_pkey",
            set_={
                "content": content,
                "content_type": content_type,
                "etag": etag,
                "updated_at": datetime.now(timezone.utc),
            },
        )
        await self.session.execute(stmt)
        return await self.get(activity_id, agent_id, state_id, registration)

    async def delete(
        self,
        activity_id: str,
        agent_id: int,
        state_id: str,
        registration: UUID | None = None,
    ) -> bool:
        query = delete(ActivityState).where(
            ActivityState.activity_id == activity_id,
            ActivityState.agent_id == agent_id,
            ActivityState.state_id == state_id,
        )
        if registration:
            query = query.where(ActivityState.registration == registration)

        result = await self.session.execute(query)
        return result.rowcount > 0

    async def delete_all(
        self, activity_id: str, agent_id: int, registration: UUID | None = None
    ) -> int:
        """Delete all states for an activity/agent combination."""
        query = delete(ActivityState).where(
            ActivityState.activity_id == activity_id, ActivityState.agent_id == agent_id
        )
        if registration:
            query = query.where(ActivityState.registration == registration)

        result = await self.session.execute(query)
        return result.rowcount

    async def commit(self) -> None:
        await self.session.commit()

    async def flush(self) -> None:
        await self.session.flush()
