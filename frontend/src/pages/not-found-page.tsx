import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageContainer } from "@/components/layout/page-container";

/** Catch-all route for unmatched URLs. */
export function NotFoundPage() {
  return (
    <PageContainer
      title="Page not found"
      description="The page you requested does not exist or has been moved."
    >
      <Card>
        <CardContent className="flex flex-col items-start gap-4 pt-6">
          <p className="text-5xl font-semibold tracking-tight text-primary">404</p>
          <p className="text-sm text-muted-foreground">
            Check the address, or return to the overview page.
          </p>
          <Button asChild>
            <Link to="/">Back to overview</Link>
          </Button>
        </CardContent>
      </Card>
    </PageContainer>
  );
}
