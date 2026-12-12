import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

interface FieldLabelProps extends ComponentProps<"label"> {
  /** Optional hint rendered below the control. */
  hint?: ReactNode;
}

function Label({ className, hint, children, ...props }: FieldLabelProps) {
  return (
    <span className="flex flex-col gap-1">
      <label
        data-slot="label"
        className={cn(
          "text-sm leading-none font-medium select-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70",
          className,
        )}
        {...props}
      >
        {children}
      </label>
      {hint ? (
        <span className="text-xs text-muted-foreground">{hint}</span>
      ) : null}
    </span>
  );
}

export { Label };
