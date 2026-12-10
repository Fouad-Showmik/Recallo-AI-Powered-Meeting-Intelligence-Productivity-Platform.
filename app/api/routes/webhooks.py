import hashlib
import json
import logging
import re
from datetime import datetime, timedelta, timezone
import secrets
from zoneinfo import ZoneInfo

from app.core.config import settings
from urllib.parse import urlsplit

from fastapi import (
    APIRouter,
    Depends,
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
    WebhookConfigurationStatus,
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
    payload: TranscriptCompletedWebhook,
    started_at: datetime,
    ended_at: datetime,
) -> str:
    """
    TranscripTonic does not provide a transcript ID.
    Derive an idempotency fingerprint from normalized content.
    """

    fingerprint_data = {
        "meeting_software": payload.meeting_software.strip().casefold(),
        "meeting_title": normalize_meeting_title(
            payload.meeting_title
        ),
        "started_at": started_at.isoformat(),
        "ended_at": ended_at.isoformat(),
        "transcript": payload.to_transcript_text(),
        "chat_messages": payload.to_chat_message_records(),
    }

    canonical_data = json.dumps(
        fingerprint_data,
        sort_keys=True,
        ensure_ascii=False,
        default=str,
    )

    return hashlib.sha256(
        canonical_data.encode("utf-8")
    ).hexdigest()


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

def parse_transcriptonic_timestamp(
    value: str,
    user_timezone: str,
) -> datetime:
    """
    Parse TranscripTonic simple and advanced timestamps.

    Naive timestamps from Simple format are interpreted
    using the authenticated Recallo user's timezone.
    """

    try:
        parsed = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except ValueError:
        try:
            parsed = datetime.strptime(
                value,
                "%m/%d/%Y, %I:%M %p",
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid TranscripTonic timestamp.",
            ) from exc

    if parsed.tzinfo is None:
        try:
            parsed = parsed.replace(
                tzinfo=ZoneInfo(user_timezone)
            )
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail="Invalid account timezone.",
            ) from exc

    return parsed.astimezone(timezone.utc)


def normalize_meeting_title(value: str) -> str:
    return " ".join(value.casefold().split())

#============================================================
def normalize_meeting_match_title(value: str) -> str:
    normalized = " ".join(value.casefold().split())

    # Remove the prefix added by TranscripTonic.
    normalized = re.sub(
        r"^meet\s*[-–—]\s*",
        "",
        normalized,
        count=1,
    )

    return normalized


# def generate_provider_fingerprint(
#     payload: TranscriptCompletedWebhook,
#     started_at: datetime,
#     ended_at: datetime,
# ) -> str:
#     """
#     TranscripTonic does not provide a transcript ID.
#     Derive an idempotency fingerprint from normalized content.
#     """

#     fingerprint_data = {
#         "meeting_software": payload.meeting_software.strip().casefold(),
#         "meeting_title": normalize_meeting_title(payload.meeting_title),
#         "started_at": started_at.isoformat(),
#         "ended_at": ended_at.isoformat(),
#         "transcript": payload.to_transcript_text(),
#         "chat_messages": payload.to_chat_message_records(),
#     }

#     canonical_data = json.dumps(
#         fingerprint_data,
#         sort_keys=True,
#         ensure_ascii=False,
#     )

