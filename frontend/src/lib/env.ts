import { z } from "zod";

/**
 * Typed, validated environment configuration.
 *
 * Only VITE_-prefixed variables are available. Values are compiled into the
 * client bundle, so they must never contain secrets or credentials.
 */
const EnvSchema = z.object({
  VITE_API_BASE_URL: z
    .string()
    .trim()
    .refine(
      (value) => value === "" || URL.canParse(value),
      {
        message:
          "VITE_API_BASE_URL must be an http(s) URL or an empty string (see frontend/.env.example)",
      },
    )
    .default(""),
  VITE_APP_NAME: z.string().trim().min(1).default("Haramaya Land Administration Portal"),
});

export type Env = z.infer<typeof EnvSchema>;

function parseEnv(raw: Record<string, unknown>): Env {
  const result = EnvSchema.safeParse({
    VITE_API_BASE_URL: import.meta.env.VITE_API_BASE_URL,
    VITE_APP_NAME: import.meta.env.VITE_APP_NAME,
    ...raw,
  });

  if (!result.success) {
    const issues = result.error.issues
      .map((issue) => `${issue.path.join(".")}: ${issue.message}`)
      .join("; ");
    throw new Error(`Invalid frontend environment configuration. ${issues}`);
  }

  return result.data;
}

export const env: Env = parseEnv({});
