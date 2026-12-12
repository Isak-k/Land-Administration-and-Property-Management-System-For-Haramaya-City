import { Link } from "react-router";
import { FilePlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { ApplicationListTable } from "@/features/applications/application-list-table";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { useMyApplications } from "@/features/applications/use-applications";

/**
 * Applicant's own application list.
 *
 * Shows a mock-data notice while the backend endpoint is unavailable.
 * Each row links to the shared detail page so the applicant can see the
 * full record, correction instructions, and document status.
 */
export function ApplicantApplicationsPage() {
  const { data, isPending, isError, refetch } = useMyApplications();

  return (
    <PageContainer
      title="My applications"
      description="Land service applications you have submitted or are preparing."
      actions={
        <Button asChild>
          <Link to="/applications/new">
            <FilePlus className="size-4" aria-hidden="true" />
            New application
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading your applications…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load your applications"
          onRetry={() => void refetch()}
        />
      )}
      {data && (
        <ApplicationListTable
          items={data.results}
          detailBasePath="/applications"
          actionLabel="View"
          emptyTitle="No applications yet"
          emptyDescription="Start a new application to begin the land registration process."
        />
      )}
    </PageContainer>
  );
}
