"""Repository for Activity Profile operations."""

from datetime import datetime, timezone

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models.generated import ActivityProfile
from app.domains.xapi_v2.shared.utils import generate_etag


class ActivityProfileRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, activity_id: str, profile_id: str) -> ActivityProfile | None:
        result = await self.session.execute(
            select(ActivityProfile).where(
                ActivityProfile.activity_id == activity_id,
                ActivityProfile.profile_id == profile_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_ids(
        self, activity_id: str, since: datetime | None = None
    ) -> list[str]:
        query = select(ActivityProfile.profile_id).where(
            ActivityProfile.activity_id == activity_id
        )
        if since:
            query = query.where(ActivityProfile.updated_at > since)

        result = await self.session.execute(query)
        return [row[0] for row in result.all()]

    async def save(
        self, activity_id: str, profile_id: str, content: bytes, content_type: str
    ) -> ActivityProfile:
        etag = generate_etag(content)
        stmt = insert(ActivityProfile).values(
            activity_id=activity_id,
            profile_id=profile_id,
            content=content,
            content_type=content_type,
            etag=etag,
            updated_at=datetime.now(timezone.utc),
        )
        stmt = stmt.on_conflict_do_update(
            constraint="activity_profile_pkey",
            set_={
                "content": content,
                "content_type": content_type,
                "etag": etag,
                "updated_at": datetime.now(timezone.utc),
            },
        )
        await self.session.execute(stmt)
        return await self.get(activity_id, profile_id)

    async def delete(self, activity_id: str, profile_id: str) -> bool:
        result = await self.session.execute(
            delete(ActivityProfile).where(
                ActivityProfile.activity_id == activity_id,
                ActivityProfile.profile_id == profile_id,
            )
        )
        return result.rowcount > 0

    async def commit(self) -> None:
        await self.session.commit()

    async def flush(self) -> None:
        await self.session.flush()
