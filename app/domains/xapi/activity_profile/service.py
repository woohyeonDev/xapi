"""Service for Activity Profile operations."""

import json
import logging

from fastapi import HTTPException, status

from app.domains.xapi.activity_profile.repository import ActivityProfileRepository
from app.domains.xapi.shared.utils import parse_since

logger = logging.getLogger(__name__)


class ActivityProfileService:
    def __init__(self, repository: ActivityProfileRepository):
        self.repository = repository

    async def get(
        self, activity_id: str, profile_id: str | None, since: str | None = None
    ):
        """Get activity profile(s). If profile_id is None, return list of IDs."""
        if profile_id:
            profile = await self.repository.get(activity_id, profile_id)
            if not profile:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found"
                )
            return profile
        else:
            since_dt = parse_since(since)
            return await self.repository.get_ids(activity_id, since_dt)

    async def save(
        self,
        activity_id: str,
        profile_id: str,
        content: bytes,
        content_type: str,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ):
        """PUT - replace document entirely with concurrency control."""
        logger.info(
            f"[PUT] save_activity_profile: activity_id={activity_id}, profile_id={profile_id}"
        )

        existing = await self.repository.get(activity_id, profile_id)
        logger.info(f"[PUT] existing document: {existing is not None}")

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
            if not if_none_match:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Conditional request required",
                )

        await self.repository.save(activity_id, profile_id, content, content_type)
        await self.repository.commit()

    async def merge(
        self,
        activity_id: str,
        profile_id: str,
        content: bytes,
        content_type: str,
        if_match: str | None = None,
        if_none_match: str | None = None,
    ):
        """POST - merge JSON documents."""
        logger.info(
            f"[POST] merge_activity_profile: activity_id={activity_id}, profile_id={profile_id}"
        )

        is_new_json = content_type and content_type.startswith("application/json")
        if is_new_json:
            try:
                json.loads(content.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as e:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid JSON content: {str(e)}",
                )

        existing = await self.repository.get(activity_id, profile_id)
        logger.info(f"[POST] existing document: {existing is not None}")

        if existing:
            if if_none_match == "*":
                raise HTTPException(
                    status_code=status.HTTP_412_PRECONDITION_FAILED,
                    detail="Document already exists",
                )
            if  if_match:                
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
            await self.repository.save(activity_id, profile_id, content, content_type)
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
            activity_id, profile_id, merged_content, content_type
        )
        await self.repository.commit()

    async def delete(self, activity_id: str, profile_id: str, if_match: str | None = None):
        """DELETE activity profile document."""
        if if_match:
            existing = await self.repository.get(activity_id, profile_id)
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

        await self.repository.delete(activity_id, profile_id)
        await self.repository.commit()
