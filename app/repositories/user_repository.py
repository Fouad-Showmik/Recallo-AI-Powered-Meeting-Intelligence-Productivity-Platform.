from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User


async def get_by_id(
    db: AsyncSession,
    user_id: UUID,
) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))

    return result.scalar_one_or_none()


async def get_by_google_sub(
    db: AsyncSession,
    google_sub: str,
) -> User | None:
    result = await db.execute(select(User).where(User.google_sub == google_sub))

    return result.scalar_one_or_none()


async def get_by_email(
    db: AsyncSession,
    email: str,
) -> User | None:
    result = await db.execute(select(User).where(User.email == email))

    return result.scalar_one_or_none()


async def save_user(
    db: AsyncSession,
    user: User,
) -> User:
    db.add(user)

    try:
        await db.commit()
        await db.refresh(user)

    except Exception:
        await db.rollback()
        raise

    return user
