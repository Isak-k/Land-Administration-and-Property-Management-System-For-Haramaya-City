/**
 * DEVELOPMENT MOCK DATA — Documents
 *
 * Fixture data used while no backend document endpoints exist. Used only by
 * dev-aware hooks in features/documents. Every consumer shows a
 * MockDataNotice and labels the data as development mock data.
 *
 * Rules:
 * - Never import from production API-call paths.
 * - Never expose private storage paths or download URLs; documents are
 *   listed by name only until an authorized backend endpoint exists.
 */

import type {
  DocumentListItem,
  DocumentRequirementItem,
} from "@/types/documents-api";
import type { PaginatedResponse } from "@/types/application-api";
import { simulateDelay } from "@/services/dev/applications.mock";

export const MOCK_DOCUMENT_REQUIREMENTS: DocumentRequirementItem[] = [
  {
    id: 1,
    name: "National ID card",
    code: "NATIONAL_ID",
    application_type_name: null,
    is_mandatory: true,
    requires_original_verification: true,
    description: "A clear scan of the applicant's national identity card.",
    is_active: true,
  },
  {
    id: 2,
    name: "Land location sketch",
    code: "LAND_SKETCH",
    application_type_name: null,
    is_mandatory: true,
    requires_original_verification: false,
    description: "A sketch or plan showing the location of the land.",
    is_active: true,
  },
  {
    id: 3,
    name: "Sale agreement",
    code: "SALE_AGREEMENT",
    application_type_name: "Ownership transfer",
    is_mandatory: true,
    requires_original_verification: true,
    description: "Signed agreement between the current and new owner.",
    is_active: true,
  },
  {
    id: 4,
    name: "Mortgage deed",
    code: "MORTGAGE_DEED",
    application_type_name: "Mortgage registration",
    is_mandatory: false,
    requires_original_verification: true,
    description: "The mortgage instrument to be registered against the parcel.",
    is_active: true,
  },
];

export const MOCK_MY_DOCUMENTS: PaginatedResponse<DocumentListItem> = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      title: "National ID",
      original_filename: "national_id.pdf",
      content_type: "application/pdf",
      size_bytes: 102400,
      requirement_name: "National ID card",
      verification_status: "PENDING",
      original_seen: false,
      verified_by_name: null,
      verified_at: null,
      remarks: "",
    },
    {
      id: 2,
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      title: "Land sketch",
      original_filename: "land_sketch.png",
      content_type: "image/png",
      size_bytes: 204800,
      requirement_name: "Land location sketch",
      verification_status: "VERIFIED",
      original_seen: true,
      verified_by_name: "Fatima Hassen",
      verified_at: "2026-10-16T10:15:00Z",
      remarks: "Original inspected and confirmed.",
    },
  ],
};

/** Documents awaiting Registration Officer verification (PENDING only). */
export const MOCK_DOCUMENTS_FOR_REVIEW: PaginatedResponse<DocumentListItem> = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      title: "National ID",
      original_filename: "national_id.pdf",
      content_type: "application/pdf",
      size_bytes: 102400,
      requirement_name: "National ID card",
      verification_status: "PENDING",
      original_seen: false,
      verified_by_name: null,
      verified_at: null,
      remarks: "",
    },
    {
      id: 4,
      application_id: 1,
      application_reference: "APP-2026-A1B2C3D4",
      title: "Sale agreement",
      original_filename: "sale_agreement.pdf",
      content_type: "application/pdf",
      size_bytes: 358400,
      requirement_name: "Sale agreement",
      verification_status: "PENDING",
      original_seen: false,
      verified_by_name: null,
      verified_at: null,
      remarks: "",
    },
  ],
};

/** All stored documents (manager oversight view). */
export const MOCK_ALL_DOCUMENTS: PaginatedResponse<DocumentListItem> = {
  count: 4,
  next: null,
  previous: null,
  results: [
    ...MOCK_MY_DOCUMENTS.results,
    ...MOCK_DOCUMENTS_FOR_REVIEW.results.filter(
      (doc) => !MOCK_MY_DOCUMENTS.results.some((d) => d.id === doc.id),
    ),
  ],
};

export { simulateDelay };
