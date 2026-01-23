"""About API endpoints."""

from fastapi import APIRouter

router = APIRouter(prefix="/about", tags=["about"])


from app.domains.xapi_v2.statement.api_helper import ABOUT_VERSIONS

@router.get("")
def get_about():
    return {"version": sorted(list(ABOUT_VERSIONS))}
