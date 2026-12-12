import { Link } from "react-router";
import { FilePlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";
import { EmptyState } from "@/components/common/empty-state";

/**
 * Applicant's application list page.
 *
 * Shows an empty-state placeholder because no backend list endpoint exists
 * yet. The "New application" action links to the multi-step wizard; the
 * list area will be replaced with real data once the agreed API contract
 * provides the endpoint.
 */
export function ApplicationsPage() {
  return (
    <PageContainer
      title="My applications"
      description="Land service applications you have submitted or started."
      actions={
        <Button asChild>
          <Link to="/applications/new">
            <FilePlus className="size-4" aria-hidden="true" />
            New application
          </Link>
        </Button>
      }
    >
      <Card data-testid="applications-list-notice">
        <CardHeader>
          <CardTitle>Application list</CardTitle>
          <CardDescription>
            Your submitted and in-progress applications will appear here once
            the agreed API endpoint is available.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <EmptyState
            title="No applications yet"
            description="Start a new application to begin the land registration process. You will need to bring your original supporting documents to the office for verification."
            action={
              <Button asChild>
                <Link to="/applications/new">
                  <FilePlus className="size-4" aria-hidden="true" />
                  Start a new application
                </Link>
              </Button>
            }
          />
        </CardContent>
      </Card>
    </PageContainer>
  );
}
