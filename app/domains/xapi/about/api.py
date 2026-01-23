"""About API endpoints."""

from fastapi import APIRouter

router = APIRouter(prefix="/about", tags=["about"])


from app.domains.xapi.statement.api_helper import VALID_VERSIONS

@router.get("")
def get_about():
    return {"version": sorted(list(VALID_VERSIONS))}
