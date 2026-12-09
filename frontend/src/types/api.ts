export interface AuthUser {
    id: string;
    email: string;
    display_name: string | null;
    timezone: string;
    calendar_connected: boolean;
}

export type MeetingStatus =
    | "scheduled"
    | "cancelled"
    | "completed";

export interface MeetingAttendee {
    display_name: string | null;
    email: string;
    rsvp_status:
        | "needsAction"
        | "accepted"
        | "declined"
        | "tentative";
}

export interface Meeting {
    id: string;
    title: string;
    description: string | null;
    start_at: string;
    end_at: string;
    timezone: string;
    google_event_id: string | null;
    google_meet_url: string | null;
    status: MeetingStatus;
    created_at: string;
    attendees: MeetingAttendee[];
}

export interface MeetingListResponse {
    items: Meeting[];
    total: number;
    limit: number;
    offset: number;
}

export interface AvailableSlot {
    start_at: string;
    end_at: string;
    timezone: string;
}

export interface AvailabilityResponse {
    timezone: string;
    slots: AvailableSlot[];
}

export interface CreateCalendarMeetingRequest {
    title: string;
    description: string | null;
    start_at: string;
    end_at: string;
    timezone: string;
    attendees: Array<{
        display_name?: string;
        email: string;
    }>;
    user_approved: true;
}

export interface CreatedCalendarMeeting {
    meeting_id: string;
    event_id: string;
    title: string;
    status: string;
    html_link: string | null;
    google_meet_url: string | null;
    conference_status: string | null;
}

export interface RSVPSyncResponse {
    meeting_id: string;
    event_id: string;
    title: string;
    attendee_count: number;
    updated_count: number;
    attendees_omitted: boolean;
    attendees: MeetingAttendee[];
}


export type GroupBy = "day" | "week" | "month";

export interface AnalyticsOverview {
    start_date: string;
    end_date: string;

    total_meetings: number;
    upcoming_meetings: number;
    ongoing_meetings: number;
    past_meetings: number;
    cancelled_meetings: number;
    average_scheduled_duration_minutes: number | null;

    total_transcripts: number;
    completed_transcripts: number;
    processing_transcripts: number;
    failed_transcripts: number;
    other_transcripts: number;

    total_action_items: number;
    open_action_items: number;
    in_progress_action_items: number;
    completed_action_items: number;
    cancelled_action_items: number;
    overdue_action_items: number;
    other_action_items: number;
}

export interface MeetingFrequencyPoint {
    bucket: string;
    meeting_count: number;
}

export interface MeetingFrequency {
    start_date: string;
    end_date: string;
    group_by: GroupBy;
    points: MeetingFrequencyPoint[];
}

export interface AssigneeWorkload {
    assignee_name: string;
    assignee_email: string | null;
    total: number;
    open: number;
    in_progress: number;
    completed: number;
    overdue: number;
    cancelled: number;
    other: number;
}

export interface ActionItemAnalytics {
    start_date: string;
    end_date: string;

    total: number;
    open: number;
    in_progress: number;
    completed: number;
    cancelled: number;
    overdue: number;
    other: number;

    assignee_workload: AssigneeWorkload[];
}