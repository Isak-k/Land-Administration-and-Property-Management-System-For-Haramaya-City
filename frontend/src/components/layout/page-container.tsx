import type { PropsWithChildren, ReactNode } from "react";
import { cn } from "@/lib/utils";

interface PageContainerProps {
  title: string;
  description?: string;
  /** Optional actions rendered on the heading row (e.g. primary button). */
  actions?: ReactNode;
  className?: string;
}

/** Consistent page scaffold: accessible heading, description, and content area. */
export function PageContainer({
  title,
  description,
  actions,
  className,
  children,
}: PropsWithChildren<PageContainerProps>) {
  return (
    <div
      className={cn(
        "mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 md:px-6",
        className,
      )}
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex flex-col gap-1">
          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
          {description ? (
            <p className="max-w-2xl text-sm text-muted-foreground">{description}</p>
          ) : null}
        </div>
        {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
      </div>
      {children}
    </div>
  );
}
