from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.analytics_repository import get_analytics_rows

CANCELLED_MEETING_STATUSES = {
    "cancelled",
    "canceled",
}

COMPLETED_ACTION_STATUSES = {
    "completed",
    "done",
    "closed",
}

IN_PROGRESS_ACTION_STATUSES = {
    "in_progress",
    "in progress",
    "doing",
}

CANCELLED_ACTION_STATUSES = {
    "cancelled",
    "canceled",
}

OPEN_ACTION_STATUSES = {
    "open",
    "pending",
    "todo",
    "to_do",
    "not_started",
    "not started",
}


def resolve_analytics_period(
    timezone: str,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict[str, Any]:
    """
    Resolve an inclusive local-date period into timezone-aware
    database boundaries.

    Defaults to the most recent 30 calendar days.
    """

    tz = ZoneInfo(timezone)
    now = datetime.now(tz)

    resolved_end = end_date or now.date()
    resolved_start = start_date or (resolved_end - timedelta(days=29))

    if resolved_start > resolved_end:
        raise ValueError("start_date must be before or equal to end_date.")

    start_at = datetime.combine(
        resolved_start,
        time.min,
        tzinfo=tz,
    )

    end_at = datetime.combine(
        resolved_end + timedelta(days=1),
        time.min,
        tzinfo=tz,
    )

    return {
        "start_date": resolved_start,
        "end_date": resolved_end,
        "start_at": start_at,
        "end_at": end_at,
        "now": now,
        "today": now.date(),
        "timezone": tz,
    }


async def load_analytics_data(
    db: AsyncSession,
    owner_id: UUID,
    period: dict[str, Any],
) -> dict:
    return await get_analytics_rows(
        db=db,
        owner_id=owner_id,
        start_at=period["start_at"],
        end_at=period["end_at"],
    )


def build_action_item_metrics(
    rows: list,
    today: date,
) -> dict:
    """Calculate action-item status and assignee workload."""

    totals = {
        "total": 0,
        "open": 0,
        "in_progress": 0,
        "completed": 0,
        "cancelled": 0,
        "overdue": 0,
        "other": 0,
    }

    assignees: dict[str, dict] = {}

    for row in rows:
        name = row[0]
        email = row[1]
        due_date = row[2]
        status = str(row[3] or "").strip().lower()

        if status in COMPLETED_ACTION_STATUSES:
            category = "completed"
        elif status in IN_PROGRESS_ACTION_STATUSES:
            category = "in_progress"
        elif status in CANCELLED_ACTION_STATUSES:
            category = "cancelled"
        elif status in OPEN_ACTION_STATUSES:
            category = "open"
        else:
            category = "other"

        is_overdue = (
            due_date is not None
            and due_date < today
            and category not in {"completed", "cancelled"}
        )

        totals["total"] += 1
        totals[category] += 1

        if is_overdue:
            totals["overdue"] += 1

        normalized_email = email.strip().lower() if email else None
        normalized_name = name.strip() if name else None

        if normalized_email:
            key = normalized_email
        elif normalized_name:
            key = normalized_name.lower()
        else:
            key = "__unassigned__"

        if key not in assignees:
            assignees[key] = {
                "assignee_name": (normalized_name or normalized_email or "Unassigned"),
                "assignee_email": normalized_email,
                "total": 0,
                "open": 0,
                "in_progress": 0,
                "completed": 0,
                "overdue": 0,
                "cancelled": 0,
                "other": 0,
            }

        assignee = assignees[key]

        # Keep the actual display name when available.
        if normalized_name:
            assignee["assignee_name"] = normalized_name

        assignee["total"] += 1
        assignee[category] += 1

        if is_overdue:
            assignee["overdue"] += 1

    workload = sorted(
        assignees.values(),
        key=lambda item: (
            -item["open"],
            -item["overdue"],
            -item["total"],
            item["assignee_name"].lower(),
        ),
    )

    return {
        **totals,
        "assignee_workload": workload,
    }


def build_meeting_frequency(
    meetings: list,
    timezone: ZoneInfo,
    start_date: date,
    end_date: date,
    group_by: str,
) -> dict:
    """Group non-cancelled meetings by local day, week, or month."""

    counts: dict[str, int] = defaultdict(int)

    for row in meetings:
        start_at = row[0]
        status = str(row[2] or "").strip().lower()

        if status in CANCELLED_MEETING_STATUSES:
            continue

        if start_at.tzinfo is None:
            local_start = start_at.replace(tzinfo=timezone)
        else:
            local_start = start_at.astimezone(timezone)

        local_date = local_start.date()

        if group_by == "day":
            bucket = local_date.isoformat()

        elif group_by == "week":
            week_start = local_date - timedelta(days=local_date.weekday())
            bucket = week_start.isoformat()

        elif group_by == "month":
            bucket = local_date.replace(day=1).isoformat()

        else:
            raise ValueError("group_by must be day, week, or month.")

        counts[bucket] += 1

    return {
        "start_date": start_date,
        "end_date": end_date,
        "group_by": group_by,
        "points": [
            {
                "bucket": bucket,
                "meeting_count": count,
            }
            for bucket, count in sorted(counts.items())
        ],
    }


def build_analytics_overview(
    data: dict,
    period: dict[str, Any],
    action_metrics: dict,
) -> dict:
    """Build the overall meeting, transcript, and task overview."""

    now = period["now"]

    meeting_counts = {
        "upcoming": 0,
        "ongoing": 0,
        "past": 0,
        "cancelled": 0,
    }

    durations = []

    for row in data["meetings"]:
        start_at, end_at, raw_status = row
        status = str(raw_status or "").strip().lower()

        if status in CANCELLED_MEETING_STATUSES:
            meeting_counts["cancelled"] += 1
            continue

        duration = (end_at - start_at).total_seconds() / 60

        durations.append(duration)

        if start_at > now:
            meeting_counts["upcoming"] += 1
        elif end_at <= now:
            meeting_counts["past"] += 1
        else:
            meeting_counts["ongoing"] += 1

    average_duration = sum(durations) / len(durations) if durations else 0.0

    transcript_counts = {
        "completed": 0,
        "processing": 0,
        "failed": 0,
        "other": 0,
    }

    for raw_status in data["transcript_statuses"]:
        status = str(raw_status or "").strip().lower()

        if status == "completed":
            transcript_counts["completed"] += 1
        elif status == "processing":
            transcript_counts["processing"] += 1
        elif status == "failed":
            transcript_counts["failed"] += 1
        else:
            transcript_counts["other"] += 1

    return {
        "start_date": period["start_date"],
        "end_date": period["end_date"],
        "total_meetings": len(data["meetings"]),
        "upcoming_meetings": meeting_counts["upcoming"],
        "ongoing_meetings": meeting_counts["ongoing"],
        "past_meetings": meeting_counts["past"],
        "cancelled_meetings": meeting_counts["cancelled"],
        "average_scheduled_duration_minutes": round(
            average_duration,
            2,
        ),
        "total_transcripts": len(data["transcript_statuses"]),
        "completed_transcripts": transcript_counts["completed"],
        "processing_transcripts": transcript_counts["processing"],
        "failed_transcripts": transcript_counts["failed"],
        "other_transcripts": transcript_counts["other"],
        "total_action_items": action_metrics["total"],
        "open_action_items": action_metrics["open"],
        "in_progress_action_items": action_metrics["in_progress"],
        "completed_action_items": action_metrics["completed"],
        "cancelled_action_items": action_metrics["cancelled"],
        "overdue_action_items": action_metrics["overdue"],
        "other_action_items": action_metrics["other"],
    }


async def get_analytics_overview(
    db: AsyncSession,
    owner_id: UUID,
    timezone: str,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    period = resolve_analytics_period(
        timezone,
        start_date,
        end_date,
    )

    data = await load_analytics_data(db, owner_id, period)

    action_metrics = build_action_item_metrics(
        data["action_items"],
        period["today"],
    )

    return build_analytics_overview(
        data,
        period,
        action_metrics,
    )


async def get_meeting_frequency(
    db: AsyncSession,
    owner_id: UUID,
    timezone: str,
    start_date: date | None = None,
    end_date: date | None = None,
    group_by: str = "week",
) -> dict:
    period = resolve_analytics_period(
        timezone,
        start_date,
        end_date,
    )

    data = await load_analytics_data(db, owner_id, period)

    return build_meeting_frequency(
        meetings=data["meetings"],
        timezone=period["timezone"],
        start_date=period["start_date"],
        end_date=period["end_date"],
        group_by=group_by,
    )


async def get_action_item_analytics(
    db: AsyncSession,
    owner_id: UUID,
    timezone: str,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    period = resolve_analytics_period(
        timezone,
        start_date,
        end_date,
    )

    data = await load_analytics_data(db, owner_id, period)

    metrics = build_action_item_metrics(
        data["action_items"],
        period["today"],
    )

    return {
        "start_date": period["start_date"],
        "end_date": period["end_date"],
        **metrics,
    }


async def get_productivity_report(
    db: AsyncSession,
    owner_id: UUID,
    timezone: str,
    start_date: date | None = None,
    end_date: date | None = None,
    group_by: str = "week",
) -> dict:
    period = resolve_analytics_period(
        timezone,
        start_date,
        end_date,
    )

    data = await load_analytics_data(db, owner_id, period)

    action_metrics = build_action_item_metrics(
        data["action_items"],
        period["today"],
    )

    return {
        "start_date": period["start_date"],
        "end_date": period["end_date"],
        "overview": build_analytics_overview(
            data,
            period,
            action_metrics,
        ),
        "meeting_frequency": build_meeting_frequency(
            meetings=data["meetings"],
            timezone=period["timezone"],
            start_date=period["start_date"],
            end_date=period["end_date"],
            group_by=group_by,
        ),
        "action_items": {
            "start_date": period["start_date"],
            "end_date": period["end_date"],
            **action_metrics,
        },
    }
