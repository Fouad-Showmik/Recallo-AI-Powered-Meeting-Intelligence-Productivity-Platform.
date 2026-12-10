import { apiRequest } from "./client";

export type ActionItemStatus = "open" | "in_progress" | "completed" | "cancelled";

export interface ActionItem {
    id: string;
    meeting_id: string;
    meeting_title: string;
    description: string;
    assignee_name: string | null;
    assignee_email: string | null;
    due_date: string | null;
    status: ActionItemStatus;
    confidence: number | null;
    created_at: string;
}

export interface ActionItemListResponse {
    items: ActionItem[];
    total: number;
    limit: number;
    offset: number;
}

export interface ActionItemUpdate {
    description?: string;
    assignee_name?: string | null;
    assignee_email?: string | null;
    due_date?: string | null;
    status?: ActionItemStatus;
}

export function listActionItems(): Promise<ActionItemListResponse> {
    return apiRequest("/action-items?limit=200");
}

export function updateActionItem(
    actionItemId: string,
    payload: ActionItemUpdate,
): Promise<ActionItem> {
    return apiRequest(`/action-items/${encodeURIComponent(actionItemId)}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
    });
}
