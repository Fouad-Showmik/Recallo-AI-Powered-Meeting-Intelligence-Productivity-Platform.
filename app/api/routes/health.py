from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import text

from app.clients.mcp.client_manager import MCPClientManager
from app.database.session import engine


router = APIRouter(tags=["Health"])


@router.api_route("/health", methods=["GET", "HEAD"])
async def health_check(request: Request):
    """Check PostgreSQL and MCP without exposing sensitive details."""

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        mcp_manager = getattr(request.app.state, "mcp_manager", None)
        if mcp_manager is not None:
            tools = await mcp_manager.list_tools()
        else:
            # In the mounted deployment, connect only after the HTTP listener
            # is serving requests. Connecting to ourselves during lifespan
            # startup would block the ASGI server from becoming ready.
            async with MCPClientManager() as temporary_manager:
                tools = await temporary_manager.list_tools()

        if request.method == "HEAD":
            return Response(status_code=200)

        return {
            "status": "healthy",
            "application": "Recallo",
            "database": "connected",
            "mcp_server": "connected",
            "available_mcp_tools": [tool.name for tool in tools],
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="One or more Recallo dependencies are unavailable.",
        ) from exc
