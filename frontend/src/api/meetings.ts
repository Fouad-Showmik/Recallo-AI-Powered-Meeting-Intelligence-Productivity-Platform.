import { apiRequest } from "./client";

import type {
    AvailabilityResponse,
    CreateCalendarMeetingRequest,
    CreatedCalendarMeeting,
    Meeting,
    MeetingListResponse,
    MeetingStatus,
    RSVPSyncResponse,
} from "../types/api";


export function listMeetings(
    status?: MeetingStatus,
): Promise<MeetingListResponse> {

    const params = new URLSearchParams();

    if (status) {
        params.set("status", status);
    }

    const query = params.toString();

    return apiRequest(
        `/meetings${query ? `?${query}` : ""}`
    );
}


export function createCalendarMeeting(
    payload: CreateCalendarMeetingRequest,
): Promise<CreatedCalendarMeeting> {

    return apiRequest("/calendar/events", {
        method: "POST",
        body: JSON.stringify(payload),
    });
}


export function getMeetingAvailability(
    payload: {
        start_at: string;
        end_at: string;
        timezone: string;
        meeting_duration_minutes: number;
        slot_interval_minutes: number;
    },
): Promise<AvailabilityResponse> {

    return apiRequest("/calendar/availability", {
        method: "POST",
        body: JSON.stringify(payload),
    });
}


export function cancelMeeting(
    meetingId: string,
): Promise<Meeting> {

    return apiRequest(
        `/meetings/${meetingId}/cancel`,
        {
            method: "POST",
        },
    );
}


export function syncMeetingRSVPs(
    eventId: string,
): Promise<RSVPSyncResponse> {

    return apiRequest(
        `/calendar/events/${encodeURIComponent(eventId)}/sync-rsvps`,
        {
            method: "POST",
        },
    );
}