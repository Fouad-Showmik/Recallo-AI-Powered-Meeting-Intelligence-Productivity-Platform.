from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.participant import Participant
from app.database.models.participant_group import (
    ParticipantGroup,
    ParticipantGroupMember,
)


class ParticipantGroupService:
    """Small owner-scoped service for reusable participant groups."""

    @staticmethod
    def _serialize_participant(participant: Participant) -> dict:
        return {
            "id": participant.id,
            "display_name": participant.display_name,
            "email": participant.email,
            "source": participant.source,
        }

    async def list_groups(
        self,
        db: AsyncSession,
        owner_id: UUID,
    ) -> list[dict]:
        result = await db.execute(
            select(ParticipantGroup, Participant)
            .outerjoin(
                ParticipantGroupMember,
                ParticipantGroupMember.group_id == ParticipantGroup.id,
            )
            .outerjoin(
                Participant,
                Participant.id == ParticipantGroupMember.participant_id,
            )
            .where(ParticipantGroup.owner_id == owner_id)
            .order_by(func.lower(ParticipantGroup.name), func.lower(Participant.display_name))
        )

        groups: dict[UUID, dict] = {}
        for group, participant in result.all():
            item = groups.setdefault(
                group.id,
                {
                    "id": group.id,
                    "name": group.name,
                    "created_at": group.created_at,
                    "participants": [],
                    "member_count": 0,
                },
            )
            if participant is not None:
                item["participants"].append(self._serialize_participant(participant))
                item["member_count"] += 1

        return list(groups.values())

    async def list_group_names(
        self,
        db: AsyncSession,
        owner_id: UUID,
    ) -> list[str]:
        result = await db.scalars(
            select(ParticipantGroup.name)
            .where(ParticipantGroup.owner_id == owner_id)
            .order_by(func.lower(ParticipantGroup.name))
        )
        return list(result.all())

    async def get_owned_group(
        self,
        db: AsyncSession,
        owner_id: UUID,
        group_id: UUID,
    ) -> ParticipantGroup | None:
        return await db.scalar(
            select(ParticipantGroup).where(
                ParticipantGroup.id == group_id,
                ParticipantGroup.owner_id == owner_id,
            )
        )

    async def get_group_by_name(
        self,
        db: AsyncSession,
        owner_id: UUID,
        name: str,
    ) -> dict | None:
        normalized_name = " ".join(name.casefold().split())
        group = await db.scalar(
            select(ParticipantGroup).where(
                ParticipantGroup.owner_id == owner_id,
                func.lower(ParticipantGroup.name) == normalized_name,
            )
        )
        if group is None:
            return None

        result = await db.execute(
            select(Participant)
            .join(
                ParticipantGroupMember,
                ParticipantGroupMember.participant_id == Participant.id,
            )
            .where(ParticipantGroupMember.group_id == group.id)
            .order_by(func.lower(Participant.display_name))
        )
        participants = list(result.scalars().all())
        return {
            "id": str(group.id),
            "name": group.name,
            "participants": [self._serialize_participant(p) for p in participants],
            "member_count": len(participants),
        }

    async def create_group(
        self,
        db: AsyncSession,
        owner_id: UUID,
        name: str,
    ) -> ParticipantGroup:
        clean_name = " ".join(name.strip().split())
        duplicate = await db.scalar(
            select(ParticipantGroup.id).where(
                ParticipantGroup.owner_id == owner_id,
                func.lower(ParticipantGroup.name) == clean_name.casefold(),
            )
        )
        if duplicate:
            raise ValueError("A group with this name already exists.")

        group = ParticipantGroup(owner_id=owner_id, name=clean_name)
        db.add(group)
        await db.commit()
        await db.refresh(group)
        return group

    async def rename_group(
        self,
        db: AsyncSession,
        owner_id: UUID,
        group_id: UUID,
        name: str,
    ) -> ParticipantGroup | None:
        group = await self.get_owned_group(db, owner_id, group_id)
        if group is None:
            return None

        clean_name = " ".join(name.strip().split())
        duplicate = await db.scalar(
            select(ParticipantGroup.id).where(
                ParticipantGroup.owner_id == owner_id,
                ParticipantGroup.id != group_id,
                func.lower(ParticipantGroup.name) == clean_name.casefold(),
            )
        )
        if duplicate:
            raise ValueError("A group with this name already exists.")

        group.name = clean_name
        await db.commit()
        await db.refresh(group)
        return group

    async def replace_members(
        self,
        db: AsyncSession,
        owner_id: UUID,
        group_id: UUID,
        participant_ids: list[UUID],
    ) -> bool:
        group = await self.get_owned_group(db, owner_id, group_id)
        if group is None:
            return False

        unique_ids = list(dict.fromkeys(participant_ids))
        if unique_ids:
            result = await db.scalars(
                select(Participant.id).where(
                    Participant.owner_id == owner_id,
                    Participant.id.in_(unique_ids),
                )
            )
            owned_ids = set(result.all())
            if owned_ids != set(unique_ids):
                raise ValueError("One or more selected participants are not in your directory.")

        await db.execute(
            delete(ParticipantGroupMember).where(
                ParticipantGroupMember.group_id == group_id
            )
        )
        db.add_all(
            ParticipantGroupMember(group_id=group_id, participant_id=participant_id)
            for participant_id in unique_ids
        )
        await db.commit()
        return True

    async def delete_group(
        self,
        db: AsyncSession,
        owner_id: UUID,
        group_id: UUID,
    ) -> bool:
        group = await self.get_owned_group(db, owner_id, group_id)
        if group is None:
            return False
        await db.delete(group)
        await db.commit()
        return True


participant_group_service = ParticipantGroupService()
