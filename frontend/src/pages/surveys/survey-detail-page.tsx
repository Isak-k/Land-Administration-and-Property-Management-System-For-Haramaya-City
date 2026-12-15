import { useState } from "react";
import { Link, useParams } from "react-router";
import {
  ArrowLeft,
  CheckCircle2,
  ClipboardList,
  FileText,
  PlayCircle,
  RotateCcw,
  Upload,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { SurveyStatusBadge } from "@/features/surveys/survey-status-badge";
import { GisFileTypeBadge } from "@/features/surveys/gis-file-type-badge";
import {
  useSurveyGisFiles,
  useSurveyTaskDetail,
} from "@/features/surveys/use-surveys";
import { useAuth } from "@/auth/use-auth";
import {
  GIS_FILE_TYPE_LABELS,
  type GISFileType,
  type SurveyTaskStatus,
} from "@/types/surveys-api";

interface DetailRowProps {
  label: string;
  value: string;
}

function DetailRow({ label, value }: DetailRowProps) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="w-44 shrink-0 text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value || "—"}</dd>
    </div>
  );
}

function formatDate(value: string | null): string {
  if (!value) return "—";
  return value.slice(0, 10);
}

/**
 * Survey task details page.
 *
 * Reached by Managers and Cadastral Surveyors. Surveyors record progress and
 * submit field results (including GIS exports produced in external desktop
 * software such as QGIS). Managers approve or return a task for correction.
 * All actions are frontend-only until the agreed endpoints exist.
 */
