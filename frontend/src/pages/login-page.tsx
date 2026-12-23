import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Landmark, Lock } from "lucide-react";
import { useAuth } from "@/auth/use-auth";
import { ApiError } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormField } from "@/features/applications/form-field";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { ROLE_CODES, ROLE_LABELS, type RoleCode } from "@/types/roles";
import { env } from "@/lib/env";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/**
 * Sign-in form schema. Mirrors the backend contract (docs/API/API_CONTRACT.md
 * §5.1): ``email`` + ``password``. Validation here is only for immediate
 * feedback; the backend remains authoritative.
 */
const LoginSchema = z.object({
  email: z
    .string()
    .min(1, "Email is required.")
    .refine((v) => EMAIL_PATTERN.test(v), { message: "Enter a valid email address." }),
  password: z.string().min(1, "Password is required."),
});

type LoginValues = z.infer<typeof LoginSchema>;

/**
 * Sign-in page.
 *
 * Collects real credentials and authenticates against POST /api/auth/login/
 * (session-cookie based). CSRF is bootstrapped by the auth service before the
 * login POST. On success the session state is updated and the user is routed
 * to /dashboard. No credentials are persisted anywhere on the client.
 *
 * The role chooser below is a clearly labeled development preview for
 * inspecting dashboards and navigation; it is hidden in production builds and
 * is not an authentication mechanism.
 */
export function LoginPage() {
  const { authenticated, login, enterRolePreview } = useAuth();
  const navigate = useNavigate();
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(LoginSchema),
    defaultValues: { email: "", password: "" },
  });

  if (authenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  async function onSubmit(values: LoginValues) {
    setFormError(null);
    try {
      // Updates the auth state only after the backend confirms the credentials.
      await login(values.email, values.password);
      navigate("/dashboard", { replace: true });
    } catch (error) {
      if (error instanceof ApiError) {
        // 401 is the documented response for wrong password / unknown email /
        // inactive account (no account enumeration).
        setFormError(error.code === "unauthorized" ? "Invalid credentials." : error.message);
      } else {
        setFormError("Something went wrong. Please try again.");
      }
    }
  }

  const showPreview = import.meta.env.DEV;

  return (
    <PageContainer
      title="Sign in"
      description="Authorized staff and applicants sign in to the Haramaya land administration portal."
    >
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Landmark className="size-5 text-primary" aria-hidden="true" />
            {env.VITE_APP_NAME}
          </CardTitle>
          <CardDescription>
            Enter your registered email address and password to continue.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          <form
            onSubmit={(e) => void handleSubmit(onSubmit)(e)}
            noValidate
            aria-label="Sign in"
            className="flex flex-col gap-4"
          >
            {formError ? (
              <p role="alert" className="text-sm text-destructive">
                {formError}
              </p>
            ) : null}

            <FormField id="email" label="Email" required error={errors.email?.message}>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                aria-required="true"
                aria-invalid={!!errors.email}
                aria-describedby={errors.email ? "email-error" : undefined}
                {...register("email")}
              />
            </FormField>

            <FormField id="password" label="Password" required error={errors.password?.message}>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                aria-required="true"
                aria-invalid={!!errors.password}
                aria-describedby={errors.password ? "password-error" : undefined}
                {...register("password")}
              />
            </FormField>

            <Button type="submit" disabled={isSubmitting} className="self-start">
              {isSubmitting ? "Signing in…" : "Sign in"}
            </Button>
          </form>

          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Lock className="size-4 shrink-0" aria-hidden="true" />
            Records, applicant information, and GIS data in this system are
            confidential and restricted to authorized accounts.
          </p>

          <Button asChild variant="outline" className="self-start">
            <Link to="/">Back to the portal overview</Link>
          </Button>
        </CardContent>
      </Card>

      {showPreview ? (
        <Card data-testid="role-preview">
          <CardHeader>
            <CardTitle>Development preview — not authentication</CardTitle>
            <CardDescription>
              Choose a provisional role to inspect that role&apos;s navigation
              and dashboard layout. This control is development-only, involves
              no credentials, and loads no data.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-2">
            {ROLE_CODES.map((code: RoleCode) => (
              <Button
                key={code}
                variant="secondary"
                onClick={() => {
                  enterRolePreview(code);
                  navigate("/dashboard");
                }}
              >
                {ROLE_LABELS[code]}
              </Button>
            ))}
          </CardContent>
        </Card>
      ) : null}
    </PageContainer>
  );
}
