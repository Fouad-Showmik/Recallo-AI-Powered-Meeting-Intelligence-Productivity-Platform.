import { apiRequest } from "./client";

export interface ParticipantDirectoryItem {
    id: string;
    display_name: string;
    email: string;
    source: string;
    created_at: string;
    meeting_count: number;
}

export interface ParticipantRecord {
    id: string;
    display_name: string;
    email: string;
    source: string;
}

export interface ParticipantDirectoryResponse {
    items: ParticipantDirectoryItem[];
    total: number;
    limit: number;
    offset: number;
}

export interface ParticipantInput {
    display_name: string;
    email: string;
    source?: "user_provided" | "calendar_history";
}

export function listParticipants(search?: string): Promise<ParticipantDirectoryResponse> {
    const params = new URLSearchParams({ limit: "200" });
    if (search?.trim()) params.set("search", search.trim());
    return apiRequest(`/participants?${params.toString()}`);
}

export function createParticipant(payload: ParticipantInput): Promise<ParticipantRecord> {
    return apiRequest("/participants/confirm", {
        method: "POST",
        body: JSON.stringify(payload),
    });
}

export function updateParticipant(
    participantId: string,
    displayName: string,
): Promise<ParticipantRecord> {
    return apiRequest(`/participants/${encodeURIComponent(participantId)}`, {
        method: "PATCH",
        body: JSON.stringify({ display_name: displayName }),
    });
}

export function deleteParticipant(participantId: string): Promise<void> {
    return apiRequest(`/participants/${encodeURIComponent(participantId)}`, {
        method: "DELETE",
    });
}

export interface ParticipantGroup {
    id: string;
    name: string;
    created_at: string;
    participants: ParticipantRecord[];
    member_count: number;
}

export function listParticipantGroups(): Promise<ParticipantGroup[]> {
    return apiRequest("/participants/groups");
}

export function createParticipantGroup(name: string): Promise<ParticipantGroup> {
    return apiRequest("/participants/groups", {
        method: "POST",
        body: JSON.stringify({ name }),
    });
}

export function renameParticipantGroup(
    groupId: string,
    name: string,
): Promise<ParticipantGroup> {
    return apiRequest(`/participants/groups/${encodeURIComponent(groupId)}`, {
        method: "PATCH",
        body: JSON.stringify({ name }),
    });
}

export function updateParticipantGroupMembers(
    groupId: string,
    participantIds: string[],
): Promise<ParticipantGroup> {
    return apiRequest(`/participants/groups/${encodeURIComponent(groupId)}/members`, {
        method: "PUT",
        body: JSON.stringify({ participant_ids: participantIds }),
    });
}

export function deleteParticipantGroup(groupId: string): Promise<void> {
    return apiRequest(`/participants/groups/${encodeURIComponent(groupId)}`, {
        method: "DELETE",
    });
}
