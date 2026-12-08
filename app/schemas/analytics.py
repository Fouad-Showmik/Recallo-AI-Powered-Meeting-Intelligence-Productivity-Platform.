from datetime import date
from typing import Literal

from pydantic import BaseModel

AnalyticsGroupBy = Literal["day", "week", "month"]


class AnalyticsOverview(BaseModel):
    start_date: date
    end_date: date

    total_meetings: int
    upcoming_meetings: int
    ongoing_meetings: int
    past_meetings: int
    cancelled_meetings: int
    average_scheduled_duration_minutes: float

    total_transcripts: int
    completed_transcripts: int
    processing_transcripts: int
    failed_transcripts: int
    other_transcripts: int

    total_action_items: int
    open_action_items: int
    in_progress_action_items: int
    completed_action_items: int
    cancelled_action_items: int
    overdue_action_items: int
    other_action_items: int


class MeetingFrequencyPoint(BaseModel):
    bucket: str
    meeting_count: int


class MeetingFrequencyAnalytics(BaseModel):
    start_date: date
    end_date: date
    group_by: AnalyticsGroupBy
    points: list[MeetingFrequencyPoint]


class AssigneeWorkload(BaseModel):
    assignee_name: str
    assignee_email: str | None

    total: int
    open: int
    in_progress: int
    completed: int
    overdue: int
    cancelled: int
    other: int


class ActionItemsAnalytics(BaseModel):
    start_date: date
    end_date: date

    total: int
    open: int
    in_progress: int
    completed: int
    cancelled: int
    overdue: int
    other: int

    assignee_workload: list[AssigneeWorkload]


class ProductivityReport(BaseModel):
    start_date: date
    end_date: date

    overview: AnalyticsOverview
    meeting_frequency: MeetingFrequencyAnalytics
    action_items: ActionItemsAnalytics
