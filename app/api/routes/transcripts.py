import json
from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.models.user import User
from app.database.session import get_db

from app.repositories import transcript_repository

from app.schemas.transcript import (
    TranscriptActionItemResponse,
    TranscriptDecisionResponse,
    TranscriptDetailResponse,
    TranscriptListItem,
    TranscriptListResponse,
)

router = APIRouter(
    prefix="/transcripts",
    tags=["Transcripts"],
)


@router.get(
    "",
    response_model=TranscriptListResponse,
)
async def list_transcripts(
    processing_status: (
        Literal[
            "pending",
            "unmatched_meeting",
            "processing",
            "completed",
            "failed",
        ]
        | None
    ) = Query(default=None, alias="status"),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows, total = await transcript_repository.list_owned_transcripts(
        db=db,
        owner_id=current_user.id,
        processing_status=processing_status,
        limit=limit,
        offset=offset,
    )

    items = [
        TranscriptListItem(
            id=transcript.id,
            meeting_id=transcript.meeting_id,
            meeting_title=transcript.meeting_title,
            provider=transcript.provider,
            meeting_platform=transcript.meeting_platform,
            started_at=transcript.started_at,
            ended_at=transcript.ended_at,
            processing_status=transcript.processing_status,
            processing_attempts=transcript.processing_attempts,
            processing_error=transcript.processing_error,
            received_at=transcript.received_at,
            processing_completed_at=transcript.processing_completed_at,
            summary_text=summary_text,
        )
        for transcript, summary_text in rows
    ]

    return TranscriptListResponse(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{transcript_id}",
    response_model=TranscriptDetailResponse,
)
async def get_transcript(
    transcript_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await transcript_repository.get_owned_transcript_detail(
        db=db,
        owner_id=current_user.id,
        transcript_id=transcript_id,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Transcript not found.",
        )

    transcript = result["transcript"]

    try:
        chat_messages = (
            json.loads(transcript.chat_messages) if transcript.chat_messages else []
        )
    except (TypeError, json.JSONDecodeError):
        chat_messages = []

    return TranscriptDetailResponse(
        id=transcript.id,
        meeting_id=transcript.meeting_id,
        meeting_title=transcript.meeting_title,
        provider=transcript.provider,
        meeting_platform=transcript.meeting_platform,
        started_at=transcript.started_at,
        ended_at=transcript.ended_at,
        processing_status=transcript.processing_status,
        processing_attempts=transcript.processing_attempts,
        processing_error=transcript.processing_error,
        received_at=transcript.received_at,
        processing_completed_at=transcript.processing_completed_at,
        summary_text=result["summary_text"],
        raw_transcript=transcript.raw_transcript,
        chat_messages=chat_messages,
        decisions=[
            TranscriptDecisionResponse.model_validate(item)
            for item in result["decisions"]
        ],
        action_items=[
            TranscriptActionItemResponse.model_validate(item)
            for item in result["action_items"]
        ],
    )
