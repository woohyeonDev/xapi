"""Service for Activity State operations."""

import json
import logging

from fastapi import HTTPException, status

from app.domains.xapi_v2.activity_state.repository import ActivityStateRepository
from app.domains.xapi_v2.agent.repository import AgentRepository
from app.domains.xapi_v2.shared.utils import parse_since, parse_registration, parse_agent_json

logger = logging.getLogger(__name__)


class ActivityStateService:
    def __init__(
        self, repository: ActivityStateRepository, agent_repository: AgentRepository
    ):
        self.repository = repository
        self.agent_repo = agent_repository

    async def get(
        self,
        activity_id: str,
        agent_json: str,
        state_id: str | None,
        registration: str | None = None,
        since: str | None = None,
    ):
        """Get activity state(s). If state_id is None, return list of IDs."""
        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.find_by_agent_data(agent_data)
        if not agent:
            if state_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="State not found"
                )
            return []

        reg_uuid = parse_registration(registration)

        if state_id:
            state = await self.repository.get(activity_id, agent.id, state_id, reg_uuid)
            if not state:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="State not found"
                )
            return state
        else:
            since_dt = parse_since(since)
            return await self.repository.get_ids(
                activity_id, agent.id, reg_uuid, since_dt
            )

    async def save(
        self,
        activity_id: str,
        agent_json: str,
        state_id: str,
        content: bytes,
        content_type: str,
        registration: str | None = None,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ):
        """PUT - replace document entirely with concurrency control."""
        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.get_or_create(agent_data)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid agent"
            )

        reg_uuid = parse_registration(registration)
        existing = await self.repository.get(activity_id, agent.id, state_id, reg_uuid)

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

        await self.repository.save(
            activity_id, agent.id, state_id, content, content_type, reg_uuid
        )
        await self.repository.commit()

    async def merge(
        self,
        activity_id: str,
        agent_json: str,
        state_id: str,
        content: bytes,
        content_type: str,
        registration: str | None = None,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ):
        """POST - merge JSON documents for activity state."""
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

        reg_uuid = parse_registration(registration)
        existing = await self.repository.get(activity_id, agent.id, state_id, reg_uuid)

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
            await self.repository.save(
                activity_id, agent.id, state_id, content, content_type, reg_uuid
            )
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

        await self.repository.save(
            activity_id, agent.id, state_id, merged_content, content_type, reg_uuid
        )
        await self.repository.commit()

    async def delete(
        self,
        activity_id: str,
        agent_json: str,
        state_id: str | None,
        registration: str | None = None,
        if_match: str | None = None,
    ):
        """DELETE activity state(s)."""
        agent_data = parse_agent_json(agent_json)
        agent = await self.agent_repo.find_by_agent_data(agent_data)
        if not agent:
            if if_match:
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document does not exist",
                )
            return

        reg_uuid = parse_registration(registration)

        if state_id:
            if if_match:
                existing = await self.repository.get(activity_id, agent.id, state_id, reg_uuid)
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
            await self.repository.delete(activity_id, agent.id, state_id, reg_uuid)
        else:
            if if_match:
                # If-Match is not valid for 'delete all'
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="If-Match header is only allowed when stateId is provided",
                )
            await self.repository.delete_all(activity_id, agent.id, reg_uuid)
        await self.repository.commit()
