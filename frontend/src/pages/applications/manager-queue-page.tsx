import { PageContainer } from "@/components/layout/page-container";
import { LoadingIndicator } from "@/components/common/loading-indicator";
import { ErrorDisplay } from "@/components/common/error-display";
import { ApplicationListTable } from "@/features/applications/application-list-table";
import { MockDataNotice } from "@/features/applications/mock-data-notice";
import { useManagerQueue } from "@/features/applications/use-applications";

/**
 * Manager's application decision queue.
 *
 * Shows applications with UNDER_REVIEW status awaiting a manager decision
 * (accept, reject, or return for correction). The "Decide" action opens
 * ManagerReviewPage for the specific application.
 */
export function ManagerQueuePage() {
  const { data, isPending, isError, refetch } = useManagerQueue();

  return (
    <PageContainer
      title="Application decisions"
      description="Applications under review awaiting a Manager accept, reject, or return-for-correction decision."
    >
      <MockDataNotice />

      {isPending && <LoadingIndicator label="Loading decision queue…" />}
      {isError && (
        <ErrorDisplay
          title="Could not load the decision queue"
          onRetry={() => void refetch()}
        />
      )}
      {data && (
        <ApplicationListTable
          items={data.results}
          detailBasePath="/applications/decide"
          actionLabel="Decide"
          emptyTitle="No applications awaiting decision"
          emptyDescription="All applications have been decided or are still under officer review."
        />
      )}
    </PageContainer>
  );
}
