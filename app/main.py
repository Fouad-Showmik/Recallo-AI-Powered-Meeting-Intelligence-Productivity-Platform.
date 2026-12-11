import asyncio
import hmac
import logging
from contextlib import AsyncExitStack, asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router
from app.api.routes.participants import router as participants_router
from app.api.routes.calendar import router as calendar_router
from app.api.routes.agent import router as agent_router
from app.api.routes.webhooks import router as webhooks_router
from app.api.routes.analytics import router as analytics_router
from app.api.routes.meetings import router as meetings_router
from app.api.routes.transcripts import router as transcripts_router
from app.api.routes.action_items import router as action_items_router
from app.api.routes.meeting_memory import router as meeting_memory_router
from app.api.routes.prompts import router as prompts_router

from app.clients.mcp.client_manager import MCPClientManager
from app.mcp_server.server import mcp as mcp_server, app as mcp_asgi_app
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.database.session import engine
from app.workers.transcript_worker import run_worker

logger = logging.getLogger(__name__)
configure_logging()

session_secret = settings.session_secret_key.get_secret_value()
if not session_secret:
    raise RuntimeError("SESSION_SECRET_KEY is not configured.")

if settings.app_env == "production":
    proxy_secret = settings.api_proxy_secret.get_secret_value()
    if len(proxy_secret) < 32:
        raise RuntimeError(
            "API_PROXY_SECRET must contain at least 32 characters in production."
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start the in-process MCP endpoint when deployed as one Render service."""

    mcp_manager: MCPClientManager | None = None
    transcript_worker_task: asyncio.Task[None] | None = None

    async with AsyncExitStack() as lifespan_stack:
        if settings.mcp_in_process:
            # Mounted ASGI applications do not run their own lifespan. The
            # parent FastAPI application must start the MCP session manager.
            await lifespan_stack.enter_async_context(mcp_server.session_manager.run())
            app.state.mcp_manager = None
            logger.info("MCP Streamable HTTP server started inside FastAPI.")
        else:
            # Local development keeps the separate MCP process on port 8001.
            mcp_manager = MCPClientManager()
            await mcp_manager.connect()
            app.state.mcp_manager = mcp_manager
            logger.info("MCP client manager connected.")

        try:
            transcript_worker_task = asyncio.create_task(
                run_worker(),
                name="recallo-transcript-worker",
            )
            app.state.transcript_worker_task = transcript_worker_task
            logger.info("Recallo transcript worker scheduled.")
            yield
        finally:
            if transcript_worker_task is not None:
                transcript_worker_task.cancel()
                with suppress(asyncio.CancelledError):
                    await transcript_worker_task

            if mcp_manager is not None:
                await mcp_manager.close()
                logger.info("MCP client manager closed.")

            await engine.dispose()
            logger.info("Database engine disposed.")


app = FastAPI(
    title=settings.app_name,
    description="AI-powered meeting intelligence and productivity platform.",
    version="0.2.0",
    debug=settings.app_debug,
    lifespan=lifespan,
    swagger_ui_parameters={"withCredentials": True},
)


@app.middleware("http")
async def enforce_cloudflare_origin(request: Request, call_next):
    """Reject direct Render-origin traffic; Cloudflare Pages adds the secret."""

    if settings.app_env != "production" or request.url.path == "/_origin-health":
        return await call_next(request)

    expected = settings.api_proxy_secret.get_secret_value()
    supplied = request.headers.get("x-recallo-proxy-secret", "")
    if not expected or not hmac.compare_digest(expected, supplied):
        return JSONResponse(
            status_code=403,
            content={"detail": "Requests must pass through the Recallo API gateway."},
        )

    return await call_next(request)


# Browser session management.
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="recallo_session",
    max_age=settings.session_max_age_seconds,
    same_site="none" if settings.app_env == "production" else "lax",
    https_only=settings.app_env == "production",
)


# Frontend-backend communication. The browser and API share the Cloudflare
# Pages origin; the proxy secret is added server-side by the Pages Function.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(participants_router, prefix=settings.api_prefix)
app.include_router(calendar_router, prefix=settings.api_prefix)
app.include_router(agent_router, prefix=settings.api_prefix)
app.include_router(webhooks_router, prefix=settings.api_prefix)
app.include_router(analytics_router, prefix=settings.api_prefix)
app.include_router(meetings_router, prefix=settings.api_prefix)
app.include_router(transcripts_router, prefix=settings.api_prefix)
app.include_router(action_items_router, prefix=settings.api_prefix)
app.include_router(meeting_memory_router, prefix=settings.api_prefix)
app.include_router(prompts_router, prefix=settings.api_prefix)


@app.api_route("/_origin-health", methods=["GET", "HEAD"], include_in_schema=False)
async def origin_health():
    """Minimal Render platform health probe; does not expose app details."""
    return Response(status_code=200)


@app.get("/")
async def root():
    return {
        "application": "Recallo",
        "version": "0.2.0",
        "message": "Recallo API is running.",
    }


# Mount last: Mount("/") catches unmatched paths. The MCP sub-app exposes
# its Streamable HTTP endpoint at /mcp. Local development uses port 8001.
if settings.mcp_in_process:
    app.mount("/", mcp_asgi_app, name="mcp")
