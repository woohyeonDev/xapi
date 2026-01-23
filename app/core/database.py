import os
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from dotenv import load_dotenv

from app.core.base import Base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_async_engine(
    DATABASE_URL,
    echo=True,  # SQL 로그 (개발용)
)

SessionLocal = async_sessionmaker(
    engine,
    expire_on_commit=False,
)


# FastAPI dependency
async def get_db() -> AsyncSession:
    async with SessionLocal() as session:
        yield session
