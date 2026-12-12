import { Construction } from "lucide-react";
import { EmptyState } from "@/components/common/empty-state";
import { PageContainer } from "@/components/layout/page-container";

interface PlaceholderPageProps {
  title: string;
  description: string;
}

/**
 * Placeholder route target for sections whose workflows arrive in later
 * phases. Clearly labeled as not implemented — never rendered as if backed
 * by live data.
 */
export function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <PageContainer title={title} description={description}>
      <EmptyState
        icon={Construction}
        title={`${title} is planned for a later phase`}
        description="This section is a navigation placeholder. Its workflow and API endpoints will be implemented after the API contract is agreed."
      />
    </PageContainer>
  );
}
