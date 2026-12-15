import { useQuery } from "@tanstack/react-query";
import type {
  DocumentListItem,
  DocumentRequirementItem,
} from "@/types/documents-api";
import type { PaginatedResponse } from "@/types/application-api";
import {
  MOCK_ALL_DOCUMENTS,
  MOCK_DOCUMENTS_FOR_REVIEW,
  MOCK_DOCUMENT_REQUIREMENTS,
  MOCK_MY_DOCUMENTS,
  simulateDelay,
} from "@/services/dev/documents.mock";

/**
 * Document query keys.
 *
 * Keys include a "mock" segment. When the backend endpoint exists, replace
 * the queryFn with apiClient.request() and remove the "mock" segment.
 */
export const documentQueryKeys = {
  requirements: ["documents", "mock", "requirements"] as const,
  myDocuments: ["documents", "mock", "mine"] as const,
  forReview: ["documents", "mock", "review"] as const,
  allDocuments: ["documents", "mock", "all"] as const,
  detail: (id: string | number) =>
    ["documents", "mock", "detail", String(id)] as const,
};

/**
 * Returns the configured document requirements.
 *
 * MOCK: dev-only fixture data.
 * Replace with:
 *   apiClient.request<DocumentRequirementItem[]>({
 *     path: "/documents/requirements/",
 *     signal,
 *   })
 */
export function useDocumentRequirements() {
  return useQuery<DocumentRequirementItem[]>({
    queryKey: documentQueryKeys.requirements,
    queryFn: () => simulateDelay(MOCK_DOCUMENT_REQUIREMENTS),
    staleTime: 120_000,
  });
}

/**
 * Returns the authenticated applicant's own supporting documents.
 *
 * MOCK: dev-only fixture data.
 * Replace with:
 *   apiClient.request<PaginatedResponse<DocumentListItem>>({
 *     path: "/documents/mine/",
 *     signal,
 *   })
 */
export function useMyDocuments() {
  return useQuery<PaginatedResponse<DocumentListItem>>({
    queryKey: documentQueryKeys.myDocuments,
    queryFn: () => simulateDelay(MOCK_MY_DOCUMENTS),
    staleTime: 60_000,
  });
}

/**
 * Returns documents awaiting Registration Officer verification.
 *
 * MOCK: dev-only fixture data (PENDING documents).
 * Replace with a real endpoint call filtered by verification status.
 */
export function useDocumentsForReview() {
  return useQuery<PaginatedResponse<DocumentListItem>>({
    queryKey: documentQueryKeys.forReview,
    queryFn: () => simulateDelay(MOCK_DOCUMENTS_FOR_REVIEW),
    staleTime: 60_000,
  });
}

/**
 * Returns all stored documents (manager oversight view).
 *
 * MOCK: dev-only fixture data.
 * Replace with:
 *   apiClient.request<PaginatedResponse<DocumentListItem>>({
 *     path: "/documents/",
 *     signal,
 *   })
 */
export function useAllDocuments() {
  return useQuery<PaginatedResponse<DocumentListItem>>({
    queryKey: documentQueryKeys.allDocuments,
    queryFn: () => simulateDelay(MOCK_ALL_DOCUMENTS),
    staleTime: 60_000,
  });
}

/**
 * Returns a single stored document by numeric ID.
 *
 * MOCK: looks the document up in the dev fixture set.
 * Replace with:
 *   apiClient.request<DocumentListItem>({
 *     path: `/documents/${id}/`,
 *     signal,
 *   })
 */
export function useDocumentDetail(id: string | number | undefined) {
  return useQuery<DocumentListItem>({
    queryKey: documentQueryKeys.detail(id ?? ""),
    queryFn: () => {
      const numericId = Number(id);
      const doc = MOCK_ALL_DOCUMENTS.results.find((d) => d.id === numericId);
      if (!doc) {
        return Promise.reject(
          new Error(`Document ${String(id)} not found in mock data.`),
        );
      }
      return simulateDelay(doc);
    },
    enabled: id !== undefined && id !== "",
    staleTime: 60_000,
  });
}
