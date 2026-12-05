from contextlib import asynccontextmanager

from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

from app.agents.graph import build_recallo_graph
from app.core.config import settings


def get_checkpoint_database_url() -> str:
    """
    Convert the existing SQLAlchemy asyncpg URL
    into a connection URL accepted by Psycopg.
    """

    database_url = settings.database_url

    if database_url.startswith("postgresql+asyncpg://"):
        return database_url.replace(
            "postgresql+asyncpg://",
            "postgresql://",
            1,
        )

    if database_url.startswith("postgres://"):
        return database_url.replace(
            "postgres://",
            "postgresql://",
            1,
        )

    if database_url.startswith("postgresql://"):
        return database_url

    raise ValueError("Unsupported PostgreSQL connection URL.")


@asynccontextmanager
async def recallo_graph_context():
    """
    Maintain a PostgreSQL checkpoint connection
    for the lifetime of the FastAPI application.
    """

    database_url = get_checkpoint_database_url()

    async with AsyncPostgresSaver.from_conn_string(database_url) as checkpointer:

        # Create checkpoint tables if they do not exist.
        await checkpointer.setup()

        graph = build_recallo_graph(
            checkpointer=checkpointer,
        )

        yield graph
