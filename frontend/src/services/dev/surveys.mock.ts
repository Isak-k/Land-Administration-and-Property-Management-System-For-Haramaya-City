/**
 * DEVELOPMENT MOCK DATA — Field surveys and GIS deliverables
 *
 * Fixture data used while no backend survey endpoints exist. Used only by
 * dev-aware hooks in features/surveys. Every consumer shows a MockDataNotice.
 *
 * Rules:
 * - Never import from production API-call paths.
 * - Never expose private storage paths, download URLs, or checksum values
 *   that could be used to locate files; GIS files are listed by name only.
 * - Never include parcel coordinates. No GIS geometry endpoint is agreed yet,
 *   so this fixture contains no invented coordinates.
 * - Remove each call site and replace with apiClient.request() once the
 *   agreed endpoint is added to docs/API/API_CONTRACT.md.
 */

import type {
  GISFileItem,
  SurveyTaskItem,
  SurveyorOption,
} from "@/types/surveys-api";
import type { PaginatedResponse } from "@/types/application-api";
import { simulateDelay } from "@/services/dev/applications.mock";

/** Cadastral surveyors a manager may assign tasks to (mock roster). */
export const MOCK_SURVEYORS: SurveyorOption[] = [
  { id: 7, full_name: "Daniel Abebe" },
  { id: 8, full_name: "Hanna Girma" },
];

/** The signed-in surveyor's mock user id (see features/surveys hooks). */
export const MOCK_CURRENT_SURVEYOR_ID = 7;

/** All survey tasks (manager view). */
export const MOCK_SURVEY_TASKS: PaginatedResponse<SurveyTaskItem> = {
  count: 4,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      application_id: 1,
      application_reference: "APP-2026-A1B2C3D4",
      assigned_surveyor_id: 7,
      assigned_surveyor_name: "Daniel Abebe",
      scheduled_date: "2026-12-18",
      status: "ASSIGNED",
      instructions: "Survey the parcel boundary described in the application.",
      submitted_at: null,
      reviewed_by_name: null,
      reviewed_at: null,
      review_remarks: "",
      created_at: "2026-12-12T08:00:00Z",
    },
    {
      id: 2,
      application_id: 2,
      application_reference: "APP-2026-E5F6G7H8",
      assigned_surveyor_id: 7,
      assigned_surveyor_name: "Daniel Abebe",
      scheduled_date: "2026-12-15",
      status: "IN_PROGRESS",
      instructions: "Confirm the boundary markers and record the area.",
      submitted_at: null,
      reviewed_by_name: null,
      reviewed_at: null,
      review_remarks: "",
      created_at: "2026-12-10T09:30:00Z",
    },
    {
      id: 3,
      application_id: 3,
      application_reference: "APP-2026-I9J0K1L2",
      assigned_surveyor_id: 8,
      assigned_surveyor_name: "Hanna Girma",
      scheduled_date: "2026-12-08",
      status: "SUBMITTED",
      instructions: "Subdivide the existing parcel as requested.",
      submitted_at: "2026-12-14T15:20:00Z",
      reviewed_by_name: null,
      reviewed_at: null,
      review_remarks: "",
      created_at: "2026-12-05T11:00:00Z",
    },
    {
      id: 4,
      application_id: 1,
      application_reference: "APP-2026-A1B2C3D4",
      assigned_surveyor_id: 7,
      assigned_surveyor_name: "Daniel Abebe",
      scheduled_date: "2026-11-28",
      status: "RETURNED_FOR_CORRECTION",
      instructions: "Re-check the northern boundary peg spacing.",
      submitted_at: "2026-11-30T12:00:00Z",
      reviewed_by_name: "Yohannes Bekele",
      reviewed_at: "2026-12-01T09:00:00Z",
      review_remarks: "Boundary sketch unclear; please re-submit with the report.",
      created_at: "2026-11-24T10:00:00Z",
    },
  ],
};

/** Survey tasks assigned to the signed-in surveyor (mock: id 7). */
export const MOCK_MY_SURVEY_TASKS: PaginatedResponse<SurveyTaskItem> = {
  count: MOCK_SURVEY_TASKS.results.filter(
    (t) => t.assigned_surveyor_id === MOCK_CURRENT_SURVEYOR_ID,
  ).length,
  next: null,
  previous: null,
  results: MOCK_SURVEY_TASKS.results.filter(
    (t) => t.assigned_surveyor_id === MOCK_CURRENT_SURVEYOR_ID,
  ),
};

/** GIS files / reports uploaded against survey tasks (name-only listing). */
export const MOCK_SURVEY_GIS_FILES: PaginatedResponse<GISFileItem> = {
  count: 2,
  next: null,
  previous: null,
  results: [
    {
      id: 1,
      survey_task_id: 3,
      land_parcel_reference: "LP-2026-000341",
      file_type: "GEOJSON",
      original_filename: "parcel_boundary.geojson",
      checksum_sha256: "",
      uploaded_by_name: "Hanna Girma",
      notes: "Exported from QGIS after the field survey.",
      created_at: "2026-12-14T15:18:00Z",
    },
    {
      id: 2,
      survey_task_id: 3,
      land_parcel_reference: "LP-2026-000341",
      file_type: "PDF",
      original_filename: "survey_report.pdf",
      checksum_sha256: "",
      uploaded_by_name: "Hanna Girma",
      notes: "Signed field survey report.",
      created_at: "2026-12-14T15:19:00Z",
    },
  ],
};

export { simulateDelay };
