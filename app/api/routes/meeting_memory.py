import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.meeting_memory import (
    MeetingMemorySearchRequest,
    MeetingMemorySearchResponse,
    MeetingMemoryResult,
)
from app.services.meeting_memory_service import search_meeting_memory

router = APIRouter(prefix="/meeting-memory", tags=["Meeting Memory"])
logger = logging.getLogger(__name__)


@router.post("/search", response_model=MeetingMemorySearchResponse)
async def search_memory(
    payload: MeetingMemorySearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        results = await search_meeting_memory(
            db=db,
            owner_id=current_user.id,
            query=payload.query,
            limit=payload.limit,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except Exception:
        logger.exception("Meeting memory search failed for user %s.", current_user.id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Meeting memory search is temporarily unavailable.",
        ) from exc

    return MeetingMemorySearchResponse(
        query=payload.query.strip(),
        total=len(results),
        results=[MeetingMemoryResult(**result) for result in results],
    )
