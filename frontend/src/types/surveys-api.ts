/**
 * API-layer types for field surveys and GIS deliverables.
 *
 * PROVISIONAL — shapes are inferred from the Django models in
 * apps/surveying/models.py and apps/land/models.py. Not confirmed by
 * docs/API/API_CONTRACT.md (which does not yet exist). All consumers use
 * dev-mock data only.
 *
 * IMPORTANT: this system does NOT perform GIS processing. Survey data is
 * processed by the surveyor in external desktop GIS software (for example
 * QGIS) and only compatible exported files are uploaded through the API.
 * The frontend must never imply that it can run desktop GIS work.
 */

/** Backend SurveyTaskStatus choices (apps/surveying/models.py). */
export type SurveyTaskStatus =
  | "ASSIGNED"
  | "IN_PROGRESS"
  | "SUBMITTED"
  | "RETURNED_FOR_CORRECTION"
  | "APPROVED"
  | "CANCELLED";

export const SURVEY_TASK_STATUS_LABELS: Readonly<
  Record<SurveyTaskStatus, string>
> = {
  ASSIGNED: "Assigned",
  IN_PROGRESS: "In progress",
  SUBMITTED: "Submitted",
  RETURNED_FOR_CORRECTION: "Returned for correction",
  APPROVED: "Approved",
  CANCELLED: "Cancelled",
};

/** Backend GISFileType choices (apps/surveying/models.py). */
export type GISFileType =
  | "GEOJSON"
  | "SHAPEFILE_ZIP"
  | "KML"
  | "GEOTIFF"
  | "PDF"
  | "CSV"
  | "OTHER";

export const GIS_FILE_TYPE_LABELS: Readonly<Record<GISFileType, string>> = {
  GEOJSON: "GeoJSON",
  SHAPEFILE_ZIP: "Zipped shapefile",
  KML: "KML",
  GEOTIFF: "GeoTIFF",
  PDF: "PDF report",
  CSV: "CSV",
  OTHER: "Other",
};

/** Backend SurveyTask — a field survey assigned to a cadastral surveyor. */
export interface SurveyTaskItem {
  id: number;
  application_id: number;
  application_reference: string;
  assigned_surveyor_id: number | null;
  assigned_surveyor_name: string | null;
  scheduled_date: string | null; // ISO date "YYYY-MM-DD"
  status: SurveyTaskStatus;
  instructions: string;
  submitted_at: string | null;
  reviewed_by_name: string | null;
  reviewed_at: string | null;
  review_remarks: string;
  created_at: string;
}

/** Backend GISFile — an uploaded GIS file / report linked to a survey task. */
export interface GISFileItem {
  id: number;
  survey_task_id: number | null;
  land_parcel_reference: string | null;
  file_type: GISFileType;
  original_filename: string;
  checksum_sha256: string;
  uploaded_by_name: string | null;
  notes: string;
  created_at: string;
}

/** Minimal surveyor option used when a manager assigns a task. */
export interface SurveyorOption {
  id: number;
  full_name: string;
}
