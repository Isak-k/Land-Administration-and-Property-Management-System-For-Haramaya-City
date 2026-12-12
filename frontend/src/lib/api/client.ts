import type { ApiErrorCode, ApiErrorShape } from "@/types/api";

/** Error thrown by the API client; always carries the shared error shape. */
export class ApiError extends Error implements ApiErrorShape {
  readonly code: ApiErrorCode;
  readonly status: number | null;
  readonly details?: unknown;

  constructor(shape: ApiErrorShape) {
    super(shape.message);
    this.name = "ApiError";
    this.code = shape.code;
    this.status = shape.status;
    this.details = shape.details;
  }
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  /** Path relative to the configured API base URL, e.g. "/health/". */
  path: string;
  /** Optional object serialized into the query string. */
  query?: Record<string, string | number | boolean | undefined | null>;
  /** JSON-serializable request body. */
  body?: unknown;
  /** AbortSignal, e.g. TanStack Query cancellation or navigation. */
  signal?: AbortSignal;
  headers?: Record<string, string>;
}

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

function joinUrl(base: string, path: string, query?: RequestOptions["query"]): string {
  const normalizedBase = base.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = `${normalizedBase}${normalizedPath}`;

  if (!query) {
    return url;
  }

  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) {
      search.append(key, String(value));
    }
  }
  const queryString = search.toString();
  return queryString ? `${url}?${queryString}` : url;
}

/** Extract a display-safe message from an error HTTP response body. */
function messageFromErrorBody(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null) {
    const record = body as Record<string, unknown>;

    if (typeof record.detail === "string") {
      return record.detail;
    }
    if (typeof record.message === "string") {
      return record.message;
    }
    if (typeof record.error === "string") {
      return record.error;
    }
  }

  return `Request failed with status ${status}.`;
}

function codeFromStatus(status: number): ApiErrorCode {
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 404) return "not_found";
  if (status === 400 || status === 422) return "validation";
  if (status >= 500) return "server";
  return "unknown";
}

/**
 * Centralized HTTP client.
 *
 * - Base URL comes from VITE_API_BASE_URL (never hardcoded production hosts).
 * - Every failure surfaces as an ApiError with the shared shape in types/api.
 * - No business endpoints are invented here; call sites use agreed paths only.
 */
export class ApiClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: FetchLike;

  constructor(baseUrl: string, fetchImpl: FetchLike = (...args) => fetch(...args)) {
    this.baseUrl = baseUrl;
    this.fetchImpl = fetchImpl;
  }

  get isConfigured(): boolean {
    return this.baseUrl !== "";
  }

  async request<T>(options: RequestOptions): Promise<T> {
    if (!this.isConfigured) {
      throw new ApiError({
        code: "not_configured",
        message: "VITE_API_BASE_URL is not configured; cannot reach the backend.",
        status: null,
      });
    }

    const headers = new Headers(options.headers);
    let body: string | undefined;

    if (options.body !== undefined) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(options.body);
    }

    let response: Response;
    try {
      response = await this.fetchImpl(joinUrl(this.baseUrl, options.path, options.query), {
        method: options.method ?? "GET",
        headers,
        body,
        signal: options.signal,
      });
    } catch (cause) {
      if (cause instanceof DOMException && cause.name === "AbortError") {
        throw cause;
      }
      throw new ApiError({
        code: "network",
        message: "Could not reach the backend. Check your connection or the API base URL.",
        status: null,
      });
    }

    if (!response.ok) {
      let errorBody: unknown;
      try {
        errorBody = await response.json();
      } catch {
        errorBody = null;
      }
      throw new ApiError({
        code: codeFromStatus(response.status),
        message: messageFromErrorBody(errorBody, response.status),
        status: response.status,
        details: errorBody,
      });
    }

    if (response.status === 204) {
      return undefined as T;
    }

    try {
      return (await response.json()) as T;
    } catch {
      throw new ApiError({
        code: "unknown",
        message: "The backend returned an invalid JSON response.",
        status: response.status,
      });
    }
  }
}
