import hashlib
import hmac
import time

from dataclasses import dataclass
from uuid import UUID

from app.core.config import settings

ALLOWED_APPROVED_ACTIONS = {
    "confirm_participant",
    "create_meeting_event",
}

CONTEXT_VALIDITY_SECONDS = 300


@dataclass(frozen=True)
class TrustedMCPIdentity:
    user_id: UUID
    approved_actions: frozenset[str]


def _get_secret() -> bytes:
    secret = settings.mcp_internal_shared_secret.get_secret_value()

    if len(secret) < 32:
        raise RuntimeError(
            "MCP_INTERNAL_SHARED_SECRET must contain " "at least 32 characters."
        )

    return secret.encode("utf-8")


# Sign the internal MCP user context.
def _create_signature(
    user_id: str,
    timestamp: str,
    approved_actions: str,
):

    message = f"{user_id}\n" f"{timestamp}\n" f"{approved_actions}"

    return hmac.new(
        _get_secret(),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


# Create signed headers for a trusted Recallo user.
def create_mcp_identity_headers(
    user_id: UUID,
    approved_actions: set[str] | None = None,
):

    actions = approved_actions or set()

    if not actions.issubset(ALLOWED_APPROVED_ACTIONS):
        raise ValueError("Unsupported approved MCP action.")

    user_id_value = str(user_id)
    timestamp = str(int(time.time()))

    actions_value = ",".join(sorted(actions))

    signature = _create_signature(
        user_id_value,
        timestamp,
        actions_value,
    )

    return {
        "X-Recallo-User-ID": user_id_value,
        "X-Recallo-Timestamp": timestamp,
        "X-Recallo-Approved-Actions": actions_value,
        "X-Recallo-Signature": signature,
    }


# Verify signed MCP identity headers.
def verify_mcp_identity_headers(
    headers: dict[str, str],
):

    normalized_headers = {key.lower(): value for key, value in headers.items()}

    user_id_value = normalized_headers.get("x-recallo-user-id")

    timestamp = normalized_headers.get("x-recallo-timestamp")

    actions_value = normalized_headers.get(
        "x-recallo-approved-actions",
        "",
    )

    supplied_signature = normalized_headers.get("x-recallo-signature")

    if not all(
        [
            user_id_value,
            timestamp,
            supplied_signature,
        ]
    ):
        raise PermissionError("Authenticated Recallo context is required.")

    try:
        user_id = UUID(user_id_value)
        request_timestamp = int(timestamp)

    except (ValueError, TypeError) as exc:
        raise PermissionError("Invalid Recallo identity context.") from exc

    current_time = int(time.time())

    if (
        current_time - request_timestamp > CONTEXT_VALIDITY_SECONDS
        or request_timestamp > current_time + 30
    ):
        raise PermissionError("Recallo identity context has expired.")

    actions = set(actions_value.split(",")) if actions_value else set()

    if not actions.issubset(ALLOWED_APPROVED_ACTIONS):
        raise PermissionError("Invalid approved action context.")

    expected_signature = _create_signature(
        user_id_value,
        timestamp,
        actions_value,
    )

    if not hmac.compare_digest(
        expected_signature,
        supplied_signature,
    ):
        raise PermissionError("Invalid Recallo identity signature.")

    return TrustedMCPIdentity(
        user_id=user_id,
        approved_actions=frozenset(actions),
    )
