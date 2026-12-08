import asyncio
import logging

from app.core.config import settings
from app.database.session import AsyncSessionLocal, engine
from app.repositories.transcript_repository import (
    claim_transcript_batch,
    mark_transcript_failed,
)
from app.services.transcript_service import process_transcript

logger = logging.getLogger(__name__)


async def process_claimed_transcript(transcript_id) -> None:
    """Run the post-meeting graph for a transcript already claimed by a worker."""

    try:
        async with AsyncSessionLocal() as db:
            result = await process_transcript(
                db=db,
                transcript_id=transcript_id,
                already_claimed=True,
            )

        status = result.get("status", "failed")

        if status == "completed":
            logger.info(
                "Transcript processing completed: %s",
                transcript_id,
            )
        else:
            logger.warning(
                "Transcript processing finished with status=%s: %s; error=%s",
                status,
                transcript_id,
                result.get("error_message"),
            )

    except Exception as exc:
        logger.exception(
            "Unexpected worker error for transcript %s",
            transcript_id,
        )

        # Use a fresh session because the graph's session may have failed.
        try:
            async with AsyncSessionLocal() as db:
                await mark_transcript_failed(
                    db=db,
                    transcript_id=transcript_id,
                    error_message=(f"Unexpected background worker error: {exc}"),
                )
        except Exception:
            logger.exception(
                "Could not record worker failure for transcript %s",
                transcript_id,
            )


async def run_worker_once() -> int:
    """
    Claim and process one eligible transcript.

    Returns the number of jobs claimed.
    """

    async with AsyncSessionLocal() as db:
        transcript_ids = await claim_transcript_batch(
            db=db,
            batch_size=1,
            stale_after_seconds=(settings.transcript_worker_stale_after_seconds),
        )

    for transcript_id in transcript_ids:
        await process_claimed_transcript(transcript_id)

    return len(transcript_ids)


async def run_worker() -> None:
    """Continuously poll PostgreSQL for eligible transcript jobs."""

    logger.info("Recallo transcript worker started.")

    while True:
        try:
            jobs_processed = await run_worker_once()

            if jobs_processed == 0:
                await asyncio.sleep(settings.transcript_worker_poll_seconds)

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception("Transcript worker polling cycle failed.")

            await asyncio.sleep(settings.transcript_worker_poll_seconds)


async def main() -> None:
    try:
        await run_worker()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format=("%(asctime)s | %(levelname)s | " "%(name)s | %(message)s"),
    )

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Transcript worker stopped.")
