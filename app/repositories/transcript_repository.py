from datetime import date, datetime, timedelta, timezone
from math import isfinite
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.intelligence import (
    ActionItem,
    MeetingDecision,
    MeetingSummary,
    TranscriptChunk,
)
from app.database.models.meeting import Meeting
from app.database.models.transcript import Transcript
from app.schemas.transcript import MeetingIntelligenceExtraction



MAX_PROCESSING_ATTEMPTS = 5

RETRY_DELAYS = (
    timedelta(minutes=1),
    timedelta(minutes=5),
    timedelta(minutes=15),
    timedelta(hours=1),
)


def get_retry_delay(attempts: int) -> timedelta | None:
    """Return the retry delay, or None when attempts are exhausted."""

    if attempts >= MAX_PROCESSING_ATTEMPTS:
        return None

    return RETRY_DELAYS[max(0, attempts - 1)]


async def get_transcript_by_id(
    db: AsyncSession,
    transcript_id: UUID,
) -> Transcript | None:
    """Retrieve a transcript using its database ID."""

    return await db.scalar(select(Transcript).where(Transcript.id == transcript_id))


async def claim_transcript_for_processing(
    db: AsyncSession,
    transcript_id: UUID,
) -> Transcript | None:
    """Atomically claim a matched transcript for processing."""

    try:
        result = await db.execute(
            update(Transcript)
            .where(
                Transcript.id == transcript_id,
                Transcript.meeting_id.is_not(None),
                Transcript.processing_status.in_(["pending", "failed"]),
                Transcript.processing_attempts < MAX_PROCESSING_ATTEMPTS,
                or_(
                    Transcript.next_retry_at.is_(None),
                    Transcript.next_retry_at <= func.now(),
                ),
            )
            .values(
                processing_status="processing",
                processing_attempts=Transcript.processing_attempts + 1,
                processing_started_at=func.now(),
                processing_completed_at=None,
                next_retry_at=None,
                processing_error=None,
            )
            .returning(Transcript.id)
        )

        claimed_id = result.scalar_one_or_none()
        await db.commit()

        if claimed_id is None:
            return None

        return await get_transcript_by_id(db, claimed_id)

    except Exception:
        await db.rollback()
        raise

async def claim_transcript_batch(
    db: AsyncSession,
    batch_size: int = 1,
    stale_after_seconds: int = 1800,
) -> list[UUID]:
    """
    Recover stale processing jobs and atomically claim due transcripts.

    SKIP LOCKED allows multiple worker processes to consume
    the same PostgreSQL queue without claiming the same job.
    """

    now = datetime.now(timezone.utc)
    stale_cutoff = now - timedelta(seconds=stale_after_seconds)

    try:
        # 1. Recover jobs abandoned by a stopped or crashed worker.
        stale_result = await db.scalars(
            select(Transcript)
            .where(
                Transcript.processing_status == "processing",
                Transcript.processing_started_at.is_not(None),
                Transcript.processing_started_at <= stale_cutoff,
            )
            .order_by(Transcript.processing_started_at.asc())
            .limit(20)
            .with_for_update(skip_locked=True)
        )

        stale_transcripts = stale_result.all()

        for transcript in stale_transcripts:
            retry_delay = get_retry_delay(
                transcript.processing_attempts
            )

            transcript.processing_status = "failed"
            transcript.processing_error = (
                "Processing lease expired before the job completed."
            )
            transcript.next_retry_at = (
                now + retry_delay
                if retry_delay is not None
                else None
            )

        await db.flush()

        # 2. Lock due transcripts. Other workers skip locked rows.
        result = await db.scalars(
            select(Transcript)
            .where(
                Transcript.meeting_id.is_not(None),
                Transcript.processing_status.in_(["pending", "failed"]),
                Transcript.processing_attempts < MAX_PROCESSING_ATTEMPTS,
                or_(
                    Transcript.next_retry_at.is_(None),
                    Transcript.next_retry_at <= now,
                ),
            )
            .order_by(Transcript.received_at.asc())
            .limit(max(1, batch_size))
            .with_for_update(skip_locked=True)
        )

        transcripts = result.all()

        # 3. Claim all selected jobs in this transaction.
        claimed_ids: list[UUID] = []

        for transcript in transcripts:
            transcript.processing_status = "processing"
            transcript.processing_attempts += 1
            transcript.processing_started_at = now
            transcript.processing_completed_at = None
            transcript.next_retry_at = None
            transcript.processing_error = None

            claimed_ids.append(transcript.id)

        await db.commit()

        return claimed_ids

    except Exception:
        await db.rollback()
        raise


