import asyncio
from contextlib import asynccontextmanager, suppress
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.health import router as health_router

from app.clients.mcp.client_manager import MCPClientManager
from app.core.config import settings
from app.core.logging_config import configure_logging
from app.database.session import engine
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
from app.workers.transcript_worker import run_worker
import logging

logger = logging.getLogger(__name__)

configure_logging()


session_secret = settings.session_secret_key.get_secret_value()

if not session_secret:
    raise RuntimeError(
        "SESSION_SECRET_KEY is not configured."
    )

# Manage application startup and shutdown.
@asynccontextmanager
async def lifespan(app: FastAPI):
    mcp_manager = MCPClientManager()
    transcript_worker_task: asyncio.Task[None] | None = None

    try:
        # Connect to the MCP server.
        await mcp_manager.connect()
        app.state.mcp_manager = mcp_manager

        logger.info("MCP client manager connected.")

        # Start the existing transcript background worker.
        transcript_worker_task = asyncio.create_task(
            run_worker(),
            name="recallo-transcript-worker",
        )

        app.state.transcript_worker_task = transcript_worker_task

        logger.info("Recallo transcript worker scheduled.")

        yield

    finally:
        # Stop the worker when FastAPI shuts down.
        if transcript_worker_task is not None:
            transcript_worker_task.cancel()

            with suppress(asyncio.CancelledError):
                await transcript_worker_task

        # Release application resources.
        try:
            await mcp_manager.close()
            logger.info("MCP client manager closed.")

        finally:
            await engine.dispose()
            logger.info("Database engine disposed.")


app = FastAPI(
    title=settings.app_name,
    description=("AI-powered meeting intelligence and " "productivity platform."),
    version="0.2.0",
    debug=settings.app_debug,
    lifespan=lifespan,
    swagger_ui_parameters={
        "withCredentials": True,
    },
)


# Browser session management.
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="recallo_session",
    max_age=settings.session_max_age_seconds,
    same_site=(
        "none" if settings.app_env == "production" else "lax"
    ),
    https_only=settings.app_env == "production",
)


# Frontend-backend communication.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


app.include_router(
    health_router,
    prefix=settings.api_prefix,
)

app.include_router(
    auth_router,
    prefix=settings.api_prefix,
)

app.include_router(
    participants_router,
    prefix=settings.api_prefix,
)

app.include_router(
    calendar_router,
    prefix=settings.api_prefix,
)

app.include_router(
    agent_router,
    prefix=settings.api_prefix,
)

app.include_router(
    webhooks_router,
    prefix=settings.api_prefix,
)

app.include_router(
    analytics_router,
    prefix=settings.api_prefix,
)

app.include_router(
    meetings_router,
    prefix=settings.api_prefix,
)

app.include_router(
    transcripts_router,
    prefix=settings.api_prefix,
)

app.include_router(
    action_items_router,
    prefix=settings.api_prefix,
)

app.include_router(
    meeting_memory_router,
    prefix=settings.api_prefix,
)

app.include_router(
    prompts_router,
    prefix=settings.api_prefix,
)

@app.get("/")
async def root():
    return {
        "application": "Recallo",
        "version": "0.2.0",
        "message": "Recallo API is running.",
    }
