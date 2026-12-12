import { useCallback, useReducer } from "react";
import type {
  ApplicationFormData,
  ApplicationStep,
  AttachedDocument,
  LandLocation,
  ServiceCategory,
} from "@/types/application";
import { STEP_ORDER } from "@/types/application";
import type { ApplicantDetailsValues } from "@/features/applications/application-form-schema";

/**
 * Multi-step application form state machine.
 *
 * All state is in-browser only. No data is sent anywhere; the submit action
 * returns a clearly labeled dev-only result until the agreed API endpoint
 * exists. This hook carries no business logic beyond form progression.
 */

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------

interface FormState {
  step: ApplicationStep;
  data: ApplicationFormData;
  /** Set only after the user clicks submit on the review step. */
  submitResult: "idle" | "submitting" | "submitted";
}

const EMPTY_FORM: ApplicationFormData = {
  serviceCategory: "",
  applicantDetails: {
    firstName: "",
    middleName: "",
    lastName: "",
    sex: "",
    nationalId: "",
    dateOfBirth: "",
    phone: "",
    email: "",
    address: "",
  },
  landLocation: {
    kebele: "",
    blockNumber: "",
    plotNumber: "",
    areaInSquareMeters: "",
  },
  documents: [],
};

const INITIAL_STATE: FormState = {
  step: "service",
  data: EMPTY_FORM,
  submitResult: "idle",
};

// ---------------------------------------------------------------------------
// Actions
// ---------------------------------------------------------------------------

type FormAction =
  | { type: "SET_SERVICE"; category: ServiceCategory }
  | { type: "SET_APPLICANT"; details: ApplicantDetailsValues }
  | { type: "SET_LAND"; location: LandLocation }
  | { type: "ADD_DOCUMENT"; doc: AttachedDocument }
  | { type: "REMOVE_DOCUMENT"; localId: string }
  | { type: "GO_TO_STEP"; step: ApplicationStep }
  | { type: "SUBMIT_START" }
  | { type: "SUBMIT_DONE" }
  | { type: "RESET" };

function reducer(state: FormState, action: FormAction): FormState {
  switch (action.type) {
    case "SET_SERVICE":
      return {
        ...state,
        data: { ...state.data, serviceCategory: action.category },
        step: "applicant",
      };
    case "SET_APPLICANT":
      return {
        ...state,
        data: {
          ...state.data,
          applicantDetails: {
            ...action.details,
            sex: action.details.sex as ApplicationFormData["applicantDetails"]["sex"],
            nationalId: action.details.nationalId ?? "",
            dateOfBirth: action.details.dateOfBirth ?? "",
            phone: action.details.phone ?? "",
            email: action.details.email ?? "",
            address: action.details.address ?? "",
            middleName: action.details.middleName ?? "",
          },
        },
        step: "land",
      };
    case "SET_LAND":
      return {
        ...state,
        data: { ...state.data, landLocation: action.location },
        step: "documents",
      };
    case "ADD_DOCUMENT":
      return {
        ...state,
        data: {
          ...state.data,
          documents: [...state.data.documents, action.doc],
        },
      };
    case "REMOVE_DOCUMENT":
      return {
        ...state,
        data: {
          ...state.data,
          documents: state.data.documents.filter(
            (d) => d.localId !== action.localId,
          ),
        },
      };
    case "GO_TO_STEP":
      return { ...state, step: action.step };
    case "SUBMIT_START":
      return { ...state, submitResult: "submitting" };
    case "SUBMIT_DONE":
      return { ...state, step: "confirmed", submitResult: "submitted" };
    case "RESET":
      return INITIAL_STATE;
    default:
      return state;
  }
}

// ---------------------------------------------------------------------------
// Hook
// ---------------------------------------------------------------------------

export function useApplicationForm() {
  const [state, dispatch] = useReducer(reducer, INITIAL_STATE);

  const setService = useCallback((category: ServiceCategory) => {
    dispatch({ type: "SET_SERVICE", category });
  }, []);

  const setApplicantDetails = useCallback(
    (details: ApplicantDetailsValues) => {
      dispatch({ type: "SET_APPLICANT", details });
    },
    [],
  );

  const setLandLocation = useCallback((location: LandLocation) => {
    dispatch({ type: "SET_LAND", location });
  }, []);

  const addDocument = useCallback((doc: AttachedDocument) => {
    dispatch({ type: "ADD_DOCUMENT", doc });
  }, []);

  const removeDocument = useCallback((localId: string) => {
    dispatch({ type: "REMOVE_DOCUMENT", localId });
  }, []);

  const goToStep = useCallback((step: ApplicationStep) => {
    dispatch({ type: "GO_TO_STEP", step });
  }, []);

  /**
   * Dev-only submit simulation. Records nothing to the backend.
   * When the agreed API endpoint exists this is replaced with a real
   * mutation using the centralized ApiClient.
   */
  const submitApplication = useCallback(() => {
    dispatch({ type: "SUBMIT_START" });
    setTimeout(() => {
      dispatch({ type: "SUBMIT_DONE" });
    }, 800);
  }, []);

  const reset = useCallback(() => {
    dispatch({ type: "RESET" });
  }, []);

  const currentStepIndex = STEP_ORDER.indexOf(
    state.step === "confirmed" ? "review" : state.step,
  );

  return {
    step: state.step,
    stepIndex: currentStepIndex,
    data: state.data,
    submitResult: state.submitResult,
    setService,
    setApplicantDetails,
    setLandLocation,
    addDocument,
    removeDocument,
    goToStep,
    submitApplication,
    reset,
  };
}
