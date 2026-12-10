import logging
import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.clients.google.oauth_client import (
    create_google_flow,
    verify_google_id_token,
)
from app.core.config import settings
from app.core.security import encrypt_secret, decrypt_secret
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.auth import AuthUserResponse, AuthUserUpdateRequest
from app.services.auth_service import authenticate_google_user
from app.api.dependencies import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

#Redirect the user to Google OAuth.
@router.get("/google/login")
async def google_login(request: Request):

    try:
        flow = create_google_flow()

        authorization_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent select_account",
        )

        # Store OAuth state in the signed browser session.
        request.session["oauth_state"] = state

        # Encrypt the PKCE verifier before storing it in the
        # signed (but readable) session cookie.
        if not flow.code_verifier:
            raise RuntimeError("OAuth PKCE verifier was not generated.")

        request.session["oauth_code_verifier"] = encrypt_secret(flow.code_verifier)

        return RedirectResponse(
            authorization_url,
            status_code=302,
        )

    except Exception:
        logger.exception("Unable to start Google OAuth flow.")

        raise HTTPException(
            status_code=500,
            detail="Unable to start Google authentication.",
        )

#Handle Google's OAuth callback.
@router.get("/google/callback")
async def google_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
):

    # Check whether the user cancelled authorization.
    oauth_error = request.query_params.get("error")

    if oauth_error:
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="Google authorization was cancelled or denied.",
        )

    # Retrieve and validate OAuth state.
    expected_state = request.session.pop(
        "oauth_state",
        None,
    )

    received_state = request.query_params.get("state", "")

    encrypted_verifier = request.session.pop(
        "oauth_code_verifier",
        None,
    )

    if (
        not expected_state
        or not received_state
        or not secrets.compare_digest(
            expected_state,
            received_state,
        )
    ):
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="Invalid OAuth state.",
        )

    if not encrypted_verifier:
        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="OAuth session has expired. Please try again.",
        )

    try:
        code_verifier = decrypt_secret(encrypted_verifier)

        flow = create_google_flow(
            state=expected_state,
            code_verifier=code_verifier,
        )

        # Exchange authorization code for Google tokens.
        await run_in_threadpool(
            flow.fetch_token,
            authorization_response=str(request.url),
        )

        credentials = flow.credentials

        # Verify Google's signed ID token.
        claims = await run_in_threadpool(
            verify_google_id_token,
            credentials.id_token,
        )

    except Exception:
        logger.exception("Google OAuth callback processing failed.")

        request.session.clear()

        raise HTTPException(
            status_code=400,
            detail="Google authentication could not be completed.",
        )

    try:
        user = await authenticate_google_user(
            db=db,
            claims=claims,
            refresh_token=credentials.refresh_token,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    # Create the Recallo authenticated session.
    request.session.clear()
    request.session["user_id"] = str(user.id)

    return RedirectResponse(
        url=f"{settings.frontend_origin}/?auth=success",
        status_code=303,
    )

#Retrieve the currently authenticated Recallo user.
@router.get(
    "/me",
    response_model=AuthUserResponse,
)
async def get_me(
    current_user: User = Depends(get_current_user),
):

    return AuthUserResponse(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        timezone=current_user.timezone,
        calendar_connected=bool(current_user.google_refresh_token_encrypted),
    )



@router.patch(
    "/me",
    response_model=AuthUserResponse,
)
async def update_me(
    payload: AuthUserUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least one field to update.",
        )

    for field, value in values.items():
        setattr(current_user, field, value)

    await db.commit()
    await db.refresh(current_user)

    return AuthUserResponse(
        id=current_user.id,
        email=current_user.email,
        display_name=current_user.display_name,
        timezone=current_user.timezone,
        calendar_connected=bool(current_user.google_refresh_token_encrypted),
    )


#End the Recallo user session.
@router.post("/logout")
async def logout(request: Request):

    request.session.clear()

    return {"message": "Successfully logged out."}
