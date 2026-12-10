import { apiRequest, API_BASE_URL } from "./client";


export type TranscriptProcessingStatus =
    | "pending"
    | "unmatched_meeting"
    | "processing"
    | "completed"
    | "failed";


export interface TranscriptListItem {
    id: string;
    meeting_id: string | null;
    meeting_title: string;
    provider: string;
    meeting_platform: string | null;

    started_at: string | null;
    ended_at: string | null;

    processing_status: TranscriptProcessingStatus;
    processing_attempts: number;
    processing_error: string | null;

    received_at: string;
    processing_completed_at: string | null;

    summary_text: string | null;
}


export interface TranscriptDecision {
    id: string;
    decision_text: string;
    created_at: string;
}


export interface TranscriptActionItem {
    id: string;
    description: string;
    assignee_name: string | null;
    assignee_email: string | null;
    due_date: string | null;
    status: string;
    confidence: number | null;
    created_at: string;
}


export interface TranscriptChatMessage {
    speaker: string;
    text: string;
    timestamp: string | null;
}


export interface TranscriptDetail extends TranscriptListItem {
    raw_transcript: string;
    chat_messages: TranscriptChatMessage[];
    decisions: TranscriptDecision[];
    action_items: TranscriptActionItem[];
}


export interface TranscriptListResponse {
    items: TranscriptListItem[];
    total: number;
    limit: number;
    offset: number;
}


export interface WebhookConfigurationStatus {
    configured: boolean;
    endpoint_path: string;
    authentication: string;
}


export interface WebhookSecretResponse {
    secret: string;
    message: string;
}


/**
 * Retrieve transcripts belonging to the authenticated user.
 */
export function listTranscripts(
    processingStatus?: TranscriptProcessingStatus,
): Promise<TranscriptListResponse> {

    const params = new URLSearchParams();

    if (processingStatus) {
        params.set("status", processingStatus);
    }

    const query = params.toString();

    return apiRequest<TranscriptListResponse>(
        `/transcripts${query ? `?${query}` : ""}`,
    );
}


/**
 * Retrieve one transcript with its AI-generated intelligence.
 */
export function getTranscript(
    transcriptId: string,
): Promise<TranscriptDetail> {

    return apiRequest<TranscriptDetail>(
        `/transcripts/${encodeURIComponent(transcriptId)}`,
    );
}


/**
 * Check whether the TranscripTonic webhook is configured.
 */
export function getTranscripTonicWebhookStatus():
    Promise<WebhookConfigurationStatus> {

    return apiRequest<WebhookConfigurationStatus>(
        "/webhooks/transcriptonic/status",
    );
}


/**
 * Generate or rotate the TranscripTonic webhook secret.
 */
export function generateTranscripTonicWebhookSecret():
    Promise<WebhookSecretResponse> {

    return apiRequest<WebhookSecretResponse>(
        "/webhooks/transcriptonic/secret",
        {
            method: "POST",
        },
    );
}


/**
 * Construct the externally accessible webhook URL.
 */
export function getTranscripTonicWebhookUrl(
    configuration: WebhookConfigurationStatus,
    token: string,
): string {

    const apiOrigin = API_BASE_URL.replace(/\/api\/?$/, "");

    const path = configuration.endpoint_path.replace(
        "{webhook_token}",
        encodeURIComponent(token),
    );

    return `${apiOrigin}${path}`;
}
