from mcp.server.mcpserver import Context
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.mcp_auth import (
    TrustedMCPIdentity,
    verify_mcp_identity_headers,
)
from app.database.models.user import User


# Verify MCP identity context and retrieve the Recallo user.
async def get_authenticated_mcp_user(
    ctx: Context,
    db: AsyncSession,
):

    if not ctx.headers:
        raise PermissionError("Authenticated Recallo context is required.")

    identity = verify_mcp_identity_headers(dict(ctx.headers))

    user = await db.get(
        User,
        identity.user_id,
    )

    if user is None:
        raise PermissionError("Recallo user account was not found.")

    return user, identity


# Ensure an operation has an approval grant
# from the trusted application backend.
def require_approved_action(
    identity: TrustedMCPIdentity,
    action: str,
):

    if action not in identity.approved_actions:
        raise PermissionError(f"'{action}' requires explicit user approval.")
