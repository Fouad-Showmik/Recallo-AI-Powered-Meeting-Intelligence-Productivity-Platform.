from collections.abc import AsyncGenerator

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings


def normalize_database_url(url: str) -> str:
    """Normalize Supabase PostgreSQL URLs for SQLAlchemy's asyncpg driver.

    asyncpg expects the SSL query parameter to be named ``ssl`` rather than
    libpq's ``sslmode``. The original settings.database_url is left untouched
    for libraries such as psycopg that consume the standard PostgreSQL URI.
    """

    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

    parsed_url = make_url(url)

    if parsed_url.drivername == "postgresql+asyncpg" and "sslmode" in parsed_url.query:
        query = dict(parsed_url.query)
        sslmode = query.pop("sslmode")
        query.setdefault("ssl", sslmode)
        parsed_url = parsed_url.set(query=query)

    return parsed_url.render_as_string(hide_password=False)


DATABASE_URL = normalize_database_url(
    settings.database_url
)

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session