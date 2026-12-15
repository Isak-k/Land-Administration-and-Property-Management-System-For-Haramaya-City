/**
 * API-layer types for document management.
 *
 * PROVISIONAL — shapes are inferred from the Django models in
 * apps/documents/models.py. Not confirmed by docs/API/API_CONTRACT.md
 * (which does not yet exist). All consumers use dev-mock data only.
 *
 * Verification status vocabulary is shared with the application layer
 * (see types/application-api.ts) so both views agree on the same values.
 */

import type { DocumentVerificationStatus } from "@/types/application-api";

/** Backend DocumentRequirement — a document an application should provide. */
export interface DocumentRequirementItem {
  id: number;
  name: string;
  code: string;
  /** Null means the requirement applies to every application type. */
  application_type_name: string | null;
  is_mandatory: boolean;
  requires_original_verification: boolean;
  description: string;
  is_active: boolean;
}

/** A stored document as shown in a document list for any role. */
export interface DocumentListItem {
  id: number;
  application_id: number;
  application_reference: string;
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
