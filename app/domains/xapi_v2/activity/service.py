"""Service for Activity operations."""

from app.domains.xapi_v2.activity.repository import ActivityRepository


class ActivityService:
    def __init__(self, repository: ActivityRepository):
        self.repository = repository

    async def get_activity(self, activity_id: str) -> dict:
        """
        Get activity by ID. Returns Activity object per xAPI spec.

        xAPI Communication 2.4: If the LRS does not have a canonical definition
        of the Activity, it MUST still return an Activity object with the id.
        """
        activity = await self.repository.find_by_id(activity_id)

        # Always return 200 OK with at least the Activity ID (xAPI spec requirement)
        if not activity:
            return {"objectType": "Activity", "id": activity_id}

        # Return xAPI Activity format with definition if available
        result = {"objectType": "Activity", "id": activity.id}
        if activity.definition:
            result["definition"] = activity.definition

        return result

    async def upsert_activity(
        self, activity_id: str, definition: dict | None = None
    ) -> None:
        """Upsert activity from statement processing."""
        await self.repository.upsert(activity_id, definition)
