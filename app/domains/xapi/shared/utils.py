"""Shared utilities for xAPI domain."""

import hashlib
import json
from datetime import datetime
from uuid import UUID

from fastapi import HTTPException, status


def generate_etag(content: bytes) -> str:
    """Generate ETag from content using SHA1 (xAPI spec requirement)."""
    return hashlib.sha1(content).hexdigest()


def parse_since(since: str | None) -> datetime | None:
    """Parse 'since' parameter as ISO 8601 timestamp."""
    if not since:
        return None
    try:
        return datetime.fromisoformat(since.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid 'since' timestamp: {since}",
        )


def parse_registration(registration: str | None) -> UUID | None:
    """Parse and validate registration parameter as UUID."""
    if not registration:
        return None
    try:
        return UUID(registration)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid 'registration' parameter: must be a valid UUID",
        )


def parse_agent_json(agent_json: str) -> dict:
    """Parse and validate agent JSON parameter."""
    try:
        agent_data = json.loads(agent_json)
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid 'agent' parameter: must valid JSON",
        )

    if not isinstance(agent_data, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid 'agent' parameter: must be a JSON object",
        )

    # xAPI spec: Agent must have exactly one IFI (Inverse Functional Identifier)
    ifi_keys = ["mbox", "mbox_sha1sum", "openid", "account"]
    has_ifi = any(key in agent_data for key in ifi_keys)

    if not has_ifi:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid 'agent' parameter: must include an IFI (mbox, mbox_sha1sum, openid, or account)",
        )

    return agent_data
