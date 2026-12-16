import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getPublicIssues, ISSUE_CATEGORIES } from "../../api/publicApi.js";
import StatusBadge from "../../components/common/StatusBadge.jsx";
import IssueMap from "../../components/map/IssueMap.jsx";

export default function HomeMapPage() {
  const [issues, setIssues] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");

    getPublicIssues({
      status: statusFilter || undefined,
      category: categoryFilter || undefined,
    })
      .then((data) => {
        if (!cancelled) setIssues(data.items || []);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Unable to load public issues.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [statusFilter, categoryFilter]);

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Public Civic Transparency Map</h1>
          <p className="text-sm text-slate-600">
            View active civic reports across Hyderabad and track municipal resolution progress.
          </p>
        </div>
        <Link
          to="/report"
          className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-blue-700"
        >
          + Report an Issue
        </Link>
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-3 shadow-sm">
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
        >
          <option value="">All Public Statuses</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
        </select>

        <select
          aria-label="Filter by category"
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
        >
          <option value="">All Categories</option>
          {ISSUE_CATEGORIES.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>

        <span className="ml-auto text-xs font-medium text-slate-500">
          {loading ? "Loading issues..." : `${issues.length} public issue(s) shown`}
        </span>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <IssueMap issues={issues} />

      {!loading && issues.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {issues.map((issue) => (
            <Link
              key={issue.id}
              to={`/track/${issue.tracking_code}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-blue-300"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-blue-600">
                  {issue.tracking_code}
                </span>
                <StatusBadge status={issue.status} />
              </div>
              <h2 className="mt-2 font-semibold text-slate-900">{issue.title}</h2>
              <p className="mt-1 line-clamp-2 text-xs text-slate-600">{issue.description}</p>
              <p className="mt-2 text-xs text-slate-400">{issue.category}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
