/**
 * Turns an appointment API failure into a short, user-facing message.
 *
 * The shared API client only surfaces a top-level ``detail``/``message`` string
 * (see lib/api/client.ts), so field-level DRF validation errors would otherwise
 * read as a generic "Request failed with status 400." This helper inspects the
 * structured ``details`` body and maps the appointment/booking fields to
 * understandable labels, with dedicated copy for 401/403/404.
 */

import { ApiError } from "@/lib/api/client";

/** Friendly labels for DRF field keys returned by the appointment endpoints. */
const FIELD_LABELS: Record<string, string> = {
  slot: "Time slot",
  application: "Application",
  purpose: "Purpose",
  notes: "Notes",
  status: "Status",
  reason: "Reason",
  date: "Date",
  // Schedule configuration fields (docs/API/API_CONTRACT.md §13.6).
  name: "Schedule name",
  office_location: "Office location",
  working_days: "Working days",
  start_time: "Opening time",
  end_time: "Closing time",
  slot_duration_minutes: "Slot duration",
  default_capacity: "Capacity",
  effective_from: "Effective from",
  effective_to: "Effective to",
  // Built-in DRF key for non-field errors; rendered without a label prefix.
  non_field_errors: "",
  detail: "",
};

/** Flatten a DRF error value (string | string[] | nested object) to strings. */
function collectMessages(value: unknown): string[] {
  if (typeof value === "string") {
    return [value];
  }
  if (Array.isArray(value)) {
    return value.flatMap(collectMessages);
  }
  if (value !== null && typeof value === "object") {
    return Object.values(value as Record<string, unknown>).flatMap(
      collectMessages,
    );
  }
  return [];
}

/** Build a readable sentence from a DRF field-error object, or null. */
function messagesFromDetails(details: unknown): string | null {
  if (details === null || typeof details !== "object" || Array.isArray(details)) {
    return null;
  }
  const parts: string[] = [];
  for (const [key, value] of Object.entries(details as Record<string, unknown>)) {
    const messages = collectMessages(value);
    if (messages.length === 0) {
      continue;
    }
    const label = key in FIELD_LABELS ? FIELD_LABELS[key] : key;
    parts.push(label ? `${label}: ${messages.join(" ")}` : messages.join(" "));
  }
  return parts.length > 0 ? parts.join(" ") : null;
}

/** A display-safe, human-readable message for any appointment failure. */
export function describeAppointmentError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case "unauthorized":
        return "Your session has expired. Please sign in again.";
      case "forbidden":
        return error.message || "You do not have permission to perform this action.";
      case "not_found":
        return "This appointment could not be found.";
      case "validation":
        return messagesFromDetails(error.details) ?? error.message;
      case "not_configured":
      case "network":
      case "server":
      case "unknown":
      default:
        return error.message;
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return "The request could not be completed. Please try again.";
}
