import { useNavigate, Link } from "react-router";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { StepIndicator } from "@/features/applications/step-indicator";
import { StepService } from "@/features/applications/step-service";
import { StepApplicantDetails } from "@/features/applications/step-applicant-details";
import { StepLandLocation } from "@/features/applications/step-land-location";
import { StepDocuments } from "@/features/applications/step-documents";
import { StepReview } from "@/features/applications/step-review";
import { useApplicationForm } from "@/features/applications/use-application-form";
import type { ApplicationStep } from "@/types/application";

/**
 * Walk-in applicant registration page for Registration Officers.
 *
 * Uses the same multi-step wizard as the online self-service flow but is
 * reached only via the officer queue page and is guarded to REGISTRATION_OFFICER
 * role. The UI clearly distinguishes this as an officer-assisted registration.
 *
 * All interactions are frontend-only until the agreed API endpoint exists.
 */
export function WalkInRegistrationPage() {
  const navigate = useNavigate();
  const {
    step,
    stepIndex,
    data,
    submitResult,
    setService,
    setApplicantDetails,
    setLandLocation,
    addDocument,
    removeDocument,
    goToStep,
    submitApplication,
    reset,
  } = useApplicationForm();

  if (step === "confirmed") {
    return (
      <PageContainer
        title="Walk-in registration recorded"
        description="The application details have been captured in this session."
      >
        <Card
          className="border-warning/40 bg-warning/5"
          data-testid="walkin-submitted-dev-notice"
        >
          <CardHeader>
            <CardTitle className="text-sm">
              Development notice — no data saved
            </CardTitle>
            <CardDescription>
              The walk-in registration has not been transmitted to or stored by
              the backend. Real submission will use the agreed API endpoint.
            </CardDescription>
          </CardHeader>
        </Card>
        <div className="flex gap-3">
          <Button
            type="button"
            onClick={() => {
              reset();
            }}
          >
            Register another walk-in
          </Button>
          <Button
            asChild
            variant="outline"
          >
            <Link to="/applications/review">Back to review queue</Link>
          </Button>
        </div>
      </PageContainer>
    );
  }

  const stepTitles: Record<Exclude<ApplicationStep, "confirmed">, string> = {
    service: "Choose service",
    applicant: "Applicant details",
    land: "Land location",
    documents: "Supporting documents",
    review: "Review and confirm",
  };

  return (
    <PageContainer
      title="Walk-in registration"
      description="Register a land service application for an applicant at the counter. This is an officer-assisted registration — not applicant self-service."
      actions={
        <Button
          asChild
          variant="outline"
          size="sm"
          onClick={() => void navigate("/applications/review")}
        >
          <Link to="/applications/review">
            <ArrowLeft className="size-4" aria-hidden="true" />
            Back to queue
          </Link>
        </Button>
      }
    >
      <Card className="border-primary/20 bg-primary/5">
        <CardContent className="pt-4 pb-3 text-xs text-primary">
          <strong>Officer-assisted registration:</strong> You are registering
          this application on behalf of a walk-in applicant. The channel will
          be recorded as "Walk-in". All interactions are frontend-only until
          the agreed API endpoint is available.
        </CardContent>
      </Card>

      <StepIndicator currentStep={step} completedUpToIndex={stepIndex} />

      <Card>
        <CardContent className="pt-6">
          <h2 className="mb-4 text-base font-semibold">
            Step {stepIndex + 1}: {stepTitles[step]}
          </h2>

          {step === "service" && (
            <StepService initial={data.serviceCategory} onNext={setService} />
          )}
          {step === "applicant" && (
            <StepApplicantDetails
              initial={data.applicantDetails}
              onNext={setApplicantDetails}
              onBack={() => goToStep("service")}
            />
          )}
          {step === "land" && (
            <StepLandLocation
              initial={data.landLocation}
              onNext={setLandLocation}
              onBack={() => goToStep("applicant")}
            />
          )}
          {step === "documents" && (
            <StepDocuments
              documents={data.documents}
              onAdd={addDocument}
              onRemove={removeDocument}
              onNext={() => goToStep("review")}
              onBack={() => goToStep("land")}
            />
          )}
          {step === "review" && (
            <StepReview
              data={data}
              submitResult={submitResult}
              onSubmit={submitApplication}
              onBack={() => goToStep("documents")}
              onEditStep={(s) => goToStep(s)}
            />
          )}
        </CardContent>
      </Card>
    </PageContainer>
  );
}