async def mark_transcript_failed(
    db: AsyncSession,
    transcript_id: UUID,
    error_message: str | None = None,
) -> None:
    """Mark processing as failed and schedule a retry when attempts remain."""

    try:
        # Ensure the session is usable before recording the failure.
        await db.rollback()

        transcript = await db.scalar(
            select(Transcript)
            .where(Transcript.id == transcript_id)
            .with_for_update()
        )

        if transcript is None or transcript.processing_status != "processing":
            await db.commit()
            return

        attempts = transcript.processing_attempts
        retry_delay = get_retry_delay(attempts)

        transcript.processing_status = "failed"
        transcript.processing_error = (
            (error_message or "Processing failed.")[:2000]
        )
        transcript.next_retry_at = (
            datetime.now(timezone.utc) + retry_delay
            if retry_delay is not None
            else None
        )

        await db.commit()

    except Exception:
        await db.rollback()
        raise


def build_summary_text(
    intelligence: MeetingIntelligenceExtraction,
) -> str:
    """Combine the summary and key discussion points."""

    summary_text = intelligence.summary.strip()

    if intelligence.key_points:
        points = "\n".join(f"- {point}" for point in intelligence.key_points)

        summary_text += "\n\nKey Discussion Points:\n" f"{points}"

    return summary_text


async def save_meeting_intelligence(
    db: AsyncSession,
    transcript_id: UUID,
    intelligence: MeetingIntelligenceExtraction,
    chunks: list[dict[str, Any]] | None = None,
) -> None:
    """
    Persist meeting intelligence and transcript embeddings
    atomically in one database transaction.

    Synchronizes chunks by their index so retries or
    regenerated embeddings do not create duplicate records.
    """

    chunks = chunks or []

    try:
        # 1. Lock the transcript.
        transcript = await db.scalar(
            select(Transcript).where(Transcript.id == transcript_id).with_for_update()
        )

        if transcript is None:
            raise LookupError("Transcript not found.")

        if transcript.processing_status != "processing":
            raise ValueError("Transcript is not currently being processed.")

        if transcript.meeting_id is None:
            raise ValueError("Transcript has no associated meeting.")

        # 2. Lock the associated meeting.
        meeting = await db.scalar(
            select(Meeting).where(Meeting.id == transcript.meeting_id).with_for_update()
        )

        if meeting is None:
            raise LookupError("Associated meeting was not found.")

        # 3. Save or update the meeting summary.
        summary_text = build_summary_text(intelligence)

        existing_summary = await db.scalar(
            select(MeetingSummary)
            .where(MeetingSummary.meeting_id == meeting.id)
            .with_for_update()
        )

        if existing_summary:
            existing_summary.summary_text = summary_text
        else:
            db.add(
                MeetingSummary(
                    meeting_id=meeting.id,
                    summary_text=summary_text,
                )
            )

        # 4. Save decisions without exact duplicates.
        existing_decisions = set(
            (
                await db.scalars(
                    select(MeetingDecision.decision_text).where(
                        MeetingDecision.meeting_id == meeting.id
                    )
                )
            ).all()
        )

        for decision in intelligence.decisions:
            decision_text = decision.decision_text.strip()

            if not decision_text:
                continue

            if decision_text in existing_decisions:
                continue

            db.add(
                MeetingDecision(
                    meeting_id=meeting.id,
                    decision_text=decision_text,
                )
            )

            existing_decisions.add(decision_text)

        # 5. Save action items without exact duplicates.
        existing_action_items = (
            await db.scalars(
                select(ActionItem).where(ActionItem.meeting_id == meeting.id)
            )
        ).all()

        existing_action_keys = {
            (
                item.description.strip(),
                item.assignee_name,
                item.assignee_email,
                item.due_date,
            )
            for item in existing_action_items
        }

        for action in intelligence.action_items:
            description = action.description.strip()

            if not description:
                continue

            if not 0 <= action.confidence <= 1:
                raise ValueError("Action item confidence must be between 0 and 1.")

            due_date = date.fromisoformat(action.due_date) if action.due_date else None

            action_key = (
                description,
                action.assignee_name,
                action.assignee_email,
                due_date,
            )

            if action_key in existing_action_keys:
                continue

            db.add(
                ActionItem(
                    meeting_id=meeting.id,
                    description=description,
                    assignee_name=action.assignee_name,
                    assignee_email=action.assignee_email,
                    due_date=due_date,
                    status="open",
                    confidence=action.confidence,
                )
            )

            existing_action_keys.add(action_key)

        # 6. Synchronize transcript chunks and embeddings.
        existing_chunks = (
            await db.scalars(
                select(TranscriptChunk)
                .where(TranscriptChunk.transcript_id == transcript.id)
                .with_for_update()
            )
        ).all()

        existing_chunks_by_index = {
            chunk.chunk_index: chunk for chunk in existing_chunks
        }

        incoming_indexes: set[int] = set()

        for chunk_data in chunks:
            chunk_index = chunk_data["chunk_index"]
            content = chunk_data["content"].strip()
            embedding = chunk_data["embedding"]

            if not isinstance(chunk_index, int) or chunk_index < 0:
                raise ValueError("Invalid transcript chunk index.")

            if chunk_index in incoming_indexes:
                raise ValueError("Duplicate transcript chunk index.")

            if not content:
                raise ValueError("Transcript chunk cannot be empty.")

            if len(embedding) != 1536:
                raise ValueError("Transcript embedding must contain 1536 dimensions.")

            embedding = [float(value) for value in embedding]

            if not all(isfinite(value) for value in embedding):
                raise ValueError("Transcript embedding contains invalid values.")

            incoming_indexes.add(chunk_index)

            existing_chunk = existing_chunks_by_index.get(chunk_index)

            if existing_chunk:
                existing_chunk.content = content
                existing_chunk.embedding = embedding
            else:
                db.add(
                    TranscriptChunk(
                        transcript_id=transcript.id,
                        chunk_index=chunk_index,
                        content=content,
                        embedding=embedding,
                    )
                )

        # Remove stale chunks if the transcript was reprocessed
        # with a different chunking configuration.
        stale_indexes = set(existing_chunks_by_index) - incoming_indexes

        if stale_indexes:
            await db.execute(
                delete(TranscriptChunk).where(
                    TranscriptChunk.transcript_id == transcript.id,
                    TranscriptChunk.chunk_index.in_(stale_indexes),
                ),
                execution_options={"synchronize_session": False},
            )

        # 7. Mark the entire processing operation complete.
        transcript.processing_status = "completed"
        transcript.processing_completed_at = datetime.now(timezone.utc)
        transcript.next_retry_at = None
        transcript.processing_error = None

        await db.commit()

    except Exception:
        await db.rollback()
        raise

