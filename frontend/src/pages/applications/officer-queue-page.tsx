import { Link } from "react-router";
import { UserPlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { ApplicationListTable } from "@/features/applications/application-list-table";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { useOfficerQueue } from "@/features/applications/use-applications";

/**
 * Registration Officer's application review queue.
 *
 * Shows applications that are SUBMITTED and awaiting officer review. The
 * "Review" action opens the shared detail page augmented with document
 * verification controls (OfficerReviewPage). The "Walk-in registration"
 * button opens the walk-in form for counter-assisted submissions.
 */
export function OfficerQueuePage() {
  const { data, isPending, isError, refetch } = useOfficerQueue();

  return (
    <PageContainer
      title="Application review queue"
      description="Applications submitted online and walk-in registrations awaiting officer review."
      actions={
        <Button asChild variant="outline">
          <Link to="/applications/walk-in">
            <UserPlus className="size-4" aria-hidden="true" />
            Walk-in registration
          </Link>
        </Button>
      }
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading review queue…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load the review queue"
          onRetry={() => void refetch()}
        />
      )}
      {data && (
        <ApplicationListTable
          items={data.results}
          detailBasePath="/applications/review"
          actionLabel="Review"
          emptyTitle="Queue is empty"
          emptyDescription="There are no submitted applications awaiting officer review."
        />
      )}
    </PageContainer>
  );
}
