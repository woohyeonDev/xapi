"""Service for Agent Profile operations."""

import json
import logging

from fastapi import HTTPException, status

from app.domains.xapi_v2.agent_profile.repository import AgentProfileRepository
from app.domains.xapi_v2.agent.repository import AgentRepository
from app.domains.xapi_v2.shared.utils import parse_since, parse_agent_json

logger = logging.getLogger(__name__)


class AgentProfileService:
    def __init__(
        self, repository: AgentProfileRepository, agent_repository: AgentRepository
    ):
        self.repository = repository
        self.agent_repo = agent_repository

    async def get(
        self, agent_json: str, profile_id: str | None, since: str | None = None
    ):
        """Get agent profile(s). If profile_id is None, return list of IDs."""
        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.find_by_agent_data(agent_data)
        if not agent:
            if profile_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
                )
            return []

        if profile_id:
            profile = await self.repository.get(agent.id, profile_id)
            if not profile:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
                )
            return profile
        else:
            since_dt = parse_since(since)
            return await self.repository.get_ids(agent.id, since_dt)

    async def save(
        self,
        agent_json: str,
        profile_id: str,
        content: bytes,
        content_type: str,
        if_match: str | None = None,
        if_none_match: str | None = None,
        xapi_version: str = "1.0.3",
    ):
        """PUT - replace document entirely with concurrency control."""
        # xAPI 1.0.x: Agent Profile requires If-Match or If-None-Match header for PUT
        if xapi_version.startswith("1.") and not if_match and not if_none_match:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PUT request requires If-Match or If-None-Match header",
            )

        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.get_or_create(agent_data)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid agent"
            )

        existing = await self.repository.get(agent.id, profile_id)

        if existing:
            if if_none_match == "*":
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document already exists",
                )
            if not if_match:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="If-Match header required for existing document",
                )
            expected_etag = if_match.strip('"')
            if existing.etag != expected_etag:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="ETag mismatch",
                )
        else:
            if if_match:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document does not exist",
                )

        await self.repository.save(agent.id, profile_id, content, content_type)
        await self.repository.commit()

    async def merge(
        self,
        agent_json: str,
        profile_id: str,
        content: bytes,
        content_type: str,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ):
        """POST - merge JSON documents for agent profile."""
        is_new_json = content_type and content_type.startswith("application/json")
        if is_new_json:
            try:
                json.loads(content.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid JSON content: {str(e)}",
                )

        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.get_or_create(agent_data)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid agent"
            )

        existing = await self.repository.get(agent.id, profile_id)

        if existing:
            if if_none_match == "*":
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document already exists",
                )
            if if_match:                
                expected_etag = if_match.strip('"')
                if existing.etag != expected_etag:
                    raise HTTPException(
                        status_code=status.HTTP_412_PRECONDITION_FAILED,
                        detail="ETag mismatch",
                    )
        else:
            if if_match:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document does not exist",
                )

        if not existing:
            await self.repository.save(agent.id, profile_id, content, content_type)
            await self.repository.commit()
            return

        is_existing_json = existing.content_type and existing.content_type.startswith(
            "application/json"
        )

        if not is_new_json or not is_existing_json:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Both existing and new document must be application/json for merging",
            )

        try:
            existing_data = json.loads(existing.content.decode("utf-8"))
            new_data = json.loads(content.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid JSON content"
            )

        merged_data = {**existing_data, **new_data}
        merged_content = json.dumps(merged_data).encode("utf-8")

        await self.repository.save(agent.id, profile_id, merged_content, content_type)
        await self.repository.commit()

    async def delete(self, agent_json: str, profile_id: str, if_match: str | None = None):
        """DELETE agent profile document."""
        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.find_by_agent_data(agent_data)
        if not agent:
            if if_match:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document does not exist",
                )
            return

        if if_match:
            existing = await self.repository.get(agent.id, profile_id)
            if not existing:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document does not exist",
                )
            expected_etag = if_match.strip('"')
            if existing.etag != expected_etag:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="ETag mismatch",
                )

        await self.repository.delete(agent.id, profile_id)
        await self.repository.commit()
