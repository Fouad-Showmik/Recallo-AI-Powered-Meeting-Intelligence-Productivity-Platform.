from uuid import UUID

from email_validator import validate_email, EmailNotValidError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.participant import Participant
from app.repositories import participant_repository
from app.services.participant_group_service import participant_group_service

#Business logic for Recallo's Participant Directory.
class ParticipantService:

    #Validate and normalize an email address.
    @staticmethod
    def normalize_email(email: str):

        try:
            validated = validate_email(
                email,
                check_deliverability=False,
            )

            return validated.normalized.lower()

        except EmailNotValidError as exc:
            raise ValueError(
                "Please provide a valid participant email address."
            ) from exc

    # Convert a participant model into a response dictionary.
    @staticmethod
    def serialize_participant(
        participant: Participant,
    ):

        return {
            "id": str(participant.id),
            "display_name": participant.display_name,
            "email": participant.email,
            "source": participant.source,
        }

    async def resolve_participant(
        self,
        db: AsyncSession,
        owner_id: UUID,
        display_name: str | None = None,
        email: str | None = None,
    ) -> dict:
        """
        Identify a participant using the following order:

        1. Search Participant Directory.
        2. Search previous calendar attendees.
        3. Request participant email if no match exists.
        """

        name = (display_name or "").strip()

        if not name and not email:
            raise ValueError(
                "Provide a participant name or email address."
            )

        # STEP 1: If email is already provided, search the directory.
        if email:
            normalized_email = self.normalize_email(email)

            existing = await participant_repository.get_by_email(
                db,
                owner_id,
                normalized_email,
            )

            if existing:
                return {
                    "status": "found",
                    "source": "directory",
                    "participant": self.serialize_participant(
                        existing
                    ),
                }

            # New email requires confirmation before saving.
            return {
                "status": "confirmation_required",
                "source": "user_provided",
                "candidate": {
                    "display_name": name or normalized_email.split("@")[0],
                    "email": normalized_email,
                },
                "message": (
                    "Please confirm that this is the correct participant "
                    "before saving them to your directory."
                ),
            }

        # Resolve an exact saved group name before searching individual people.
        # This lets the AI assistant expand a group into its saved email addresses.
        group_match = await participant_group_service.get_group_by_name(
            db=db,
            owner_id=owner_id,
            name=name,
        )
        if group_match is not None:
            return {
                "status": "group_found",
                "group": {
                    "id": group_match["id"],
                    "name": group_match["name"],
                },
                "participants": group_match["participants"],
                "message": (
                    f"Found participant group '{group_match['name']}' "
                    f"with {group_match['member_count']} members."
                ),
            }

        # STEP 2: Search the existing Participant Directory.
        directory_matches = (
            await participant_repository.search_by_name(
                db,
                owner_id,
                name,
            )
        )

        if len(directory_matches) == 1:
            return {
                "status": "found",
                "source": "directory",
                "participant": self.serialize_participant(
                    directory_matches[0]
                ),
            }

        if len(directory_matches) > 1:
            return {
                "status": "ambiguous",
                "source": "directory",
                "candidates": [
                    self.serialize_participant(p)
                    for p in directory_matches
                ],
                "message": (
                    "Multiple participants match this name. "
                    "Please specify which participant you mean."
                ),
            }

        # STEP 3: Search previous calendar attendees.
        historical_matches = (
            await participant_repository.search_historical_attendees(
                db,
                owner_id,
                name,
            )
        )

        # Remove duplicate email addresses.
        unique_candidates = {}

        for row in historical_matches:
            normalized_email = self.normalize_email(
                row.email
            )

            if normalized_email not in unique_candidates:
                unique_candidates[normalized_email] = {
                    "display_name": row.display_name,
                    "email": normalized_email,
                    "last_seen_at": row.start_at,
                }

        candidates = list(unique_candidates.values())

        if candidates:
            return {
                "status": "confirmation_required",
                "source": "calendar_history",
                "candidates": candidates,
                "message": (
                    "These participants appeared in your previous "
                    "calendar meetings. Please confirm the correct "
                    "person before saving them."
                ),
            }

        # STEP 4: No match found.
        return {
            "status": "email_required",
            "message": (
                f"I couldn't find {name} in your Participant "
                "Directory or previous meeting attendees. "
                "Please provide their email address."
            ),
        }

    # Save a participant after explicit user confirmation.
    async def confirm_participant(
        self,
        db: AsyncSession,
        owner_id: UUID,
        display_name: str,
        email: str,
        source: str = "user_provided",
    ):

        normalized_email = self.normalize_email(email)

        if source not in {
            "user_provided",
            "calendar_history",
        }:
            raise ValueError("Invalid participant source.")

        name = display_name.strip()

        if not name:
            name = normalized_email.split("@")[0]

        # Check whether the participant already exists.
        existing = await participant_repository.get_by_email(
            db,
            owner_id,
            normalized_email,
        )

        if existing:
            return existing

        participant = Participant(
            owner_id=owner_id,
            display_name=name,
            email=normalized_email,
            normalized_email=normalized_email,
            source=source,
        )

        try:
            return await participant_repository.create(
                db,
                participant,
            )

        except IntegrityError:
            # Handle concurrent requests that may have saved
            # the same participant first.
            existing = await participant_repository.get_by_email(
                db,
                owner_id,
                normalized_email,
            )

            if existing:
                return existing

            raise


participant_service = ParticipantService()