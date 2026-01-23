import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.generated import Attachments

logger = logging.getLogger(__name__)


class AttachmentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_sha2(self, sha2: str) -> Attachments | None:
        """Find an attachment by SHA2 hash."""
        result = await self.session.execute(
            select(Attachments).where(Attachments.sha2 == sha2)
        )
        return result.scalar_one_or_none()

    async def find_by_sha2_list(self, sha2_list: list[str]) -> list[Attachments]:
        """Find attachments by list of SHA2 hashes."""
        if not sha2_list:
            return []
        result = await self.session.execute(
            select(Attachments).where(Attachments.sha2.in_(sha2_list))
        )
        return list(result.scalars().all())

    async def create(
        self,
        sha2: str,
        content: bytes,
        content_type: str,
        length: int,
    ) -> Attachments:
        """Create a new attachment. If already exists, skip."""
        # Check if already exists (attachments are content-addressable)
        existing = await self.find_by_sha2(sha2)
        if existing:
            logger.debug(f"Attachment with sha2={sha2} already exists, skipping")
            return existing

        attachment = Attachments(
            sha2=sha2,
            content=content,
            content_type=content_type,
            length=length,
        )
        self.session.add(attachment)
        return attachment

    async def flush(self) -> None:
        """Flush pending changes."""
        await self.session.flush()

    async def commit(self) -> None:
        """Commit transaction."""
        await self.session.commit()
