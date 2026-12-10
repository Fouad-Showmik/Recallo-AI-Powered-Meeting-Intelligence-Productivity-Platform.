from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import encrypt_secret
from app.database.models.user import User
from app.repositories import user_repository

#Find or create a Recallo user using verified Google identity.
async def authenticate_google_user(
    db: AsyncSession,
    claims: dict[str, Any],
    refresh_token: str | None,
):

    google_sub = claims.get("sub")
    email = claims.get("email", "").strip().lower()
    email_verified = claims.get("email_verified", False)
    display_name = claims.get("name")

    if not google_sub or not email:
        raise ValueError("Google account information is incomplete.")

    if not email_verified:
        raise ValueError("Google email address is not verified.")

    # Find the user using Google's stable account identifier.
    user = await user_repository.get_by_google_sub(
        db,
        google_sub,
    )

    # Check whether this email already belongs to a Recallo account.
    if user is None:
        user = await user_repository.get_by_email(
            db,
            email,
        )

    if user is not None:
        if user.google_sub != google_sub:
            raise ValueError("This email is already linked to another Google account.")

        user.email = email

        # Keep a name explicitly customized in ReCallo when the user
        # authorizes Google Calendar again. Use Google's name only when
        # the ReCallo profile does not already have one.
        if display_name and not user.display_name:
            user.display_name = display_name

    else:
        user = User(
            google_sub=google_sub,
            email=email,
            display_name=display_name,
            timezone="Asia/Dhaka",
        )

    # Preserve the previous refresh token if Google doesn't
    # return a new one during subsequent authorization.
    if refresh_token:
        user.google_refresh_token_encrypted = encrypt_secret(refresh_token)

    elif not user.google_refresh_token_encrypted:
        raise ValueError(
            "Google did not provide a refresh token. " "Please authorize Recallo again."
        )

    return await user_repository.save_user(
        db,
        user,
    )
