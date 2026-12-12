import { Link } from "react-router";
import { CheckCircle2, InfoIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";

interface ApplicationSubmittedPageProps {
  onStartNew: () => void;
}

/**
 * Shown after the applicant confirms submission in the wizard. This is a
 * front-end-only confirmation; nothing has been stored on the backend yet.
 * The notice makes this explicit.
 */
export function ApplicationSubmittedPage({
  onStartNew,
}: ApplicationSubmittedPageProps) {
  return (
    <PageContainer
      title="Application recorded"
      description="Your application details have been captured in this session."
    >
      <Card>
        <CardContent className="flex flex-col items-start gap-4 pt-6">
          <span className="flex size-12 items-center justify-center rounded-full bg-muted">
            <CheckCircle2 className="size-6 text-success" aria-hidden="true" />
          </span>
          <div className="flex flex-col gap-1">
            <p className="text-lg font-semibold">Application recorded</p>
            <p className="text-sm text-muted-foreground">
              Your details have been captured in this browser session.
            </p>
          </div>
        </CardContent>
      </Card>

      <Card
        className="border-warning/40 bg-warning/5"
        data-testid="submitted-dev-notice"
      >
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <InfoIcon className="size-4 shrink-0" aria-hidden="true" />
            Development notice — no data has been saved
          </CardTitle>
          <CardDescription>
            This confirmation is a frontend-only preview. The application has
            not been transmitted to or stored by the backend. Real submission
            will use the agreed API endpoint when it is available.
          </CardDescription>
        </CardHeader>
      </Card>

      <Card>
        <CardContent className="flex flex-col gap-4 pt-6">
          <p className="text-sm font-medium">What happens next</p>
          <ol className="flex flex-col gap-3 text-sm text-muted-foreground">
            <li className="flex gap-2">
              <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                1
              </span>
              Bring your original supporting documents to the office for
              physical verification by a Registration Officer.
            </li>
            <li className="flex gap-2">
              <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                2
              </span>
              A Registration Officer will review and register your application.
            </li>
            <li className="flex gap-2">
              <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                3
              </span>
              The Manager will review and decide on the application. You will
              be contacted if corrections are required.
            </li>
            <li className="flex gap-2">
              <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-muted text-xs font-semibold">
                4
              </span>
              Once approved, a survey may be assigned and the application
              submitted to the Central Land Administration Server for the
              official Land ID and certificate.
            </li>
          </ol>
        </CardContent>
      </Card>

      <div className="flex flex-wrap gap-3">
        <Button asChild variant="outline">
          <Link to="/applications">Back to my applications</Link>
        </Button>
        <Button type="button" onClick={onStartNew}>
          Start a new application
        </Button>
      </div>
    </PageContainer>
  );
}