#     return hashlib.sha256(
#         canonical_data.encode("utf-8")
#     ).hexdigest()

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
    started_at: datetime,
) -> Meeting | None:

    if payload.google_event_id:

        meeting = await db.scalar(
            select(Meeting).where(
                Meeting.owner_id == owner_id,
                Meeting.google_event_id == payload.google_event_id,
            )
        )

        if meeting:
            return meeting

    if payload.google_meet_url:

        requested_code = extract_google_meet_code(
            payload.google_meet_url
        )

        if requested_code:

            result = await db.scalars(
                select(Meeting).where(
                    Meeting.owner_id == owner_id,
                    Meeting.google_meet_url.is_not(None),
                )
            )

            matching = [
                meeting
                for meeting in result.all()
                if extract_google_meet_code(
                    meeting.google_meet_url
                ) == requested_code
            ]

            if len(matching) == 1:
                return matching[0]

            if len(matching) > 1:
                return None

    # TranscripTonic's supplied payload has no event ID or Meet URL.
    # Match by exact normalized title and nearby start time.

    tolerance = timedelta(minutes=15)

    candidates = await db.scalars(
        select(Meeting).where(
            Meeting.owner_id == owner_id,
            Meeting.start_at >= started_at - tolerance,
            Meeting.start_at <= started_at + tolerance,
        )
    )

    requested_title = normalize_meeting_match_title(
        payload.meeting_title
    )

    matching = [
        meeting
        for meeting in candidates.all()
        if normalize_meeting_match_title(meeting.title) == requested_title
    ]

    if len(matching) == 1:
        return matching[0]

    if len(matching) > 1:
        logger.warning(
            "Ambiguous TranscripTonic meeting match for owner %s",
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

    if existing.raw_transcript != payload.to_transcript_text():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Transcript content does not match the existing record.",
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

@router.get(
    "/transcriptonic/status",
    response_model=WebhookConfigurationStatus,
)
async def get_transcriptonic_status(
    current_user: User = Depends(get_current_user),
):
    return WebhookConfigurationStatus(
        configured=bool(
            current_user.transcriptonic_webhook_secret_hash
        ),
        endpoint_path=(
            f"{settings.api_prefix}/webhooks/transcriptonic/"
            "{webhook_token}"
        ),
        authentication=(
            "Unique URL token. No custom HTTP header required."
        ),
    )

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
    Generate or rotate the user's TranscripTonic webhook secret.

    The plaintext secret is returned only once.
    Only its hash is stored in PostgreSQL.
    """

    webhook_secret = secrets.token_urlsafe(32)

    current_user.transcriptonic_webhook_secret_hash = (
        hash_secret(webhook_secret)
    )

    await db.commit()

    logger.info(
        "TranscripTonic webhook secret generated for user %s",
        current_user.id,
    )

    return WebhookSecretResponse(
        secret=webhook_secret,
        message=(
            "Store this secret securely. "
            "It will not be displayed again."
        ),
    )

# ============================================================
# TRANSCRIPT INGESTION
# ============================================================


@router.post(
    "/transcriptonic/{webhook_token}",
    response_model=TranscriptIngestionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def receive_transcriptonic_transcript(
    webhook_token: str,
    payload: TranscriptCompletedWebhook,
    db: AsyncSession = Depends(get_db),
):
    """
    Receive Simple or Advanced TranscripTonic payloads.

    The unique URL token authenticates the Recallo account.
    """

    # 1. Authenticate the webhook owner.
    user = await authenticate_webhook(
        db=db,
        supplied_secret=webhook_token,
    )

    # 2. Normalize timestamps using the account timezone.
    started_at = parse_transcriptonic_timestamp(
        payload.meeting_start_timestamp,
        user.timezone,
    )

    ended_at = parse_transcriptonic_timestamp(
        payload.meeting_end_timestamp,
        user.timezone,
    )

    if ended_at <= started_at:
        raise HTTPException(
            status_code=422,
            detail="Transcript end time must be after start time.",
        )

    # 3. Normalize transcript and chat data.
    transcript_text = payload.to_transcript_text()

    if not transcript_text.strip():
        raise HTTPException(
            status_code=422,
            detail="Transcript content cannot be empty.",
        )

    chat_messages = payload.to_chat_message_records()

    chat_messages_json = (
        json.dumps(
            chat_messages,
            ensure_ascii=False,
        )
        if chat_messages
        else None
    )

    # 4. Generate an idempotency fingerprint.
    fingerprint = generate_provider_fingerprint(
        payload=payload,
        started_at=started_at,
        ended_at=ended_at,
    )

    provider_transcript_id = (
        payload.provider_transcript_id
        or f"sha256:{fingerprint}"
    )

    # 5. Check whether this transcript was already received.
    existing = await find_existing_transcript(
        db=db,
        owner_id=user.id,
        fingerprint=fingerprint,
    )

    if existing:
        # Retry meeting association for previously unmatched transcripts.
        if existing.meeting_id is None:
            meeting = await find_matching_meeting(
                db=db,
                owner_id=user.id,
                payload=payload,
                started_at=started_at,
            )

            if meeting is not None:
                existing.meeting_id = meeting.id
                existing.meeting_title = meeting.title
                existing.processing_status = "pending"

                try:
                    await db.commit()
                    await db.refresh(existing)
                except IntegrityError:
                    await db.rollback()
                    logger.warning(
                        "Failed to update existing transcript %s "
                        "with matched meeting %s",
                        existing.id,
                        meeting.id,
                    )


        return build_ingestion_response(
            existing,
            duplicate=True,
            provider_transcript_id=provider_transcript_id,
        )

    # 6. Associate with an existing Recallo meeting.
    meeting = await find_matching_meeting(
        db=db,
        owner_id=user.id,
        payload=payload,
        started_at=started_at,
    )

    # 7. Save the transcript.
    platform = (
        payload.meeting_software
        .strip()
        .lower()
        .replace(" ", "_")
    )

    transcript = Transcript(
        owner_id=user.id,
        meeting_id=meeting.id if meeting else None,
        provider="transcriptonic",
        provider_fingerprint=fingerprint,
        meeting_title=(
            meeting.title if meeting else payload.meeting_title
        ),
        meeting_platform=platform,
        started_at=started_at,
        ended_at=ended_at,
        raw_transcript=transcript_text,
        chat_messages=chat_messages_json,
        processing_status=(
            "pending" if meeting else "unmatched_meeting"
        ),
    )

    db.add(transcript)

    try:
        await db.commit()
        await db.refresh(transcript)

    except IntegrityError:
        await db.rollback()

        existing = await find_existing_transcript(
            db=db,
            owner_id=user.id,
            fingerprint=fingerprint,
        )

        if existing is None:
            raise

        return build_ingestion_response(
            existing,
            duplicate=True,
            provider_transcript_id=provider_transcript_id,
        )

    logger.info(
        "TranscripTonic transcript received: "
        "transcript_id=%s meeting_matched=%s",
        transcript.id,
        meeting is not None,
    )

    return build_ingestion_response(
        transcript,
        duplicate=False,
        provider_transcript_id=provider_transcript_id,
    )
