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
  /** Fetch credentials mode; defaults to "include" so the session cookie is sent. */
  credentials?: RequestCredentials;
  headers?: Record<string, string>;
}

type FetchLike = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

const CSRF_COOKIE_NAME = "csrftoken";
const UNSAFE_METHODS: ReadonlySet<string> = new Set(["POST", "PUT", "PATCH", "DELETE"]);

/**
 * Reads the Django ``csrftoken`` cookie from the browser.
 *
 * Returns null when running outside a browser (tests/SSR) or when the backend
 * has not issued a token yet. The token is intentionally read from the cookie
 * (never from storage) and is only ever sent back as the ``X-CSRFToken`` header.
 */
function readCsrfTokenCookie(): string | null {
  if (typeof document === "undefined" || typeof document.cookie !== "string") {
    return null;
  }
  const prefix = `${CSRF_COOKIE_NAME}=`;
  const entry = document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith(prefix));
  if (!entry) {
    return null;
  }
  const value = decodeURIComponent(entry.slice(prefix.length));
  return value === "" ? null : value;
}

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
  private readonly csrfTokenProvider: () => string | null;
  private onUnauthorized: ((error: ApiError) => void) | null = null;

  constructor(
    baseUrl: string,
    fetchImpl: FetchLike = (...args) => fetch(...args),
    csrfTokenProvider: () => string | null = readCsrfTokenCookie,
  ) {
    this.baseUrl = baseUrl;
    this.fetchImpl = fetchImpl;
    this.csrfTokenProvider = csrfTokenProvider;
  }

  /**
   * Registers a single callback invoked whenever a 401 is received, so a
   * session holder can invalidate its local state. Exposed as a setter rather
   * than a constructor dependency to avoid a circular import between this
   * client and the authentication provider.
   */
  setOnUnauthorized(handler: ((error: ApiError) => void) | null): void {
    this.onUnauthorized = handler;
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

    const method = options.method ?? "GET";
    const headers = new Headers(options.headers);
    let body: string | undefined;

    if (options.body !== undefined) {
      headers.set("Content-Type", "application/json");
      body = JSON.stringify(options.body);
    }

    // Attach the CSRF token only for state-changing methods, and only when the
    // backend has issued one (GET/HEAD are exempt from Django's CSRF checks).
    if (UNSAFE_METHODS.has(method) && !headers.has("X-CSRFToken")) {
      const csrfToken = this.csrfTokenProvider();
      if (csrfToken) {
        headers.set("X-CSRFToken", csrfToken);
      }
    }

    let response: Response;
    try {
      response = await this.fetchImpl(joinUrl(this.baseUrl, options.path, options.query), {
        method,
        headers,
        body,
        signal: options.signal,
        credentials: options.credentials ?? "include",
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
      const error = new ApiError({
        code: codeFromStatus(response.status),
        message: messageFromErrorBody(errorBody, response.status),
        status: response.status,
        details: errorBody,
      });

      if (error.code === "unauthorized" && this.onUnauthorized !== null) {
        try {
          this.onUnauthorized(error);
        } catch {
          // A failing handler must never mask the original API error.
        }
      }

      throw error;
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
