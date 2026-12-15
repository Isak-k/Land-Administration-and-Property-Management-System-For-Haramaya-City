import { useQuery } from "@tanstack/react-query";
import type {
  GISFileItem,
  SurveyTaskItem,
  SurveyorOption,
} from "@/types/surveys-api";
import type { PaginatedResponse } from "@/types/application-api";
import {
  MOCK_MY_SURVEY_TASKS,
  MOCK_SURVEYORS,
  MOCK_SURVEY_GIS_FILES,
  MOCK_SURVEY_TASKS,
  simulateDelay,
} from "@/services/dev/surveys.mock";

/**
 * Survey query keys.
 *
 * Keys include a "mock" segment. When the backend endpoint exists, replace
 * the queryFn with apiClient.request() and remove the "mock" segment.
 */
export const surveyQueryKeys = {
  allTasks: ["surveys", "mock", "tasks"] as const,
  myTasks: ["surveys", "mock", "mine"] as const,
  detail: (id: string | number) =>
    ["surveys", "mock", "detail", String(id)] as const,
  gisFiles: (taskId?: string | number) =>
    ["surveys", "mock", "gis-files", taskId === undefined ? "all" : String(taskId)] as const,
  surveyors: ["surveys", "mock", "surveyors"] as const,
};

/**
 * Returns all survey tasks (manager view).
 *
 * MOCK: dev-only fixture data.
 * Replace with:
 *   apiClient.request<PaginatedResponse<SurveyTaskItem>>({
 *     path: "/surveys/",
 *     signal,
 *   })
 */
export function useSurveyTasks() {
  return useQuery<PaginatedResponse<SurveyTaskItem>>({
    queryKey: surveyQueryKeys.allTasks,
    queryFn: () => simulateDelay(MOCK_SURVEY_TASKS),
    staleTime: 60_000,
  });
}

/**
 * Returns survey tasks assigned to the signed-in surveyor.
 *
 * MOCK: dev-only fixture data filtered by the mock surveyor id.
 * Replace with:
 *   apiClient.request<PaginatedResponse<SurveyTaskItem>>({
 *     path: "/surveys/mine/",
 *     signal,
 *   })
 */
export function useMySurveyTasks() {
  return useQuery<PaginatedResponse<SurveyTaskItem>>({
    queryKey: surveyQueryKeys.myTasks,
    queryFn: () => simulateDelay(MOCK_MY_SURVEY_TASKS),
    staleTime: 60_000,
  });
}

/**
 * Returns a single survey task by numeric ID.
 *
 * MOCK: looks the task up in the dev fixture set.
 * Replace with:
 *   apiClient.request<SurveyTaskItem>({
 *     path: `/surveys/${id}/`,
 *     signal,
 *   })
 */
export function useSurveyTaskDetail(id: string | number | undefined) {
  return useQuery<SurveyTaskItem>({
    queryKey: surveyQueryKeys.detail(id ?? ""),
    queryFn: () => {
      const numericId = Number(id);
      const task = MOCK_SURVEY_TASKS.results.find((t) => t.id === numericId);
      if (!task) {
        return Promise.reject(
          new Error(`Survey task ${String(id)} not found in mock data.`),
        );
      }
      return simulateDelay(task);
    },
    enabled: id !== undefined && id !== "",
    staleTime: 60_000,
  });
}

/**
 * Returns GIS files / reports, optionally filtered to one survey task.
 *
 * MOCK: dev-only fixture data. Files are listed by name only; no storage
 * path or download URL is exposed.
 * Replace with an authorized endpoint call once it is in the contract.
 */
export function useSurveyGisFiles(taskId?: string | number) {
  return useQuery<PaginatedResponse<GISFileItem>>({
    queryKey: surveyQueryKeys.gisFiles(taskId),
    queryFn: () => {
      const results =
        taskId === undefined
          ? MOCK_SURVEY_GIS_FILES.results
          : MOCK_SURVEY_GIS_FILES.results.filter(
              (f) => f.survey_task_id === Number(taskId),
            );
      return simulateDelay({ ...MOCK_SURVEY_GIS_FILES, count: results.length, results });
    },
    staleTime: 60_000,
  });
}

/**
 * Returns the roster of cadastral surveyors (manager assignment view).
 *
 * MOCK: dev-only fixture data.
 * Replace with:
 *   apiClient.request<SurveyorOption[]>({
 *     path: "/accounts/surveyors/",
 *     signal,
 *   })
 */
export function useSurveyors() {
  return useQuery<SurveyorOption[]>({
    queryKey: surveyQueryKeys.surveyors,
    queryFn: () => simulateDelay(MOCK_SURVEYORS),
    staleTime: 300_000,
  });
}
