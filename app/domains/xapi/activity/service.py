"""Service for Activity operations."""

from fastapi import HTTPException, status

from app.domains.xapi.activity.repository import ActivityRepository


class ActivityService:
    def __init__(self, repository: ActivityRepository):
        self.repository = repository

    async def get_activity(self, activity_id: str) -> dict:
        """Get activity by ID. Returns Activity object per xAPI spec."""
        activity = await self.repository.find_by_id(activity_id)

        if not activity:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Activity not found: {activity_id}",
            )

        # Return xAPI Activity format
        result = {"objectType": "Activity", "id": activity.id}
        if activity.definition:
            result["definition"] = activity.definition

        return result

    async def upsert_activity(
        self, activity_id: str, definition: dict | None = None
    ) -> None:
        """Upsert activity from statement processing."""
        await self.repository.upsert(activity_id, definition)
