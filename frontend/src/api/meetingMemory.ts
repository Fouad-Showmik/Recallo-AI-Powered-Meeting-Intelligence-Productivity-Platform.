import { apiRequest } from "./client";

export interface MeetingMemoryResult {
    chunk_id: string;
    transcript_id: string;
    meeting_id: string;
    meeting_title: string;
    meeting_start_at: string | null;
    chunk_index: number;
    content: string;
    cosine_similarity: number;
}

export interface MeetingMemorySearchResponse {
    query: string;
    results: MeetingMemoryResult[];
    total: number;
}

export function searchMeetingMemory(
    query: string,
    limit = 5,
): Promise<MeetingMemorySearchResponse> {
    return apiRequest("/meeting-memory/search", {
        method: "POST",
        body: JSON.stringify({ query, limit }),
    });
}
