/**
 * API-layer types for application management responses.
 *
 * PROVISIONAL — these shapes are inferred from the backend Django models in
 * apps/applications/, apps/documents/, and apps/accounts/. They are NOT
 * confirmed by docs/API/API_CONTRACT.md (which does not yet exist). Every
 * field here will be verified and corrected once the backend developer
 * publishes the agreed serializer shapes.
 *
 * Do NOT rely on these types for production API calls until the contract
 * is agreed. All current consumers use dev-mock data only.
 */

/** Backend ApplicationStatus choices (from apps/applications/models.py). */
export type ApplicationStatus =
  | "DRAFT"
  | "SUBMITTED"
  | "UNDER_REVIEW"
  | "RETURNED_FOR_CORRECTION"
  | "ACCEPTED"
  | "REJECTED"
  | "SURVEY_REQUIRED"
  | "SURVEY_SUBMITTED"
  | "SUBMITTED_TO_CENTRAL"
  | "CERTIFICATE_RECEIVED"
  | "COMPLETED"
  | "WITHDRAWN";

export const APPLICATION_STATUS_LABELS: Readonly<Record<ApplicationStatus, string>> = {
  DRAFT: "Draft",
  SUBMITTED: "Submitted",
  UNDER_REVIEW: "Under review",
  RETURNED_FOR_CORRECTION: "Returned for correction",
  ACCEPTED: "Accepted",
  REJECTED: "Rejected",
  SURVEY_REQUIRED: "Survey required",
  SURVEY_SUBMITTED: "Survey results submitted",
  SUBMITTED_TO_CENTRAL: "Submitted to central authority",
  CERTIFICATE_RECEIVED: "Certificate received",
  COMPLETED: "Completed",
  WITHDRAWN: "Withdrawn",
};

/** Which status values are terminal (no further transitions). */
export const TERMINAL_STATUSES: readonly ApplicationStatus[] = [
  "COMPLETED",
  "REJECTED",
  "WITHDRAWN",
];

/** Backend ApplicationChannel choices. */
export type ApplicationChannel = "ONLINE" | "WALK_IN";

/** Backend ParticipantRole choices. */
export type ParticipantRole =
  | "APPLICANT"
  | "JOINT_APPLICANT"
  | "REPRESENTATIVE"
  | "WITNESS"
  | "OTHER";

export const PARTICIPANT_ROLE_LABELS: Readonly<Record<ParticipantRole, string>> = {
  APPLICANT: "Applicant",
  JOINT_APPLICANT: "Joint applicant",
  REPRESENTATIVE: "Representative",
  WITNESS: "Witness",
  OTHER: "Other",
};

/** Backend DocumentVerificationStatus choices. */
export type DocumentVerificationStatus = "PENDING" | "VERIFIED" | "REJECTED";

export const DOCUMENT_VERIFICATION_LABELS: Readonly<
  Record<DocumentVerificationStatus, string>
> = {
  PENDING: "Pending verification",
  VERIFIED: "Verified",
  REJECTED: "Rejected",
};

// ---------------------------------------------------------------------------
// Person snapshot (subset of Person model)
// ---------------------------------------------------------------------------

export interface PersonSnapshot {
  id: number;
  full_name: string;
  national_id: string | null;
  phone: string;
  email: string;
  sex: string;
  date_of_birth: string | null;
  address: string;
}

// ---------------------------------------------------------------------------
// Participant
// ---------------------------------------------------------------------------

export interface ApplicationParticipantItem {
  id: number;
  person: PersonSnapshot;
  participant_role: ParticipantRole;
  is_primary: boolean;
  remarks: string;
}

// ---------------------------------------------------------------------------
// Document items
// ---------------------------------------------------------------------------

export interface ApplicationDocumentItem {
  id: number;
  title: string;
  original_filename: string;
  content_type: string;
  size_bytes: number | null;
  requirement_name: string | null;
  verification_status: DocumentVerificationStatus;
  original_seen: boolean;
  verified_by_name: string | null;
  verified_at: string | null;
  remarks: string;
}

// ---------------------------------------------------------------------------
// Application list item (returned by list endpoint)
// ---------------------------------------------------------------------------

export interface ApplicationListItem {
  id: number;
  reference_number: string;
  application_type_name: string;
  application_type_code: string;
  channel: ApplicationChannel;
  status: ApplicationStatus;
  submitted_at: string | null;
  created_at: string;
  primary_applicant_name: string | null;
}

// ---------------------------------------------------------------------------
// Application detail (returned by retrieve endpoint)
// ---------------------------------------------------------------------------

export interface ApplicationDetail extends ApplicationListItem {
  decision_reason: string;
  notes: string;
  created_by_name: string | null;
  participants: ApplicationParticipantItem[];
  documents: ApplicationDocumentItem[];
}

// ---------------------------------------------------------------------------
// Paginated list response (DRF PageNumberPagination default shape)
// ---------------------------------------------------------------------------

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
