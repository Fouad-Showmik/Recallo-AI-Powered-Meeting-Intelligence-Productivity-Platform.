import { apiRequest } from "./client";
import type { AuthUser } from "../types/api";

export function getCurrentUser(): Promise<AuthUser> {
    return apiRequest<AuthUser>("/auth/me");
}

export function logoutUser(): Promise<{ message: string }> {
    return apiRequest<{ message: string }>("/auth/logout", {
        method: "POST",
    });
}

export interface UpdateCurrentUserPayload {
    display_name?: string | null;
    timezone?: string;
}

export function updateCurrentUser(
    payload: UpdateCurrentUserPayload,
): Promise<AuthUser> {
    return apiRequest<AuthUser>("/auth/me", {
        method: "PATCH",
        body: JSON.stringify(payload),
    });
}
