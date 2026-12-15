import { useState } from "react";
import { FileText } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { SERVICE_CATEGORIES, SEX_OPTIONS, type ApplicationFormData } from "@/types/application";

interface StepReviewProps {
  data: ApplicationFormData;
  submitResult: "idle" | "submitting" | "submitted";
  onSubmit: () => void;
  onBack: () => void;
  onEditStep: (step: "service" | "applicant" | "land" | "documents") => void;
}

/** Labelled review row. */
function ReviewRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex gap-2 text-sm">
      <dt className="w-40 shrink-0 text-muted-foreground">{label}</dt>
      <dd className="font-medium">{value || "—"}</dd>
    </div>
  );
}

/**
 * Step 5 — review and confirm submission.
 *
 * The applicant reviews all entered data before submitting. The dev-only
 * submission simulates the action with a delay; it stores nothing on the
 * backend and says so explicitly.
 */
export function StepReview({
  data,
  submitResult,
  onSubmit,
  onBack,
  onEditStep,
}: StepReviewProps) {
  const [confirmed, setConfirmed] = useState(false);

  const categoryLabel =
    SERVICE_CATEGORIES.find((c) => c.value === data.serviceCategory)?.label ??
    data.serviceCategory;

  const sexLabel =
    SEX_OPTIONS.find((s) => s.value === data.applicantDetails.sex)?.label ??
    data.applicantDetails.sex;

  const ad = data.applicantDetails;
  const ll = data.landLocation;

  return (
    <div className="flex flex-col gap-5" role="region" aria-label="Application review">
      <p className="text-sm text-muted-foreground">
        Review all entries before submitting. Use the Edit buttons to return
        to any section.
      </p>

      {/* Service */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle>Service</CardTitle>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onEditStep("service")}
          >
            Edit
          </Button>
        </CardHeader>
        <CardContent>
          <dl>
            <ReviewRow label="Category" value={categoryLabel} />
          </dl>
        </CardContent>
      </Card>

      {/* Applicant details */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle>Applicant details</CardTitle>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onEditStep("applicant")}
          >
            Edit
          </Button>
        </CardHeader>
        <CardContent>
          <dl className="flex flex-col gap-2">
            <ReviewRow label="Full name" value={`${ad.firstName} ${ad.middleName} ${ad.lastName}`.trim()} />
            <ReviewRow label="Sex" value={sexLabel} />
            <ReviewRow label="National ID" value={ad.nationalId} />
            <ReviewRow label="Date of birth" value={ad.dateOfBirth} />
            <ReviewRow label="Phone" value={ad.phone} />
            <ReviewRow label="Email" value={ad.email} />
            <ReviewRow label="Address" value={ad.address} />
          </dl>
        </CardContent>
      </Card>

      {/* Land location */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle>Land location</CardTitle>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onEditStep("land")}
          >
            Edit
          </Button>
        </CardHeader>
        <CardContent>
          <dl className="flex flex-col gap-2">
            <ReviewRow label="Kebele" value={ll.kebele} />
            <ReviewRow label="Block number" value={ll.blockNumber} />
            <ReviewRow label="Plot number" value={ll.plotNumber} />
            <ReviewRow label="Stated area (m²)" value={ll.areaInSquareMeters} />
          </dl>
        </CardContent>
      </Card>

      {/* Documents */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between pb-2">
          <CardTitle>Supporting documents</CardTitle>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onEditStep("documents")}
          >
            Edit
          </Button>
        </CardHeader>
        <CardContent>
          {data.documents.length === 0 ? (
            <p className="text-sm text-muted-foreground">No documents attached.</p>
          ) : (
            <ul className="flex flex-col gap-2" role="list">
              {data.documents.map((doc) => (
                <li key={doc.localId} className="flex items-center gap-2 text-sm">
                  <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden="true" />
                  <span className="font-medium">{doc.description}</span>
                  <span className="text-muted-foreground">— {doc.file.name}</span>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      {/* Declaration */}
      <label className="flex cursor-pointer items-start gap-3 rounded-lg border border-border bg-card p-4">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
          className="mt-0.5 size-4 accent-primary"
          aria-required="true"
        />
        <span className="text-sm text-muted-foreground">
          I confirm that the information I have provided is accurate and
          complete to the best of my knowledge. I understand that I must
          bring original supporting documents to the office for verification
          by a Registration Officer.
        </span>
      </label>

      <Card className="bg-secondary" data-testid="review-dev-notice">
        <CardContent className="pt-4 text-xs text-secondary-foreground">
          <strong>Development notice:</strong> Submitting here records nothing
          on the backend. Real submission will use the agreed API endpoint when
          it becomes available.
        </CardContent>
      </Card>

      <div className="flex justify-between">
        <Button type="button" variant="outline" onClick={onBack}>
          Back
        </Button>
        {submitResult === "submitting" ? (
          <LoadingIndicator label="Submitting…" />
        ) : (
          <Button
            type="button"
            disabled={!confirmed}
            onClick={onSubmit}
          >
            Submit application
          </Button>
        )}
      </div>
    </div>
  );
}
