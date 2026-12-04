import os
from typing import Any

from google_auth_oauthlib.flow import Flow

from google.auth.transport.requests import Request
from google.oauth2 import id_token

from app.core.config import settings

# Allow HTTP OAuth callbacks only during local development.
if settings.app_env == "development":
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"

GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/calendar.freebusy",
    "https://www.googleapis.com/auth/calendar.events",
]


#  Create a Google OAuth flow.
def create_google_flow(
    state: str | None = None,
    code_verifier: str | None = None,
):

    client_secret = settings.google_client_secret.get_secret_value()

    if not settings.google_client_id or not client_secret:
        raise RuntimeError("Google OAuth credentials are not configured.")

    client_config = {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.google_redirect_uri],
        }
    }

    flow = Flow.from_client_config(
        client_config,
        scopes=GOOGLE_SCOPES,
        state=state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=code_verifier is None,
    )

    flow.redirect_uri = settings.google_redirect_uri

    return flow


# Verify Google's ID token and return identity claims.
def verify_google_id_token(
    token: str,
):

    if not token:
        raise ValueError("Google ID token is missing.")

    return id_token.verify_oauth2_token(
        token,
        Request(),
        settings.google_client_id,
    )
