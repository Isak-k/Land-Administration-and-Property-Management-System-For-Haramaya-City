import { act, renderHook } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { useApplicationForm } from "@/features/applications/use-application-form";

describe("useApplicationForm", () => {
  it("boots at the service step", () => {
    const { result } = renderHook(() => useApplicationForm());
    expect(result.current.step).toBe("service");
    expect(result.current.stepIndex).toBe(0);
  });

  it("advances to applicant step after setService", () => {
    const { result } = renderHook(() => useApplicationForm());
    act(() => result.current.setService("LAND_REGISTRATION"));
    expect(result.current.step).toBe("applicant");
    expect(result.current.data.serviceCategory).toBe("LAND_REGISTRATION");
  });

  it("advances to land step after setApplicantDetails", () => {
    const { result } = renderHook(() => useApplicationForm());
    act(() => result.current.setService("LAND_REGISTRATION"));
    act(() =>
      result.current.setApplicantDetails({
        firstName: "Musa",
        middleName: "",
        lastName: "Ibrahim",
        sex: "MALE",
        nationalId: "",
        dateOfBirth: "",
        phone: "",
        email: "",
        address: "",
      }),
    );
    expect(result.current.step).toBe("land");
  });

  it("manages document attachment and removal", () => {
    const { result } = renderHook(() => useApplicationForm());
    const file = new File(["a"], "id.pdf", { type: "application/pdf" });
    act(() =>
      result.current.addDocument({
        localId: "doc-1",
        description: "National ID",
        file,
      }),
    );
    expect(result.current.data.documents).toHaveLength(1);
    expect(result.current.data.documents[0].localId).toBe("doc-1");

    act(() => result.current.removeDocument("doc-1"));
    expect(result.current.data.documents).toHaveLength(0);
  });

  it("goToStep navigates without data loss", () => {
    const { result } = renderHook(() => useApplicationForm());
    act(() => result.current.setService("MORTGAGE"));
    act(() => result.current.goToStep("service"));
    expect(result.current.step).toBe("service");
    expect(result.current.data.serviceCategory).toBe("MORTGAGE");
  });

  it("sets submitResult to submitting then submitted after submit", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useApplicationForm());
    expect(result.current.submitResult).toBe("idle");
    act(() => result.current.submitApplication());
    expect(result.current.submitResult).toBe("submitting");
    act(() => vi.runAllTimers());
    expect(result.current.submitResult).toBe("submitted");
    expect(result.current.step).toBe("confirmed");
    vi.useRealTimers();
  });

  it("reset returns to the initial service step and clears all data", () => {
    vi.useFakeTimers();
    const { result } = renderHook(() => useApplicationForm());
    act(() => result.current.setService("LAND_REGISTRATION"));
    act(() => result.current.submitApplication());
    act(() => vi.runAllTimers());
    act(() => result.current.reset());
    expect(result.current.step).toBe("service");
    expect(result.current.data.serviceCategory).toBe("");
    vi.useRealTimers();
  });
});
