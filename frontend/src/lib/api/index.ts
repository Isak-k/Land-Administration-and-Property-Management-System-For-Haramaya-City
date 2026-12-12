import { env } from "@/lib/env";
import { ApiClient } from "@/lib/api/client";

/** Application-wide API client bound to the configured environment. */
export const apiClient = new ApiClient(env.VITE_API_BASE_URL);

export { ApiError } from "@/lib/api/client";
export type { RequestOptions } from "@/lib/api/client";
