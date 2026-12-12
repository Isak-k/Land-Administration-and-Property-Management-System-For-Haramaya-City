import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormField } from "@/features/applications/form-field";
import { SEX_OPTIONS, type ApplicantDetails } from "@/types/application";
import {
  ApplicantDetailsSchema,
  type ApplicantDetailsValues,
} from "@/features/applications/application-form-schema";

interface StepApplicantDetailsProps {
  initial: ApplicantDetails;
  onNext: (details: ApplicantDetailsValues) => void;
  onBack: () => void;
}

/**
 * Step 2 — applicant personal details.
 * Fields match the Person model in the backend: names, sex, national ID,
 * date of birth, phone, email, and address. All are based on the approved
 * project proposal; nothing is invented.
 */
export function StepApplicantDetails({
  initial,
  onNext,
  onBack,
}: StepApplicantDetailsProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ApplicantDetailsValues>({
    resolver: zodResolver(ApplicantDetailsSchema),
    defaultValues: {
      firstName: initial.firstName,
      middleName: initial.middleName,
      lastName: initial.lastName,
      sex: initial.sex,
      nationalId: initial.nationalId,
      dateOfBirth: initial.dateOfBirth,
      phone: initial.phone,
      email: initial.email,
      address: initial.address,
    },
  });

  function onSubmit(values: ApplicantDetailsValues) {
    onNext(values);
  }

  return (
    <form
      onSubmit={(e) => void handleSubmit(onSubmit)(e)}
      noValidate
      aria-label="Applicant personal details"
    >
      <div className="flex flex-col gap-5">
        <p className="text-sm text-muted-foreground">
          Provide the applicant&apos;s personal details as they appear on official
          documents. All fields marked <span aria-hidden="true">*</span>
          <span className="sr-only">required</span> are required.
        </p>

        <div className="grid gap-4 sm:grid-cols-3">
          <FormField
            id="firstName"
            label="First name"
            required
            error={errors.firstName?.message}
          >
            <Input
              id="firstName"
              autoComplete="given-name"
              aria-required="true"
              aria-invalid={!!errors.firstName}
              aria-describedby={errors.firstName ? "firstName-error" : undefined}
              {...register("firstName")}
            />
          </FormField>

          <FormField
            id="middleName"
            label="Middle name"
            error={errors.middleName?.message}
          >
            <Input
              id="middleName"
              autoComplete="additional-name"
              aria-invalid={!!errors.middleName}
              {...register("middleName")}
            />
          </FormField>

          <FormField
            id="lastName"
            label="Last name"
            required
            error={errors.lastName?.message}
          >
            <Input
              id="lastName"
              autoComplete="family-name"
              aria-required="true"
              aria-invalid={!!errors.lastName}
              aria-describedby={errors.lastName ? "lastName-error" : undefined}
              {...register("lastName")}
            />
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="sex"
            label="Sex"
            required
            error={errors.sex?.message}
          >
            <select
              id="sex"
              className="flex h-9 w-full rounded-md border border-input bg-card px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 disabled:opacity-50"
              aria-required="true"
              aria-invalid={!!errors.sex}
              aria-describedby={errors.sex ? "sex-error" : undefined}
              {...register("sex")}
            >
              <option value="">Select…</option>
              {SEX_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </FormField>

          <FormField
            id="nationalId"
            label="National ID"
            hint="Leave blank if not yet obtained."
            error={errors.nationalId?.message}
          >
            <Input
              id="nationalId"
              autoComplete="off"
              aria-invalid={!!errors.nationalId}
              {...register("nationalId")}
            />
          </FormField>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <FormField
            id="dateOfBirth"
            label="Date of birth"
            hint="Format: YYYY-MM-DD"
            error={errors.dateOfBirth?.message}
          >
            <Input
              id="dateOfBirth"
              type="date"
              autoComplete="bday"
              aria-invalid={!!errors.dateOfBirth}
              aria-describedby={
                errors.dateOfBirth ? "dateOfBirth-error" : undefined
              }
              {...register("dateOfBirth")}
            />
          </FormField>

          <FormField
            id="phone"
            label="Phone number"
            error={errors.phone?.message}
          >
            <Input
              id="phone"
              type="tel"
              autoComplete="tel"
              aria-invalid={!!errors.phone}
              {...register("phone")}
            />
          </FormField>
        </div>

        <FormField
          id="email"
          label="Email address"
          hint="Used for status notifications; not required."
          error={errors.email?.message}
        >
          <Input
            id="email"
            type="email"
            autoComplete="email"
            aria-invalid={!!errors.email}
            aria-describedby={errors.email ? "email-error" : undefined}
            {...register("email")}
          />
        </FormField>

        <FormField
          id="address"
          label="Postal / physical address"
          error={errors.address?.message}
        >
          <textarea
            id="address"
            rows={3}
            autoComplete="street-address"
            className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-sm transition-colors placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/60 disabled:opacity-50 aria-invalid:border-destructive"
            aria-invalid={!!errors.address}
            {...register("address")}
          />
        </FormField>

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