export function SurveyDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { role } = useAuth();
  const { data, isPending, isError, error, refetch } = useSurveyTaskDetail(id);
  const gisFiles = useSurveyGisFiles(id);

  const [statusOverride, setStatusOverride] = useState<SurveyTaskStatus | null>(
    null,
  );
  const [notice, setNotice] = useState(false);
  const [returnRemark, setReturnRemark] = useState("");
  const [returnError, setReturnError] = useState("");
  const [stagedFiles, setStagedFiles] = useState<
    { localId: string; name: string; fileType: GISFileType }[]
  >([]);
  const [stagedType, setStagedType] = useState<GISFileType>("GEOJSON");

  const isSurveyor = role === "CADASTRAL_SURVEYOR";
  const isManager = role === "MANAGER";
  const currentStatus = statusOverride ?? data?.status ?? "ASSIGNED";

  function applyStatus(next: SurveyTaskStatus) {
    setStatusOverride(next);
    setNotice(true);
  }

  function handleStageFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setStagedFiles((prev) => [
      ...prev,
      {
        localId: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
        name: file.name,
        fileType: stagedType,
      },
    ]);
    e.target.value = "";
  }

  function handleReturnForCorrection() {
    if (!returnRemark.trim()) {
      setReturnError("A remark is required to return a task for correction.");
      return;
    }
    setReturnError("");
    applyStatus("RETURNED_FOR_CORRECTION");
  }

  return (
    <PageContainer
      title="Survey task details"
      description="Field survey assignment, progress, results, and review."
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/surveys">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Back to survey tasks
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading survey task…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load survey task"
          message={error instanceof Error ? error.message : "An error occurred."}
          onRetry={() => void refetch()}
        />
      )}

      {data && (
        <>
          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-3">
                <CardTitle className="flex items-center gap-2">
                  <ClipboardList className="size-4" aria-hidden="true" />
                  Survey task #{data.id}
                </CardTitle>
                <SurveyStatusBadge status={currentStatus} />
              </div>
            </CardHeader>
            <CardContent>
              <dl className="flex flex-col gap-1.5">
                <DetailRow
                  label="Application"
                  value={data.application_reference}
                />
                <DetailRow
                  label="Assigned surveyor"
                  value={data.assigned_surveyor_name ?? "Unassigned"}
                />
                <DetailRow
                  label="Scheduled date"
                  value={formatDate(data.scheduled_date)}
                />
                <DetailRow label="Instructions" value={data.instructions} />
                <DetailRow
                  label="Submitted at"
                  value={formatDate(data.submitted_at)}
                />
                <DetailRow
                  label="Reviewed by"
                  value={data.reviewed_by_name ?? "—"}
                />
                <DetailRow
                  label="Reviewed at"
                  value={formatDate(data.reviewed_at)}
                />
                <DetailRow label="Review remarks" value={data.review_remarks} />
              </dl>
            </CardContent>
          </Card>

          {notice && (
            <p
              className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
              role="status"
              data-testid="survey-status-dev-notice"
            >
              <strong>Development notice:</strong> status and submission changes
              are reflected in this session only and are not saved to the
              backend.
            </p>
          )}

          {/* Surveyor actions */}
          {isSurveyor && (
            <Card>
              <CardHeader>
                <CardTitle>Record progress and submit results</CardTitle>
                <CardDescription>
                  Carry out the survey in external desktop GIS software (for
                  example QGIS), then upload the exported GIS files and report.
                  This application does not perform GIS processing.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={currentStatus !== "ASSIGNED"}
                    onClick={() => applyStatus("IN_PROGRESS")}
                  >
                    <PlayCircle className="size-3.5" aria-hidden="true" />
                    Mark in progress
                  </Button>
                </div>

                <div className="flex flex-col gap-2 rounded-md border border-dashed border-border p-3">
                  <p className="text-xs font-medium">Attach GIS export / report</p>
                  <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                    <label htmlFor="gis-file-type" className="sr-only">
                      GIS file type
                    </label>
                    <select
                      id="gis-file-type"
                      className="flex h-9 rounded-md border border-input bg-card px-3 py-1 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60"
                      value={stagedType}
                      onChange={(e) => setStagedType(e.target.value as GISFileType)}
                    >
                      {(
                        Object.keys(GIS_FILE_TYPE_LABELS) as GISFileType[]
                      ).map((type) => (
                        <option key={type} value={type}>
                          {GIS_FILE_TYPE_LABELS[type]}
                        </option>
                      ))}
                    </select>
                    <label
                      htmlFor="gis-file-input"
                      className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-md border border-input bg-card px-3 text-xs font-medium hover:bg-accent"
                    >
                      <Upload className="size-3.5" aria-hidden="true" />
                      Choose file
                    </label>
                    <input
                      id="gis-file-input"
                      type="file"
                      className="sr-only"
                      onChange={handleStageFile}
                    />
                  </div>

                  {stagedFiles.length > 0 && (
                    <ul className="flex flex-col gap-1.5" role="list">
                      {stagedFiles.map((f) => (
                        <li
                          key={f.localId}
                          className="flex items-center gap-2 text-xs text-muted-foreground"
                        >
                          <FileText className="size-3.5 shrink-0" aria-hidden="true" />
                          <span className="truncate">{f.name}</span>
                          <GisFileTypeBadge fileType={f.fileType} />
                          <span className="text-warning">(staged, not uploaded)</span>
                        </li>
                      ))}
                    </ul>
                  )}

                  <Button
                    type="button"
                    size="sm"
                    className="self-start"
                    disabled={
                      currentStatus !== "IN_PROGRESS" || stagedFiles.length === 0
                    }
                    onClick={() => applyStatus("SUBMITTED")}
                    data-testid="survey-submit-results"
                  >
                    Submit results
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Manager review actions */}
          {isManager && (
            <Card>
              <CardHeader>
                <CardTitle>Review submitted results</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    size="sm"
                    disabled={currentStatus !== "SUBMITTED"}
                    onClick={() => applyStatus("APPROVED")}
                  >
                    <CheckCircle2 className="size-3.5" aria-hidden="true" />
                    Approve survey
                  </Button>
                </div>
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="return-remark" className="text-xs font-medium">
                    Remark (required to return for correction)
                  </label>
                  <Input
                    id="return-remark"
                    value={returnRemark}
                    onChange={(e) => setReturnRemark(e.target.value)}
                    aria-invalid={!!returnError}
                    placeholder="Explain what needs to be corrected"
                  />
                  {returnError && (
                    <p role="alert" className="text-xs text-destructive">
                      {returnError}
                    </p>
                  )}
                </div>
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="self-start"
                  disabled={currentStatus !== "SUBMITTED"}
                  onClick={handleReturnForCorrection}
                >
                  <RotateCcw className="size-3.5" aria-hidden="true" />
                  Return for correction
                </Button>
              </CardContent>
            </Card>
          )}

          {/* Uploaded GIS files (name-only) */}
          <Card>
            <CardHeader>
              <CardTitle>Uploaded GIS files and reports</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {gisFiles.isPending && (
                <LoadingIndicator label="Loading uploaded files…" />
              )}
              {gisFiles.data && gisFiles.data.results.length === 0 && (
                <p className="text-sm text-muted-foreground">
                  No GIS files uploaded for this task yet.
                </p>
              )}
              {gisFiles.data && gisFiles.data.results.length > 0 && (
                <ul className="flex flex-col gap-2" role="list">
                  {gisFiles.data.results.map((f) => (
                    <li
                      key={f.id}
                      className="flex flex-col gap-1 rounded-md border border-border p-2.5"
                    >
                      <div className="flex items-center gap-2">
                        <FileText
                          className="size-4 shrink-0 text-muted-foreground"
                          aria-hidden="true"
                        />
                        <span className="truncate text-sm font-medium">
                          {f.original_filename}
                        </span>
                        <GisFileTypeBadge fileType={f.file_type} />
                      </div>
                      <p className="text-xs text-muted-foreground">
                        Uploaded by {f.uploaded_by_name ?? "—"}
                        {f.land_parcel_reference &&
                          ` — parcel ${f.land_parcel_reference}`}
                      </p>
                      {f.notes && (
                        <p className="text-xs text-muted-foreground">{f.notes}</p>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              <p
                className="rounded-md bg-secondary px-3 py-2 text-xs text-secondary-foreground"
                data-testid="gis-file-preview-unavailable"
              >
                <strong>Preview and download unavailable:</strong> GIS files are
                stored privately. Viewing or downloading a file requires an
                authorized backend endpoint, which is not part of the agreed API
                contract yet.
              </p>
            </CardContent>
          </Card>
        </>
      )}
    </PageContainer>
  );
}
