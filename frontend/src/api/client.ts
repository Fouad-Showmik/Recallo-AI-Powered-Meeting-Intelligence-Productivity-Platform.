export const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL ??
    "http://127.0.0.1:8000/api"
).replace(/\/+$/, "");

export class ApiError extends Error {
  public readonly status: number;

  constructor(message: string, status: number) {
    super(message);

    this.name = "ApiError";
    this.status = status;
  }
}

export async function apiRequest<T>(
    endpoint: string,
    options: RequestInit = {},
): Promise<T> {
    const headers = new Headers(options.headers);

    headers.set("Accept", "application/json");

    if (options.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
    }

    const response = await fetch(`${API_BASE_URL}${endpoint}`, {
        ...options,
        headers,
        credentials: "include",
        cache: "no-store",
    });

    if (response.status === 204) {
        return undefined as T;
    }

    const payload = await response.json().catch(() => null);

    if (!response.ok) {
        const message =
            typeof payload?.detail === "string"
                ? payload.detail
                : `Request failed with status ${response.status}`;

        throw new ApiError(message, response.status);
    }

    return payload as T;
}