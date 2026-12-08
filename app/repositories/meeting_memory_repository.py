from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.intelligence import TranscriptChunk
from app.database.models.meeting import Meeting
from app.database.models.transcript import Transcript


async def search_transcript_chunks(
    db: AsyncSession,
    owner_id: UUID,
    query_embedding: list[float],
    limit: int = 5,
) -> list[dict[str, Any]]:
    """
    Retrieve the most relevant transcript chunks belonging
    to one authenticated Recallo user.
    """

    if len(query_embedding) != 1536:
        raise ValueError("Query embedding must contain 1536 dimensions.")

    if not 1 <= limit <= 10:
        raise ValueError("Search limit must be between 1 and 10.")

    cosine_distance = TranscriptChunk.embedding.cosine_distance(query_embedding)

    statement = (
        select(
            TranscriptChunk.id.label("chunk_id"),
            Transcript.id.label("transcript_id"),
            Meeting.id.label("meeting_id"),
            Meeting.title.label("meeting_title"),
            Meeting.start_at.label("meeting_start_at"),
            TranscriptChunk.chunk_index.label("chunk_index"),
            TranscriptChunk.content.label("content"),
            cosine_distance.label("cosine_distance"),
        )
        .join(
            Transcript,
            Transcript.id == TranscriptChunk.transcript_id,
        )
        .join(
            Meeting,
            Meeting.id == Transcript.meeting_id,
        )
        .where(
            Transcript.owner_id == owner_id,
            Meeting.owner_id == owner_id,
            Transcript.processing_status == "completed",
            TranscriptChunk.embedding.is_not(None),
        )
        .order_by(cosine_distance.asc())
        .limit(limit)
    )

    result = await db.execute(statement)
    rows = result.mappings().all()

    return [
        {
            "chunk_id": str(row["chunk_id"]),
            "transcript_id": str(row["transcript_id"]),
            "meeting_id": str(row["meeting_id"]),
            "meeting_title": row["meeting_title"],
            "meeting_start_at": (
                row["meeting_start_at"].isoformat() if row["meeting_start_at"] else None
            ),
            "chunk_index": row["chunk_index"],
            "content": row["content"],
            "cosine_similarity": round(
                1.0 - float(row["cosine_distance"]),
                4,
            ),
        }
        for row in rows
    ]
