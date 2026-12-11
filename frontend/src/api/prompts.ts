import { apiRequest } from "./client";

export type PromptSurface = "assistant" | "meeting_memory";

export interface PromptSuggestion {
    name: string;
    title: string;
    description: string;
    text: string;
}

export interface PromptSuggestionResponse {
    surface: PromptSurface;
    items: PromptSuggestion[];
}

/** Retrieve prompt suggestions registered centrally in the Recallo MCP server. */
export function getPromptSuggestions(
    surface: PromptSurface,
): Promise<PromptSuggestionResponse> {
    const params = new URLSearchParams({ surface });
    return apiRequest<PromptSuggestionResponse>(
        `/prompts/suggestions?${params.toString()}`,
    );
}
