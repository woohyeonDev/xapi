import logging

from fastapi import Header, HTTPException, Depends, Request
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from starlette.status import HTTP_401_UNAUTHORIZED
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import secrets

from app.exceptions import XAPIVersionMissing
from app.core.database import get_db
from app.models.generated import Clients

logger = logging.getLogger(__name__)

security = HTTPBasic()

from app.domains.xapi_v2.statement.api_helper import VALID_VERSIONS
VALID_XAPI_VERSIONS = VALID_VERSIONS


async def xapi_auth(
    credentials: HTTPBasicCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> Clients:
    logger.info(f"[AUTH] username(api_key): {credentials.username}")
    result = await db.execute(
        select(Clients).where(Clients.api_key == credentials.username)
    )
    client = result.scalar_one_or_none()

    if not client:
        logger.info("[AUTH] FAIL: client not found")
        raise HTTPException(
            status_code=401, headers={"WWW-Authenticate": 'Basic realm="LRS"'}
        )

    if not client.is_active:
        logger.info("[AUTH] FAIL: client not active")
        raise HTTPException(
            status_code=401, headers={"WWW-Authenticate": 'Basic realm="LRS"'}
        )

    logger.info(f"[AUTH] password sent: '{credentials.password}'")
    logger.info(f"[AUTH] api_secret db: '{client.api_secret}'")
    logger.info(f"[AUTH] match: {credentials.password == client.api_secret}")

    if not secrets.compare_digest(credentials.password, client.api_secret):
        logger.info("[AUTH] FAIL: password mismatch")
        raise HTTPException(
            status_code=401, headers={"WWW-Authenticate": 'Basic realm="LRS"'}
        )

    logger.info(f"[AUTH] OK: client_id={client.id}")
    return client


def xapi_version_required(
    x_experience_api_version: str | None = Header(
        None, alias="X-Experience-API-Version"
    ),
):
    if not x_experience_api_version:
        raise XAPIVersionMissing()

    if x_experience_api_version not in VALID_XAPI_VERSIONS:
        raise XAPIVersionMissing()
