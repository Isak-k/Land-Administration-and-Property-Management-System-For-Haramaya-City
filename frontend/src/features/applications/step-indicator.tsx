import { Check } from "lucide-react";
import { cn } from "@/lib/utils";
import { APPLICATION_STEPS, type ApplicationStep } from "@/types/application";

interface StepIndicatorProps {
  currentStep: ApplicationStep;
  completedUpToIndex: number;
}

/** Visual progress indicator for the five-step application wizard. */
export function StepIndicator({
  currentStep,
  completedUpToIndex,
}: StepIndicatorProps) {
  return (
    <nav aria-label="Application progress" className="mb-6">
      <ol className="flex items-center gap-0 overflow-x-auto">
        {APPLICATION_STEPS.map((step, index) => {
          const isCompleted = index < completedUpToIndex;
          const isCurrent = step.id === currentStep;
          const isLast = index === APPLICATION_STEPS.length - 1;

          return (
            <li key={step.id} className="flex flex-1 items-center">
              <div className="flex flex-col items-center gap-1">
                <div
                  aria-current={isCurrent ? "step" : undefined}
                  className={cn(
                    "flex size-8 items-center justify-center rounded-full text-xs font-semibold transition-colors",
                    isCompleted
                      ? "bg-primary text-primary-foreground"
                      : isCurrent
                        ? "border-2 border-primary bg-card text-primary"
                        : "border-2 border-muted bg-card text-muted-foreground",
                  )}
                >
                  {isCompleted ? (
                    <Check className="size-4" aria-hidden="true" />
                  ) : (
                    <span>{index + 1}</span>
                  )}
                </div>
                <span
                  className={cn(
                    "hidden text-xs sm:block",
                    isCurrent
                      ? "font-medium text-foreground"
                      : "text-muted-foreground",
                  )}
                >
                  {step.label}
                </span>
              </div>
              {!isLast && (
                <div
                  aria-hidden="true"
                  className={cn(
                    "mx-1 h-0.5 flex-1",
                    isCompleted ? "bg-primary" : "bg-muted",
                  )}
                />
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
