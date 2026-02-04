"""Repository for Activity operations."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.models.generated import Activities


def deep_merge_definition(existing: dict | None, new: dict | None) -> dict | None:
    """
    Deep merge Activity definitions per xAPI spec.
    Language maps (name, description) should be merged, not replaced.
    """
    if not new:
        return existing
    if not existing:
        return new

    result = existing.copy()

    for key, new_value in new.items():
        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(new_value, dict)
        ):
            # Deep merge for language maps (name, description, etc.)
            result[key] = {**result[key], **new_value}
        else:
            # Replace non-dict values or new keys
            result[key] = new_value

    return result


class ActivityRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def find_by_id(self, activity_id: str) -> Activities | None:
        """Find an activity by ID (IRI)."""
        result = await self.session.execute(
            select(Activities).where(Activities.id == activity_id)
        )
        return result.scalar_one_or_none()

    async def upsert(
        self, activity_id: str, definition: dict | None = None
    ) -> Activities:
        """Insert or update an activity. Deep merges definitions per xAPI spec."""
        # First check if activity exists to get existing definition
        existing = await self.find_by_id(activity_id)

        if existing:
            # Deep merge definitions (language maps are combined, not replaced)
            merged_definition = deep_merge_definition(existing.definition, definition)
        else:
            merged_definition = definition

        stmt = insert(Activities).values(id=activity_id, definition=merged_definition)

        # On conflict, use the pre-merged definition
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={
                "definition": merged_definition,
                "updated_at": stmt.excluded.updated_at,
            },
        )

        await self.session.execute(stmt)
        return await self.find_by_id(activity_id)

    async def bulk_upsert(self, activities: list[dict]) -> None:
        """Bulk upsert activities for better performance.

        Args:
            activities: List of dicts with 'id' and optional 'definition'
        """
        if not activities:
            return

        # Deduplicate by id (keep last occurrence)
        unique_activities = {a["id"]: a for a in activities}

        # Build values list for true bulk insert
        values = [
            {"id": aid, "definition": data.get("definition")}
            for aid, data in unique_activities.items()
        ]

        # Single bulk insert with on_conflict_do_update (1 DB round-trip)
        stmt = insert(Activities).values(values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={"definition": stmt.excluded.definition},
        )
        await self.session.execute(stmt)

    async def commit(self) -> None:
        await self.session.commit()
