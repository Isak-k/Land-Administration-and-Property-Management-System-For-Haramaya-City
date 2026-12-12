import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@/components/ui/button";
import {
  SERVICE_CATEGORIES,
  type ServiceCategory,
} from "@/types/application";
import {
  ServiceStepSchema,
  type ServiceStepValues,
} from "@/features/applications/application-form-schema";

interface StepServiceProps {
  initial: ServiceCategory | "";
  onNext: (category: ServiceCategory) => void;
}

/**
 * Step 1 — service category selection. The applicant chooses the service
 * they are applying for. Categories come from the approved project proposal.
 */
export function StepService({ initial, onNext }: StepServiceProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ServiceStepValues>({
    resolver: zodResolver(ServiceStepSchema),
    defaultValues: { serviceCategory: initial || "" },
  });

  function onSubmit(values: ServiceStepValues) {
    onNext(values.serviceCategory as ServiceCategory);
  }

  return (
    <form
      onSubmit={(e) => void handleSubmit(onSubmit)(e)}
      noValidate
      aria-label="Service selection"
    >
      <div className="flex flex-col gap-4">
        <p className="text-sm text-muted-foreground">
          Choose the land administration service you are applying for.
          Registration Officers can also complete this form on behalf of
          walk-in applicants at the counter.
        </p>

        {errors.serviceCategory && (
          <p role="alert" className="text-sm text-destructive">
            {errors.serviceCategory.message}
          </p>
        )}

        <fieldset>
          <legend className="sr-only">Service category</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {SERVICE_CATEGORIES.map((cat) => (
              <label
                key={cat.value}
                className="flex cursor-pointer flex-col gap-1 rounded-lg border-2 border-border bg-card p-4 transition-colors hover:bg-muted/50 has-[:checked]:border-primary has-[:checked]:bg-accent focus-within:ring-2 focus-within:ring-ring/60"
              >
                <input
                  type="radio"
                  value={cat.value}
                  className="sr-only"
                  {...register("serviceCategory")}
                />
                <span className="text-sm font-semibold">{cat.label}</span>
                <span className="text-xs text-muted-foreground">
                  {cat.description}
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="flex justify-end">
          <Button type="submit">Continue</Button>
        </div>
      </div>
    </form>
  );
}
