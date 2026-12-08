
import logging
from typing import Any

from app.clients.openai_client import create_openai_embeddings
from app.core.config import settings
from app.utils.transcript_utils import chunk_transcript


logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 64


async def generate_transcript_embeddings(
    transcript_text: str,
    *,
    max_chars: int = 3000,
    overlap_chars: int = 300,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> list[dict[str, Any]]:
    """
    Split a transcript into chunks and generate embeddings.

    Returns:
        A list containing:
        - chunk_index
        - content
        - embedding
    """

    if batch_size <= 0:
        raise ValueError("batch_size must be positive.")

    if settings.embedding_dimensions != 1536:
        raise ValueError(
            "Configured embedding dimensions do not match "
            "the current TranscriptChunk database model."
        )

    chunks = chunk_transcript(
        transcript_text,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )

    if not chunks:
        return []

    embedded_chunks: list[dict[str, Any]] = []

    logger.info(
        "Generating embeddings for %s transcript chunks.",
        len(chunks),
    )

    # Process chunks in batches to avoid excessively large requests.
    for batch_start in range(0, len(chunks), batch_size):
        batch = chunks[batch_start:batch_start + batch_size]

        embeddings = await create_openai_embeddings(batch)

        if len(embeddings) != len(batch):
            raise RuntimeError(
                "Embedding count does not match transcript chunk count."
            )

        for offset, (content, embedding) in enumerate(
            zip(batch, embeddings, strict=True)
        ):
            if len(embedding) != settings.embedding_dimensions:
                raise RuntimeError(
                    "Generated embedding has an unexpected dimension."
                )

            embedded_chunks.append({
                "chunk_index": batch_start + offset,
                "content": content,
                "embedding": embedding,
            })

    logger.info(
        "Successfully generated %s transcript embeddings.",
        len(embedded_chunks),
    )

    return embedded_chunks
