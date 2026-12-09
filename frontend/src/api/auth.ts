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