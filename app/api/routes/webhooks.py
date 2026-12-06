import hashlib
import json
import logging
import re
import secrets

from urllib.parse import urlsplit

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    status,
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.core.security import hash_secret, verify_secret

from app.database.models.user import User
from app.database.models.meeting import Meeting
from app.database.models.transcript import Transcript
from app.database.session import get_db

from app.schemas.webhooks import (
    TranscriptCompletedWebhook,
    TranscriptIngestionResponse,
    WebhookSecretResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/webhooks",
    tags=["Webhooks"],
)


# ============================================================
# HELPERS
# ============================================================


def generate_provider_fingerprint(
    provider_transcript_id: str,
) -> str:
    """
    Generate a stable fingerprint for provider-side
    transcript idempotency.
    """

    value = f"transcriptonic:{provider_transcript_id}"

    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def extract_google_meet_code(
    url: str | None,
) -> str | None:
    """
    Extract the meeting code from a Google Meet URL.

    Query parameters such as authuser are ignored.
    """

    if not url:
        return None

    parsed = urlsplit(url)

    if parsed.scheme != "https" or (parsed.hostname or "").lower() != "meet.google.com":
        return None

    parts = [item for item in parsed.path.strip("/").split("/") if item]

    if len(parts) != 1:
        return None

    meet_code = parts[0].lower()

    if not re.fullmatch(
        r"[a-z0-9]{3}-[a-z0-9]{4}-[a-z0-9]{3}",
        meet_code,
    ):
        return None

    return meet_code


async def authenticate_webhook(
    db: AsyncSession,
    supplied_secret: str | None,
) -> User:
    """
    Authenticate TranscripTonic using the user's
    previously generated webhook secret.
    """

    if not supplied_secret or len(supplied_secret) < 32 or len(supplied_secret) > 256:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook credentials.",
        )

    supplied_hash = hash_secret(supplied_secret)

    user = await db.scalar(
        select(User).where(User.transcriptonic_webhook_secret_hash == supplied_hash)
    )

    if user is None or not verify_secret(
        supplied_secret,
        user.transcriptonic_webhook_secret_hash,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook credentials.",
        )

    return user


async def find_matching_meeting(
    db: AsyncSession,
    owner_id,
    payload: TranscriptCompletedWebhook,
) -> Meeting | None:
    """
    Associate the incoming transcript with a meeting
    belonging to the authenticated webhook owner.

    Ambiguous URL matches are deliberately not guessed.
    """

    if payload.google_event_id:

        meeting = await db.scalar(
            select(Meeting).where(
                Meeting.owner_id == owner_id,
                Meeting.google_event_id == payload.google_event_id,
            )
        )

        if meeting is not None:
            return meeting

    if not payload.google_meet_url:
        return None

    requested_code = extract_google_meet_code(str(payload.google_meet_url))

    if not requested_code:
        return None

    result = await db.scalars(
        select(Meeting).where(
            Meeting.owner_id == owner_id,
            Meeting.google_meet_url.is_not(None),
        )
    )

    meetings = result.all()

    matching_meetings = [
        meeting
        for meeting in meetings
        if extract_google_meet_code(meeting.google_meet_url) == requested_code
    ]

    if len(matching_meetings) == 1:
        return matching_meetings[0]

    if len(matching_meetings) > 1:
        logger.warning(
            "Ambiguous Google Meet URL match for owner %s",
            owner_id,
        )

    return None


def build_ingestion_response(
    transcript: Transcript,
    duplicate: bool,
    provider_transcript_id: str,
) -> TranscriptIngestionResponse:

    return TranscriptIngestionResponse(
        status="duplicate" if duplicate else "accepted",
        transcript_record_id=str(transcript.id),
        provider_transcript_id=provider_transcript_id,
        duplicate=duplicate,
        meeting_matched=transcript.meeting_id is not None,
        meeting_id=(
            str(transcript.meeting_id)
            if transcript.meeting_id
            else None
        ),
        processing_status=transcript.processing_status,
    )


def ensure_same_transcript(
    existing: Transcript,
    payload: TranscriptCompletedWebhook,
) -> None:
    """
    Prevent a provider from reusing the same transcript ID
    for different transcript content.
    """

    if existing.raw_transcript != payload.transcript_text:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "The provider transcript ID was previously "
                "used for different transcript content."
            ),
        )


