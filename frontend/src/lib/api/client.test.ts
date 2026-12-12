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
});
