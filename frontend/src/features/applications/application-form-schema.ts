import { z } from "zod";
import { SERVICE_CATEGORIES, SEX_OPTIONS } from "@/types/application";

/**
 * Zod validation schemas for each step of the application wizard.
 *
 * Values and rules come from the approved project proposal only. No invented
 * business rules are introduced here. Backend validation is authoritative;
 * these schemas provide immediate, accessible client-side feedback.
 */

const serviceCategoryValues = SERVICE_CATEGORIES.map((c) => c.value);
const sexValues = SEX_OPTIONS.map((s) => s.value);

export const ServiceStepSchema = z.object({
  serviceCategory: z
    .string()
    .refine(
      (v) => serviceCategoryValues.includes(v as (typeof serviceCategoryValues)[number]),
      { message: "Please select a service category." },
    ),
});

export const ApplicantDetailsSchema = z.object({
  firstName: z
    .string()
    .min(1, "First name is required.")
    .max(150, "First name must be 150 characters or fewer."),
  middleName: z
    .string()
    .max(150, "Middle name must be 150 characters or fewer."),
  lastName: z
    .string()
    .min(1, "Last name is required.")
    .max(150, "Last name must be 150 characters or fewer."),
  sex: z
    .string()
    .refine(
      (v) => sexValues.includes(v as (typeof sexValues)[number]),
      { message: "Please select a sex option." },
    ),
  nationalId: z
    .string()
    .max(64, "National ID must be 64 characters or fewer."),
  dateOfBirth: z
    .string()
    .refine(
      (v) => v === "" || /^\d{4}-\d{2}-\d{2}$/.test(v),
      { message: "Date of birth must be in YYYY-MM-DD format." },
    ),
  phone: z
    .string()
    .max(32, "Phone must be 32 characters or fewer."),
  email: z
    .string()
    .refine(
      (v) => v === "" || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v),
      { message: "Must be a valid email address." },
    ),
  address: z.string(),
});

export const LandLocationSchema = z.object({
  kebele: z
    .string()
    .min(1, "Kebele is required.")
    .max(200, "Kebele must be 200 characters or fewer."),
  blockNumber: z
    .string()
    .min(1, "Block number is required.")
    .max(50, "Block number must be 50 characters or fewer."),
  plotNumber: z
    .string()
    .min(1, "Plot number is required.")
    .max(50, "Plot number must be 50 characters or fewer."),
  areaInSquareMeters: z
    .string()
    .min(1, "Area is required.")
    .regex(/^\d+(\.\d+)?$/, "Area must be a positive number.")
    .refine((v) => parseFloat(v) > 0, "Area must be greater than zero."),
});

export type ServiceStepValues = z.infer<typeof ServiceStepSchema>;
export type ApplicantDetailsValues = z.infer<typeof ApplicantDetailsSchema>;
export type LandLocationValues = z.infer<typeof LandLocationSchema>;
