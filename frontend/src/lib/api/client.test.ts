import { describe, expect, it, vi } from "vitest";
import { ApiError, ApiClient } from "@/lib/api/client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function clientWith(
  baseUrl: string,
  impl: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>,
) {
  return new ApiClient(baseUrl, impl);
}

describe("ApiClient", () => {
  it("fails fast when the API base URL is not configured", async () => {
    const client = clientWith("", vi.fn());
    await expect(client.request({ path: "/health/" })).rejects.toMatchObject({
      name: "ApiError",
      code: "not_configured",
      status: null,
    });
  });

  it("joins base URL, path, and query string for successful requests", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));
    const client = clientWith("http://backend.example/api/", fetchImpl);

    const result = await client.request<{ status: string }>({
      path: "health/",
      query: { verbose: "true", omit: null },
    });

    expect(result).toEqual({ status: "ok" });
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://backend.example/api/health/?verbose=true",
      expect.objectContaining({ method: "GET" }),
    );
  });

  it("sends JSON bodies with a JSON content type", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}, 201));
    const client = clientWith("http://backend.example/api", fetchImpl);

    await client.request({
      method: "POST",
      path: "/health/",
      body: { note: "example" },
    });

    const [, init] = fetchImpl.mock.calls[0] as unknown as [
      RequestInfo,
      RequestInit,
    ];
    expect(init.method).toBe("POST");
    expect(init.body).toBe(JSON.stringify({ note: "example" }));
    expect(new Headers(init.headers).get("Content-Type")).toBe(
      "application/json",
    );
  });

  it("maps error responses to the shared ApiError shape", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: "Not found." }, 404));
    const client = clientWith("http://backend.example/api", fetchImpl);

    const failure = await client
      .request({ path: "/health/" })
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(ApiError);
    expect(failure).toMatchObject({
      code: "not_found",
      status: 404,
      message: "Not found.",
    });
  });

  it("reports network failures as network errors", async () => {
    const client = clientWith(
      "http://backend.example/api",
      vi.fn().mockRejectedValue(new TypeError("fetch failed")),
    );

    await expect(client.request({ path: "/health/" })).rejects.toMatchObject({
      code: "network",
      status: null,
    });
  });

  it("treats 204 responses as empty payloads", async () => {
    const client = clientWith(
      "http://backend.example/api",
      vi.fn().mockResolvedValue(new Response(null, { status: 204 })),
    );
    await expect(client.request({ method: "DELETE", path: "/health/" })).resolves.toBeUndefined();
  });

  it("sends credentials: include by default so the session cookie is sent", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));
    const client = clientWith("http://backend.example/api", fetchImpl);

    await client.request({ path: "/auth/me/" });

    const [, init] = fetchImpl.mock.calls[0] as unknown as [RequestInfo, RequestInit];
    expect(init.credentials).toBe("include");
  });

  it("attaches the CSRF token header to unsafe methods when a token exists", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}, 201));
    const client = new ApiClient(
      "http://backend.example/api",
      fetchImpl,
      () => "csrf-token-123",
    );

    await client.request({ method: "POST", path: "/auth/login/", body: {} });

    const [, init] = fetchImpl.mock.calls[0] as unknown as [RequestInfo, RequestInit];
    expect(new Headers(init.headers).get("X-CSRFToken")).toBe("csrf-token-123");
  });

  it("does not attach the CSRF header to safe GET requests", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({ status: "ok" }));
    const client = new ApiClient(
      "http://backend.example/api",
      fetchImpl,
      () => "csrf-token-123",
    );

    await client.request({ path: "/auth/me/" });

    const [, init] = fetchImpl.mock.calls[0] as unknown as [RequestInfo, RequestInit];
    expect(new Headers(init.headers).has("X-CSRFToken")).toBe(false);
  });

  it("omits the CSRF header when no token is available", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}, 201));
    const client = new ApiClient("http://backend.example/api", fetchImpl, () => null);

    await client.request({ method: "POST", path: "/auth/logout/" });

    const [, init] = fetchImpl.mock.calls[0] as unknown as [RequestInfo, RequestInit];
    expect(new Headers(init.headers).has("X-CSRFToken")).toBe(false);
  });

  it("reads the CSRF token from the csrftoken cookie by default", async () => {
    document.cookie = "csrftoken=cookie-value";
    const fetchImpl = vi.fn().mockResolvedValue(jsonResponse({}, 201));
    const client = clientWith("http://backend.example/api", fetchImpl);

    try {
      await client.request({ method: "POST", path: "/auth/login/", body: {} });
      const [, init] = fetchImpl.mock.calls[0] as unknown as [RequestInfo, RequestInit];
      expect(new Headers(init.headers).get("X-CSRFToken")).toBe("cookie-value");
    } finally {
      document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
    }
  });

  it("notifies the unauthorized handler on 401 responses", async () => {
    const handler = vi.fn();
    const client = clientWith(
      "http://backend.example/api",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "Not authenticated." }, 401)),
    );
    client.setOnUnauthorized(handler);

    await expect(client.request({ path: "/auth/me/" })).rejects.toMatchObject({
      code: "unauthorized",
    });
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it("does not notify the unauthorized handler for 403 or 500 responses", async () => {
    const forbiddenHandler = vi.fn();
    const forbiddenClient = clientWith(
      "http://backend.example/api",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "Forbidden." }, 403)),
    );
    forbiddenClient.setOnUnauthorized(forbiddenHandler);
    await expect(forbiddenClient.request({ path: "/x/" })).rejects.toMatchObject({
      code: "forbidden",
    });
    expect(forbiddenHandler).not.toHaveBeenCalled();

    const serverHandler = vi.fn();
    const serverClient = clientWith(
      "http://backend.example/api",
      vi.fn().mockResolvedValue(jsonResponse({ detail: "Boom." }, 500)),
    );
    serverClient.setOnUnauthorized(serverHandler);
    await expect(serverClient.request({ path: "/x/" })).rejects.toMatchObject({
      code: "server",
    });
    expect(serverHandler).not.toHaveBeenCalled();
  });
});
