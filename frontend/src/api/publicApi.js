import { apiFetch } from "./client.js";

export const ISSUE_CATEGORIES = [
  "Roads & Infrastructure",
  "Sanitation & Waste",
  "Water & Drainage",
  "Street Lighting & Electrical",
  "Parks & Public Safety",
  "Other",
];

export function submitIssue(formData) {
  return apiFetch("/api/v1/issues", {
    method: "POST",
    body: formData,
  });
}

export function getPublicIssues({ status, category } = {}) {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (category) params.set("category", category);

  const query = params.toString();
  return apiFetch(`/api/v1/issues${query ? `?${query}` : ""}`);
}

export function trackIssueByCode(trackingCode) {
  const cleaned = encodeURIComponent(trackingCode.trim().toUpperCase());
  return apiFetch(`/api/v1/issues/track/${cleaned}`);
}
