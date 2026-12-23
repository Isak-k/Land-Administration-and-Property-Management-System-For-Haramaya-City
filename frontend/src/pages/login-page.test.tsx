import { RouterProvider, createMemoryRouter } from "react-router";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { LoginPage } from "@/pages/login-page";
import { renderWithProviders } from "@/test/test-utils";
import { ApiError } from "@/lib/api";
import type { UserProfile } from "@/types/auth";

const { loginMock } = vi.hoisted(() => ({ loginMock: vi.fn() }));

vi.mock("@/services/auth", () => ({
  getMe: vi.fn(),
  login: loginMock,
  logout: vi.fn(),
}));

const PROFILE: UserProfile = {
  id: 1,
  email: "officer@example.com",
  full_name: "Officer One",
  is_active: true,
  is_staff: true,
  is_superuser: false,
  role: { code: "REGISTRATION_OFFICER", name: "Registration Officer" },
  person: null,
};

function renderLogin() {
  const router = createMemoryRouter(
    [
      { path: "/login", element: <LoginPage /> },
      { path: "/dashboard", element: <h1>Dashboard home</h1> },
    ],
    { initialEntries: ["/login"] },
  );
  return renderWithProviders(<RouterProvider router={router} />, { authRole: null });
}

describe("LoginPage", () => {
  beforeEach(() => {
    loginMock.mockReset();
  });

  it("signs in with the entered credentials and navigates to the dashboard", async () => {
    const user = userEvent.setup();
    loginMock.mockResolvedValue(PROFILE);

    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "officer@example.com");
    await user.type(screen.getByLabelText(/password/i), "secret");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(
      await screen.findByRole("heading", { name: "Dashboard home" }),
    ).toBeInTheDocument();
    expect(loginMock).toHaveBeenCalledWith("officer@example.com", "secret");
  });

  it("shows a clear error for invalid credentials", async () => {
    const user = userEvent.setup();
    loginMock.mockRejectedValue(
      new ApiError({ code: "unauthorized", message: "Invalid credentials.", status: 401 }),
    );

    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "officer@example.com");
    await user.type(screen.getByLabelText(/password/i), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid credentials.");
    expect(screen.queryByRole("heading", { name: "Dashboard home" })).toBeNull();
  });

  it("blocks submission and reports validation errors for empty fields", async () => {
    const user = userEvent.setup();

    renderLogin();

    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Email is required.")).toBeInTheDocument();
    expect(screen.getByText("Password is required.")).toBeInTheDocument();
    expect(loginMock).not.toHaveBeenCalled();
  });

  it("rejects a malformed email address before calling the API", async () => {
    const user = userEvent.setup();

    renderLogin();

    await user.type(screen.getByLabelText(/email/i), "not-an-email");
    await user.type(screen.getByLabelText(/password/i), "secret");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(loginMock).not.toHaveBeenCalled();
  });
});
