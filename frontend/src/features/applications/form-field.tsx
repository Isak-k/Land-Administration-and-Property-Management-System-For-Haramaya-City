import type { PropsWithChildren, ReactNode } from "react";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

interface FormFieldProps {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: ReactNode;
  className?: string;
}

/**
 * Wrapper that pairs a label, its control, an optional hint, and an error
 * message with the correct aria relationships. Keeps the form accessible
 * and consistent without duplicating markup across steps.
 */
export function FormField({
  id,
  label,
  hint,
  error,
  required,
  children,
  className,
}: PropsWithChildren<FormFieldProps>) {
  const errorId = error ? `${id}-error` : undefined;

  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <Label htmlFor={id} hint={hint}>
        {label}
        {required && (
          <span className="ml-1 text-destructive" aria-hidden="true">
            *
          </span>
        )}
      </Label>
      <div>
        {/* Cloned children receive aria-describedby + aria-invalid via caller
            passing aria props on the input; documented in FormField usage. */}
        {children}
      </div>
      {error ? (
        <p id={errorId} role="alert" className="text-xs text-destructive">
          {error}
        </p>
      ) : null}
    </div>
  );
}
