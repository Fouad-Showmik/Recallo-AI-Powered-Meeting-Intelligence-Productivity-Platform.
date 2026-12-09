import { apiRequest } from "./client";

import type {
    ActionItemAnalytics,
    AnalyticsOverview,
    GroupBy,
    MeetingFrequency,
} from "../types/api";

export function getAnalyticsOverview(): Promise<AnalyticsOverview> {
    return apiRequest("/analytics/overview");
}

export function getMeetingFrequency(
    groupBy: GroupBy = "week",
    startDate?: string,
    endDate?: string,
): Promise<MeetingFrequency> {
    const params = new URLSearchParams({
        group_by: groupBy,
    });

    if (startDate) {
        params.set("start_date", startDate);
    }

    if (endDate) {
        params.set("end_date", endDate);
    }

    return apiRequest(
        `/analytics/meeting-frequency?${params.toString()}`,
    );
}

export function getActionItemAnalytics(): Promise<ActionItemAnalytics> {
    return apiRequest("/analytics/action-items");
}