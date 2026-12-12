import { PageContainer } from "@/components/layout/page-container";
import { Card, CardContent } from "@/components/ui/card";
import { StepIndicator } from "@/features/applications/step-indicator";
import { StepService } from "@/features/applications/step-service";
import { StepApplicantDetails } from "@/features/applications/step-applicant-details";
import { StepLandLocation } from "@/features/applications/step-land-location";
import { StepDocuments } from "@/features/applications/step-documents";
import { StepReview } from "@/features/applications/step-review";
import { ApplicationSubmittedPage } from "@/pages/applications/application-submitted-page";
import { useApplicationForm } from "@/features/applications/use-application-form";
import type { ApplicationStep } from "@/types/application";

/**
 * Multi-step new application wizard.
 *
 * Five sequential steps — service category, applicant details, land location,
 * supporting documents, and review — each validated before the next is
 * revealed. After submission the confirmation page renders in-place.
 *
 * All interactions are frontend-only until the agreed API endpoint exists;
 * step-review and step-documents carry explicit development notices.
 */
export function NewApplicationPage() {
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
    return <ApplicationSubmittedPage onStartNew={reset} />;
  }

  const stepTitles: Record<Exclude<ApplicationStep, "confirmed">, string> = {
    service: "Choose service",
    applicant: "Applicant details",
    land: "Land location",
    documents: "Supporting documents",
    review: "Review and submit",
  };

  return (
    <PageContainer
      title="New application"
      description="Complete each step to record your land administration service request."
    >
      <StepIndicator
        currentStep={step}
        completedUpToIndex={stepIndex}
      />

      <Card>
        <CardContent className="pt-6">
          <h2 className="mb-4 text-base font-semibold">
            Step {stepIndex + 1}: {stepTitles[step]}
          </h2>

          {step === "service" && (
            <StepService
              initial={data.serviceCategory}
              onNext={setService}
            />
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