async def list_owned_transcripts(
    db: AsyncSession,
    owner_id: UUID,
    processing_status: str | None = None,
    limit: int = 25,
    offset: int = 0,
):
    """List the authenticated user's transcripts with their summaries."""

    filters = [Transcript.owner_id == owner_id]

    if processing_status:
        filters.append(
            Transcript.processing_status == processing_status
        )

    total = int(
        await db.scalar(
            select(func.count(Transcript.id)).where(*filters)
        ) or 0
    )

    result = await db.execute(
        select(
            Transcript,
            MeetingSummary.summary_text,
        )
        .outerjoin(
            MeetingSummary,
            MeetingSummary.meeting_id == Transcript.meeting_id,
        )
        .where(*filters)
        .order_by(Transcript.received_at.desc())
        .offset(offset)
        .limit(limit)
    )

    return result.all(), total


async def get_owned_transcript_detail(
    db: AsyncSession,
    owner_id: UUID,
    transcript_id: UUID,
):
    """Retrieve transcript details and associated intelligence."""

    result = await db.execute(
        select(
            Transcript,
            MeetingSummary.summary_text,
        )
        .outerjoin(
            MeetingSummary,
            MeetingSummary.meeting_id == Transcript.meeting_id,
        )
        .where(
            Transcript.id == transcript_id,
            Transcript.owner_id == owner_id,
        )
    )

    row = result.first()

    if row is None:
        return None

    transcript, summary_text = row

    decisions = []
    action_items = []

    if transcript.meeting_id is not None:

        decisions = list(
            (
                await db.scalars(
                    select(MeetingDecision)
                    .where(
                        MeetingDecision.meeting_id
                        == transcript.meeting_id
                    )
                    .order_by(MeetingDecision.created_at.asc())
                )
            ).all()
        )

        action_items = list(
            (
                await db.scalars(
                    select(ActionItem)
                    .where(
                        ActionItem.meeting_id
                        == transcript.meeting_id
                    )
                    .order_by(ActionItem.created_at.asc())
                )
            ).all()
        )

    return {
        "transcript": transcript,
        "summary_text": summary_text,
        "decisions": decisions,
        "action_items": action_items,
    }