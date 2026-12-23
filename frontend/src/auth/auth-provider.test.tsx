import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider, isMissingAuthentication } from "@/auth/auth-provider";
import { useAuth } from "@/auth/use-auth";
import { ApiError } from "@/lib/api/client";
import type { UserProfile } from "@/types/auth";

const { getMeMock, loginMock, logoutMock } = vi.hoisted(() => ({
  getMeMock: vi.fn(),
  loginMock: vi.fn(),
  logoutMock: vi.fn(),
}));

vi.mock("@/services/auth", () => ({
  getMe: getMeMock,
  login: loginMock,
  logout: logoutMock,
}));

const { unauthorizedRef } = vi.hoisted(() => ({
  unauthorizedRef: { handler: null as ((error: unknown) => void) | null },
}));

// Replace only the client instance; keep the real ApiError class so the
// provider's `instanceof ApiError` checks remain meaningful.
vi.mock("@/lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api")>();
  return {
    ...actual,
    apiClient: {
      setOnUnauthorized(handler: ((error: unknown) => void) | null) {
        unauthorizedRef.handler = handler;
      },
    },
  };
});

function makeProfile(overrides: Partial<UserProfile> = {}): UserProfile {
  return {
    id: 1,
    email: "officer@example.com",
    full_name: "Officer One",
    is_active: true,
    is_staff: true,
    is_superuser: false,
    role: { code: "MANAGER", name: "Manager" },
    person: null,
    ...overrides,
  };
}

function Harness() {
  const { status, role, user, authenticated, logout } = useAuth();
  return (
    <div>
      <span data-testid="status">{status}</span>
      <span data-testid="role">{role ?? "none"}</span>
      <span data-testid="user">{user?.full_name ?? "none"}</span>
      <span data-testid="authenticated">{String(authenticated)}</span>
      <button type="button" onClick={() => void logout()}>
        Logout
      </button>
    </div>
  );
}

function renderProvider() {
  return render(
    <AuthProvider>
      <Harness />
    </AuthProvider>,
  );
}

/** Renders under React StrictMode to reproduce the double-mounted effect. */
function renderProviderStrict() {
  return render(
    <StrictMode>
      <AuthProvider>
        <Harness />
      </AuthProvider>
    </StrictMode>,
  );
}

/** The exact response DRF returns for an anonymous request (SessionAuthentication). */
function missingAuthentication403(): ApiError {
  return new ApiError({
    code: "forbidden",
    message: "Authentication credentials were not provided.",
    status: 403,
    details: { detail: "Authentication credentials were not provided." },
  });
}

describe("AuthProvider", () => {
  beforeEach(() => {
    getMeMock.mockReset();
    loginMock.mockReset();
    logoutMock.mockReset();
    unauthorizedRef.handler = null;
  });

  it("starts in loading and hydrates the session exactly once on success", async () => {
    getMeMock.mockResolvedValue(makeProfile());

    renderProvider();

    expect(screen.getByTestId("status")).toHaveTextContent("loading");

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(screen.getByTestId("role")).toHaveTextContent("MANAGER");
    expect(screen.getByTestId("user")).toHaveTextContent("Officer One");
    expect(screen.getByTestId("authenticated")).toHaveTextContent("true");
    expect(getMeMock).toHaveBeenCalledTimes(1);
  });

  it("resolves to unauthenticated when the initial /me request returns 401", async () => {
    getMeMock.mockRejectedValue(
      new ApiError({ code: "unauthorized", message: "Not authenticated.", status: 401 }),
    );

    renderProvider();

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("unauthenticated"),
    );
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
  });

  it("hydrates a recognized backend role code", async () => {
    getMeMock.mockResolvedValue(makeProfile({ role: { code: "APPLICANT", name: "Applicant" } }));

    renderProvider();

    await waitFor(() => expect(screen.getByTestId("role")).toHaveTextContent("APPLICANT"));
  });

  it("maps an unrecognized backend role code to UNKNOWN", async () => {
    getMeMock.mockResolvedValue(makeProfile({ role: { code: "SUPERUSER", name: "Ops" } }));

    renderProvider();

    await waitFor(() => expect(screen.getByTestId("role")).toHaveTextContent("UNKNOWN"));
  });

  it("keeps a null business role as no role", async () => {
    getMeMock.mockResolvedValue(makeProfile({ role: null }));

    renderProvider();

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(screen.getByTestId("role")).toHaveTextContent("none");
  });

  it("clears the session when logging out", async () => {
    const user = userEvent.setup();
    getMeMock.mockResolvedValue(makeProfile());
    logoutMock.mockResolvedValue(undefined);

    renderProvider();
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );

    await user.click(screen.getByRole("button", { name: "Logout" }));

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("unauthenticated"),
    );
    expect(screen.getByTestId("role")).toHaveTextContent("none");
  });

  it("invalidates a live session when a genuine 401 arrives mid-session", async () => {
    getMeMock.mockResolvedValue(makeProfile());

    renderProvider();
    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );

    act(() => {
      unauthorizedRef.handler?.(new ApiError({ code: "unauthorized", message: "expired", status: 401 }));
    });

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("unauthenticated"),
    );
  });
});

describe("isMissingAuthentication", () => {
  it("detects DRF's 403 missing-credentials response", () => {
    expect(isMissingAuthentication(missingAuthentication403())).toBe(true);
  });

  it("does not treat a 401 as a missing-credentials 403", () => {
    expect(
      isMissingAuthentication(
        new ApiError({ code: "unauthorized", message: "Not authenticated.", status: 401 }),
      ),
    ).toBe(false);
  });

  it("does not treat an ordinary permission 403 as a missing session", () => {
    expect(
      isMissingAuthentication(
        new ApiError({
          code: "forbidden",
          message: "You do not have permission to perform this action.",
          status: 403,
          details: { detail: "You do not have permission to perform this action." },
        }),
      ),
    ).toBe(false);
  });
});

describe("session bootstrap under React StrictMode", () => {
  beforeEach(() => {
    getMeMock.mockReset();
    loginMock.mockReset();
    logoutMock.mockReset();
    unauthorizedRef.handler = null;
  });

  // Regression: React StrictMode mounts effects twice in development. The
  // bootstrap previously discarded the single in-flight request's result on
  // the first cleanup and never started a second one, so an anonymous backend
  // (403 "Authentication credentials were not provided.") left the app stuck
  // on "Checking your session…" forever.
  it("exits loading to unauthenticated for the 403 missing-auth response", async () => {
    getMeMock.mockRejectedValue(missingAuthentication403());

    renderProviderStrict();

    expect(screen.getByTestId("status")).toHaveTextContent("loading");

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("unauthenticated"),
    );
    expect(screen.getByTestId("authenticated")).toHaveTextContent("false");
    expect(getMeMock).toHaveBeenCalledTimes(1);
  });

  it("exits loading to unauthenticated on an unexpected probe failure", async () => {
    getMeMock.mockRejectedValue(
      new ApiError({ code: "server", message: "Boom.", status: 500 }),
    );

    renderProviderStrict();

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("unauthenticated"),
    );
  });

  it("hydrates the session without duplicating the request", async () => {
    getMeMock.mockResolvedValue(makeProfile());

    renderProviderStrict();

    await waitFor(() =>
      expect(screen.getByTestId("status")).toHaveTextContent("authenticated"),
    );
    expect(screen.getByTestId("role")).toHaveTextContent("MANAGER");
    expect(getMeMock).toHaveBeenCalledTimes(1);
  });
});
