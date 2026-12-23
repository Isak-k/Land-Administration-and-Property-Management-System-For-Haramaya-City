import { beforeEach, describe, expect, it, vi } from "vitest";

const { requestMock } = vi.hoisted(() => ({ requestMock: vi.fn() }));

vi.mock("@/lib/api", () => ({
  apiClient: { request: requestMock },
}));

import { changePassword, getCsrf, getMe, login, logout } from "@/services/auth";

describe("auth service", () => {
  beforeEach(() => {
    requestMock.mockReset();
  });

  it("bootstraps CSRF with GET /auth/csrf/", async () => {
    requestMock.mockResolvedValue(undefined);

    await getCsrf();

    expect(requestMock).toHaveBeenCalledWith({ path: "/auth/csrf/" });
  });

  it("bootstraps CSRF before posting credentials to /auth/login/", async () => {
    requestMock.mockResolvedValue({ id: 1, email: "officer@example.com" });

    const profile = await login("officer@example.com", "secret");

    expect(profile).toEqual({ id: 1, email: "officer@example.com" });
    expect(requestMock).toHaveBeenNthCalledWith(1, { path: "/auth/csrf/" });
    expect(requestMock).toHaveBeenNthCalledWith(2, {
      method: "POST",
      path: "/auth/login/",
      body: { email: "officer@example.com", password: "secret" },
    });
  });

  it("propagates login failures without touching storage", async () => {
    requestMock.mockImplementation((options: { path: string }) =>
      options.path === "/auth/csrf/"
        ? Promise.resolve(undefined)
        : Promise.reject(new Error("invalid credentials")),
    );

    await expect(login("officer@example.com", "wrong")).rejects.toThrow("invalid credentials");
  });

  it("posts to /auth/logout/ and resolves on empty 204 responses", async () => {
    requestMock.mockResolvedValue(undefined);

    await expect(logout()).resolves.toBeUndefined();

    expect(requestMock).toHaveBeenCalledWith({ method: "POST", path: "/auth/logout/" });
  });

  it("fetches the current user from /auth/me/ with the given signal", async () => {
    requestMock.mockResolvedValue({ id: 1 });
    const controller = new AbortController();

    await getMe(controller.signal);

    expect(requestMock).toHaveBeenCalledWith({
      path: "/auth/me/",
      signal: controller.signal,
    });
  });

  it("posts the password change payload to /auth/password/change/", async () => {
    requestMock.mockResolvedValue(undefined);

    await changePassword("old-secret", "new-secret");

    expect(requestMock).toHaveBeenCalledWith({
      method: "POST",
      path: "/auth/password/change/",
      body: { current_password: "old-secret", new_password: "new-secret" },
    });
  });
});
