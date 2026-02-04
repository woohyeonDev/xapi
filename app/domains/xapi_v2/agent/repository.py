"""Repository for Agent operations."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models.generated import Agents


def extract_ifi(agent_data: dict) -> tuple[str, str] | None:
    """Extract IFI type and value from agent data."""
    if agent_data.get("mbox"):
        return ("mbox", agent_data["mbox"])
    elif agent_data.get("mbox_sha1sum"):
        return ("mbox_sha1sum", agent_data["mbox_sha1sum"])
    elif agent_data.get("openid"):
        return ("openid", agent_data["openid"])
    elif agent_data.get("account"):
        account = agent_data["account"]
        # Combine homePage and name for unique identification
        return ("account", f"{account.get('homePage', '')}|{account.get('name', '')}")
    return None


class AgentRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_ifi(self, ifi_type: str, ifi_value: str) -> Agents | None:
        """Find an agent by IFI."""
        result = await self.session.execute(
            select(Agents).where(
                Agents.ifi_type == ifi_type, Agents.ifi_value == ifi_value
            )
        )
        return result.scalar_one_or_none()

    async def find_by_id(self, agent_id: int) -> Agents | None:
        """Find an agent by internal ID."""
        result = await self.session.execute(select(Agents).where(Agents.id == agent_id))
        return result.scalar_one_or_none()

    async def find_by_agent_data(self, agent_data: dict) -> Agents | None:
        """Find an agent by their data (extracts IFI)."""
        ifi = extract_ifi(agent_data)
        if not ifi:
            return None
        return await self.find_by_ifi(ifi[0], ifi[1])

    async def upsert(self, agent_data: dict) -> Agents | None:
        """Insert or update an agent based on IFI."""
        ifi = extract_ifi(agent_data)
        if not ifi:
            return None

        ifi_type, ifi_value = ifi

        stmt = insert(Agents).values(
            ifi_type=ifi_type, ifi_value=ifi_value, agent_data=agent_data
        )

        # On conflict, update agent_data (merge or replace)
        stmt = stmt.on_conflict_do_update(
            constraint="agents_ifi_unique", set_={"agent_data": agent_data}
        )

        await self.session.execute(stmt)
        return await self.find_by_ifi(ifi_type, ifi_value)

    async def get_or_create(self, agent_data: dict) -> Agents | None:
        """Get existing agent or create new one."""
        existing = await self.find_by_agent_data(agent_data)
        if existing:
            return existing
        return await self.upsert(agent_data)

    async def bulk_upsert(self, agents: list[dict]) -> None:
        """Bulk upsert agents for better performance.

        Args:
            agents: List of agent data dicts
        """
        if not agents:
            return

        # Extract IFI and deduplicate by (ifi_type, ifi_value)
        unique_agents = {}
        for agent_data in agents:
            ifi = extract_ifi(agent_data)
            if not ifi:
                continue
            unique_agents[ifi] = agent_data

        if not unique_agents:
            return

        # Build values list for true bulk insert
        values = [
            {"ifi_type": ifi[0], "ifi_value": ifi[1], "agent_data": data}
            for ifi, data in unique_agents.items()
        ]

        # Single bulk insert with on_conflict_do_update (1 DB round-trip)
        stmt = insert(Agents).values(values)
        stmt = stmt.on_conflict_do_update(
            constraint="agents_ifi_unique",
            set_={"agent_data": stmt.excluded.agent_data},
        )
        await self.session.execute(stmt)

    async def commit(self) -> None:
        await self.session.commit()
