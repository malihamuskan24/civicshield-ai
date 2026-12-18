import { apiFetch } from "./client.js";

// ---------------------------------------------------------------------------
// Authentication
// ---------------------------------------------------------------------------

export function adminLogin(email, password) {
  return apiFetch("/api/v1/admin/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

export function adminMe() {
  return apiFetch("/api/v1/admin/auth/me");
}

// ---------------------------------------------------------------------------
// Issues (admin)
// ---------------------------------------------------------------------------

export function adminListIssues({ status, category, search, limit = 50, offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (status) params.set("status", status);
  if (category) params.set("category", category);
  if (search) params.set("search", search);
  params.set("limit", String(limit));
  params.set("offset", String(offset));

  const query = params.toString();
  return apiFetch(`/api/v1/admin/issues${query ? `?${query}` : ""}`);
}

export function adminUpdateIssue(issueId, update) {
  return apiFetch(`/api/v1/admin/issues/${issueId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(update),
  });
}

// ---------------------------------------------------------------------------
// Departments (admin)
// ---------------------------------------------------------------------------

export function adminListDepartments() {
  return apiFetch("/api/v1/admin/departments");
}

export function adminCreateDepartment(payload) {
  return apiFetch("/api/v1/admin/departments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function adminUpdateDepartment(deptId, payload) {
  return apiFetch(`/api/v1/admin/departments/${deptId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function adminDeleteDepartment(deptId) {
  return apiFetch(`/api/v1/admin/departments/${deptId}`, {
    method: "DELETE",
  });
}

// ---------------------------------------------------------------------------
// Duplicates (admin)
// ---------------------------------------------------------------------------

export function adminListDuplicates({ reviewStatus, limit = 50, offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (reviewStatus) params.set("status", reviewStatus);
  params.set("limit", String(limit));
  params.set("offset", String(offset));

  const query = params.toString();
  return apiFetch(`/api/v1/admin/duplicates${query ? `?${query}` : ""}`);
}

export function adminReviewDuplicate(candidateId, reviewStatus, note) {
  return apiFetch(`/api/v1/admin/duplicates/${candidateId}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ review_status: reviewStatus, note }),
  });
}

// ---------------------------------------------------------------------------
// Stats (admin)
// ---------------------------------------------------------------------------

export function adminStats() {
  return apiFetch("/api/v1/admin/stats");
}
