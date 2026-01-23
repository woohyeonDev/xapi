"""Service for Agent operations."""

import json
from fastapi import HTTPException, status

from app.domains.xapi_v2.agent.repository import AgentRepository, extract_ifi


class AgentService:
    def __init__(self, repository: AgentRepository):
        self.repository = repository

    async def get_person(self, agent_json: str) -> dict:
        """
        Get Person object for an agent.
        xAPI returns a Person object which is an array of all known identifiers for the agent.
        """
        try:
            agent_data = json.loads(agent_json)
        except json.JSONDecodeError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid agent JSON"
            )

        if not isinstance(agent_data, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid 'agent' parameter: must be a JSON object",
            )

        # xAPI spec: Agent must have exactly one IFI (Inverse Functional Identifier)
        ifi_keys = ["mbox", "mbox_sha1sum", "openid", "account"]
        has_ifi = any(key in agent_data for key in ifi_keys)

        if not has_ifi:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid 'agent' parameter: must include an IFI (mbox, mbox_sha1sum, openid, or account)",
            )

        agent = await self.repository.find_by_agent_data(agent_data)

        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found"
            )

        # Return Person object format
        # Person contains arrays of all known identifiers
        stored_agent = agent.agent_data
        person = {"objectType": "Person"}

        if stored_agent.get("name"):
            person["name"] = [stored_agent["name"]]
        if stored_agent.get("mbox"):
            person["mbox"] = [stored_agent["mbox"]]
        if stored_agent.get("mbox_sha1sum"):
            person["mbox_sha1sum"] = [stored_agent["mbox_sha1sum"]]
        if stored_agent.get("openid"):
            person["openid"] = [stored_agent["openid"]]
        if stored_agent.get("account"):
            person["account"] = [stored_agent["account"]]

        return person

    async def get_or_create_agent_id(self, agent_data: dict) -> int | None:
        """Get or create agent and return internal ID."""
        agent = await self.repository.get_or_create(agent_data)
        return agent.id if agent else None

    async def upsert_agent(self, agent_data: dict) -> None:
        """Upsert agent from statement processing."""
        await self.repository.upsert(agent_data)
