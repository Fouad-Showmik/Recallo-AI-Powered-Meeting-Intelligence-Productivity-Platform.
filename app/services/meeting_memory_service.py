import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.openai_client import create_openai_embeddings
from app.repositories.meeting_memory_repository import (
    search_transcript_chunks,
)

logger = logging.getLogger(__name__)


async def search_meeting_memory(
    db: AsyncSession,
    owner_id: UUID,
    query: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Generate a query embedding and search the user's meeting memory."""

    normalized_query = query.strip()

    if not normalized_query:
        raise ValueError("Search query cannot be empty.")

    if len(normalized_query) > 2000:
        raise ValueError("Search query cannot exceed 2000 characters.")

    if not 1 <= limit <= 10:
        raise ValueError("Search limit must be between 1 and 10.")

    embeddings = await create_openai_embeddings([normalized_query])

    if len(embeddings) != 1:
        raise RuntimeError("Could not generate the query embedding.")

    query_embedding = embeddings[0]

    logger.info(
        "Searching meeting memory for user %s.",
        owner_id,
    )

    return await search_transcript_chunks(
        db=db,
        owner_id=owner_id,
        query_embedding=query_embedding,
        limit=limit,
    )
