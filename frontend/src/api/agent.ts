import { apiRequest } from "./client";

export interface AgentAvailableSlot {
    start_at: string;
    end_at: string;
    timezone: string;
}

export interface AgentApprovalRequest {
    action: string;
    summary: string;
}

export interface AgentParticipant {
    participant_id?: string;
    display_name?: string;
    email?: string;
    resolution_status?: string;
}

export interface AgentCreatedMeeting {
    meeting_id?: string;
    event_id?: string;
    title?: string;
    status?: string;
    html_link?: string;
    google_meet_url?: string;
    conference_status?: string;
}

export interface AgentWorkflowResponse {
    thread_id: string;
    intent: string | null;
    workflow_status: string;
    response_text: string | null;

    approval_required: boolean;
    approval_request: AgentApprovalRequest | null;

    available_slots: AgentAvailableSlot[];

    resolved_participants: AgentParticipant[];
    unresolved_participants: string[];

    created_meeting: AgentCreatedMeeting | null;

    error_code: string | null;
}

export async function sendAgentMessage(
    message: string,
    threadId?: string,
): Promise<AgentWorkflowResponse> {
    return apiRequest<AgentWorkflowResponse>("/agent/chat", {
        method: "POST",
        body: JSON.stringify({
            message,
            ...(threadId ? { thread_id: threadId } : {}),
        }),
    });
}

export async function submitAgentApproval(
    threadId: string,
    approved: boolean,
): Promise<AgentWorkflowResponse> {
    return apiRequest<AgentWorkflowResponse>("/agent/approval", {
        method: "POST",
        body: JSON.stringify({
            thread_id: threadId,
            approved,
        }),
    });
}

export async function getAgentThread(
    threadId: string,
): Promise<AgentWorkflowResponse> {
    return apiRequest<AgentWorkflowResponse>(
        `/agent/${threadId}`,
    );
}