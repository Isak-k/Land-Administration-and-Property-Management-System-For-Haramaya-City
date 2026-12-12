/**
 * Application form types for the applicant-facing submission interface.
 *
 * Fields and service categories are derived exclusively from the approved
 * project proposal for the Haramaya City land administration system.
 * No fields, statuses, or document types are invented here.
 *
 * Back-end shapes (request/response) are intentionally absent until
 * docs/API/API_CONTRACT.md is agreed with the backend developer.
 */

// ---------------------------------------------------------------------------
// Service categories
// (from the approved proposal: land registration, transfer, subdivision,
//  consolidation, mortgage, lease, correction)
// ---------------------------------------------------------------------------

export const SERVICE_CATEGORIES = [
  {
    value: "LAND_REGISTRATION",
    label: "Land registration",
    description: "First-time registration of a parcel and its ownership.",
  },
  {
    value: "OWNERSHIP_TRANSFER",
    label: "Ownership transfer",
    description:
      "Full transfer of ownership from the current holder to a new owner.",
  },
  {
    value: "PARTIAL_TRANSFER",
    label: "Partial transfer / subdivision",
    description:
      "Transfer of part of a parcel, which may create a new parcel after central confirmation.",
  },
  {
    value: "MORTGAGE",
    label: "Mortgage registration",
    description: "Registration of a mortgage or encumbrance on a parcel.",
  },
  {
    value: "LEASE",
    label: "Lease registration",
    description: "Registration of a leasehold interest on a parcel.",
  },
  {
    value: "CORRECTION",
    label: "Record correction",
    description:
      "Correction of an error in an existing land record (spelling, boundary, ownership detail).",
  },
] as const;

export type ServiceCategory = (typeof SERVICE_CATEGORIES)[number]["value"];

// ---------------------------------------------------------------------------
// Applicant personal details
// (matches Person model: name, sex, national ID, DOB, phone, email, address)
// ---------------------------------------------------------------------------

export const SEX_OPTIONS = [
  { value: "MALE", label: "Male" },
  { value: "FEMALE", label: "Female" },
  { value: "OTHER", label: "Other" },
  { value: "PREFER_NOT_TO_SAY", label: "Prefer not to say" },
] as const;

export type Sex = (typeof SEX_OPTIONS)[number]["value"];

export interface ApplicantDetails {
  firstName: string;
  middleName: string;
  lastName: string;
  sex: Sex | "";
  nationalId: string;
  dateOfBirth: string;   // ISO date string YYYY-MM-DD
  phone: string;
  email: string;
  address: string;
}

// ---------------------------------------------------------------------------
// Land location
// ---------------------------------------------------------------------------

export interface LandLocation {
  kebele: string;       // smallest administrative unit in Haramaya
  blockNumber: string;
  plotNumber: string;
  areaInSquareMeters: string; // kept as string for form; validated as number
}

// ---------------------------------------------------------------------------
// Supporting documents
// ---------------------------------------------------------------------------

/**
 * Document attached to a submission before the backend assigns an ID.
 * Files are managed in browser memory only; they are never sent anywhere
 * until the agreed upload endpoint exists.
 */
export interface AttachedDocument {
  /** Unique key for React reconciliation; not a backend ID. */
  localId: string;
  /** User-visible label (e.g. "National ID – front"). */
  description: string;
  file: File;
}

// ---------------------------------------------------------------------------
// Complete application form data (all steps combined)
// ---------------------------------------------------------------------------

export interface ApplicationFormData {
  serviceCategory: ServiceCategory | "";
  applicantDetails: ApplicantDetails;
  landLocation: LandLocation;
  documents: AttachedDocument[];
}

// ---------------------------------------------------------------------------
// Wizard step identifiers
// ---------------------------------------------------------------------------

export type ApplicationStep =
  | "service"        // step 1: choose service category
  | "applicant"      // step 2: applicant personal details
  | "land"           // step 3: land location details
  | "documents"      // step 4: supporting documents
  | "review"         // step 5: review before submit
  | "confirmed";     // step 6: submission recorded (dev-only confirmation)

export const APPLICATION_STEPS: readonly { id: ApplicationStep; label: string }[] = [
  { id: "service",   label: "Service" },
  { id: "applicant", label: "Details" },
  { id: "land",      label: "Location" },
  { id: "documents", label: "Documents" },
  { id: "review",    label: "Review" },
];

export const STEP_ORDER: readonly ApplicationStep[] = [
  "service",
  "applicant",
  "land",
  "documents",
  "review",
];
