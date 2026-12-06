import { apiClient } from "./apiClient";

export async function studentPortalLogin(payload) {
  const response = await apiClient.post("/student-portal/auth/login", payload);
  return response.data;
}

export async function fetchStudentPortalMe() {
  const response = await apiClient.get("/student-portal/auth/me");
  return response.data;
}

export async function studentPortalLogout() {
  await apiClient.post("/student-portal/auth/logout");
}

export async function fetchStudentPortalResults() {
  const response = await apiClient.get("/student-portal/results");
  return response.data;
}

export async function downloadStudentPortalResult(enrollmentId, termId) {
  const response = await apiClient.get(
    `/student-portal/results/${enrollmentId}/${termId}/download`,
    { responseType: "blob" },
  );
  const disposition = response.headers?.["content-disposition"] || "";
  const match = disposition.match(/filename="?([^";]+)"?/i);
  return { blob: response.data, filename: match?.[1] || "result.pdf" };
}
