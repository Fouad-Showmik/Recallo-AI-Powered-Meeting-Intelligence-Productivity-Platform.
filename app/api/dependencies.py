from uuid import UUID

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.user import User
from app.database.session import get_db
from app.repositories.user_repository import get_by_id


# Retrieve the authenticated Recallo user.
async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Authentication required.",
        )

    try:
        user_uuid = UUID(user_id)

    except (ValueError, TypeError):
        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="Invalid session.",
        )

    user = await get_by_id(
        db,
        user_uuid,
    )

    if user is None:
        request.session.clear()

        raise HTTPException(
            status_code=401,
            detail="User account not found.",
        )

    return user