async def find_existing_transcript(
    db: AsyncSession,
    owner_id,
    fingerprint: str,
) -> Transcript | None:

    return await db.scalar(
        select(Transcript).where(
            Transcript.owner_id == owner_id,
            Transcript.provider_fingerprint == fingerprint,
        )
    )


# ============================================================
# WEBHOOK SECRET MANAGEMENT
# ============================================================


@router.post(
    "/transcriptonic/secret",
    response_model=WebhookSecretResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_transcriptonic_secret(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Generate or rotate the user's TranscripTonic secret.

    The plaintext secret is returned only once.
    Only its SHA-256 hash is stored in PostgreSQL.
    """

    webhook_secret = secrets.token_urlsafe(32)

    current_user.transcriptonic_webhook_secret_hash = hash_secret(webhook_secret)

    await db.commit()

    logger.info(
        "TranscripTonic webhook secret generated for user %s",
        current_user.id,
    )

    return WebhookSecretResponse(
        secret=webhook_secret,
        message=(
            "Store this secret securely in TranscripTonic. "
            "It will not be displayed again."
        ),
    )


# ============================================================
# TRANSCRIPT INGESTION
# ============================================================


@router.post(
    "/transcriptonic",
    response_model=TranscriptIngestionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def receive_transcriptonic_transcript(
    payload: TranscriptCompletedWebhook,
    db: AsyncSession = Depends(get_db),
    webhook_secret: str | None = Header(
        default=None,
        alias="X-TranscripTonic-Secret",
    ),
):
    """
    Receive a completed transcript from TranscripTonic.

    Processing includes:
    - Webhook authentication
    - Transcript validation
    - Meeting association
    - Idempotency verification
    - PostgreSQL persistence

    AI analysis is intentionally handled separately.
    """

    # 1. Authenticate the extension.
    user = await authenticate_webhook(
        db=db,
        supplied_secret=webhook_secret,
    )

    # 2. Generate a stable provider fingerprint.
    fingerprint = generate_provider_fingerprint(payload.provider_transcript_id)

    # 3. Check for an existing transcript.
    existing = await find_existing_transcript(
        db=db,
        owner_id=user.id,
        fingerprint=fingerprint,
    )

    if existing:

        ensure_same_transcript(
            existing,
            payload,
        )

        return build_ingestion_response(
            existing,
            duplicate=True,
            provider_transcript_id=payload.provider_transcript_id,
        )

    # 4. Find the corresponding Recallo meeting.
    meeting = await find_matching_meeting(
        db=db,
        owner_id=user.id,
        payload=payload,
    )

    # 5. Serialize optional chat messages.
    chat_messages_json = None

    if payload.chat_messages:

        chat_messages_json = json.dumps(
            [
                message.model_dump(
                    mode="json",
                    exclude_none=True,
                )
                for message in payload.chat_messages
            ],
            ensure_ascii=False,
        )

    # 6. Create the transcript record.
    transcript = Transcript(
        owner_id=user.id,
        meeting_id=meeting.id if meeting else None,
        provider="transcriptonic",
        provider_fingerprint=fingerprint,
        meeting_title=(meeting.title if meeting else payload.meeting_title),
        meeting_platform=payload.meeting_platform,
        started_at=payload.started_at,
        ended_at=payload.ended_at,
        raw_transcript=payload.transcript_text,
        chat_messages=chat_messages_json,
        processing_status=("pending" if meeting else "unmatched_meeting"),
    )

    db.add(transcript)

    try:
        await db.commit()
        await db.refresh(transcript)

    except IntegrityError:
        # Handle concurrent delivery of the same transcript.
        await db.rollback()

        existing = await find_existing_transcript(
            db=db,
            owner_id=user.id,
            fingerprint=fingerprint,
        )

        if existing is None:
            raise

        ensure_same_transcript(
            existing,
            payload,
        )

        return build_ingestion_response(
            existing,
            duplicate=True,
            provider_transcript_id=payload.provider_transcript_id,
        )

    logger.info(
        "Transcript ingested: transcript_id=%s owner_id=%s " "meeting_matched=%s",
        transcript.id,
        user.id,
        meeting is not None,
    )

    return build_ingestion_response(
        transcript,
        duplicate=False,
        provider_transcript_id=payload.provider_transcript_id,
    )
