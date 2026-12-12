import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormField } from "@/features/applications/form-field";
import type { LandLocation } from "@/types/application";
import {
  LandLocationSchema,
  type LandLocationValues,
} from "@/features/applications/application-form-schema";

interface StepLandLocationProps {
  initial: LandLocation;
  onNext: (location: LandLocation) => void;
  onBack: () => void;
}

/**
 * Step 3 — land location details.
 * Collects the kebele, block number, plot number, and stated area.
 * Exact coordinates and official parcel IDs come from the survey; the
 * applicant provides the administrative location only.
 */
export function StepLandLocation({
  initial,
  onNext,
  onBack,
}: StepLandLocationProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LandLocationValues>({
    resolver: zodResolver(LandLocationSchema),
    defaultValues: {
      kebele: initial.kebele,
      blockNumber: initial.blockNumber,
      plotNumber: initial.plotNumber,
      areaInSquareMeters: initial.areaInSquareMeters,
    },
  });

  function onSubmit(values: LandLocationValues) {
    onNext(values);
  }

  return (
    <form
      onSubmit={(e) => void handleSubmit(onSubmit)(e)}
      noValidate
      aria-label="Land location"
    >
      <div className="flex flex-col gap-5">
        <p className="text-sm text-muted-foreground">
          Provide the administrative location of the land parcel. Accurate
          boundary coordinates and the official parcel ID are determined by
          the Cadastral Surveyor; this step records the applicant&apos;s stated
          location.
        </p>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="kebele"
            label="Kebele"
            hint="The kebele where the parcel is located."
            required
            error={errors.kebele?.message}
          >
            <Input
              id="kebele"
              aria-required="true"
              aria-invalid={!!errors.kebele}
              aria-describedby={errors.kebele ? "kebele-error" : undefined}
              {...register("kebele")}
            />
          </FormField>

          <FormField
            id="blockNumber"
            label="Block number"
            required
            error={errors.blockNumber?.message}
          >
            <Input
              id="blockNumber"
              aria-required="true"
              aria-invalid={!!errors.blockNumber}
              aria-describedby={
                errors.blockNumber ? "blockNumber-error" : undefined
              }
              {...register("blockNumber")}
            />
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="plotNumber"
            label="Plot number"
            required
            error={errors.plotNumber?.message}
          >
            <Input
              id="plotNumber"
              aria-required="true"
              aria-invalid={!!errors.plotNumber}
              aria-describedby={
                errors.plotNumber ? "plotNumber-error" : undefined
              }
              {...register("plotNumber")}
            />
          </FormField>

          <FormField
            id="areaInSquareMeters"
            label="Stated area (m²)"
            hint="Approximate area as stated by the applicant."
            required
            error={errors.areaInSquareMeters?.message}
          >
            <Input
              id="areaInSquareMeters"
              type="text"
              inputMode="decimal"
              aria-required="true"
              aria-invalid={!!errors.areaInSquareMeters}
              aria-describedby={
                errors.areaInSquareMeters
                  ? "areaInSquareMeters-error"
                  : undefined
              }
              {...register("areaInSquareMeters")}
            />
          </FormField>
        </div>

        <div className="flex justify-between">
          <Button type="button" variant="outline" onClick={onBack}>
            Back
          </Button>
          <Button type="submit">Continue</Button>
        </div>
      </div>
    </form>
  );
}
