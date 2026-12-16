import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Search } from "lucide-react";
import { resolveUploadUrl } from "../../api/client.js";
import { trackIssueByCode } from "../../api/publicApi.js";
import StatusBadge from "../../components/common/StatusBadge.jsx";

export default function TrackIssuePage() {
  const { trackingCode: routeCode } = useParams();
  const navigate = useNavigate();

  const [query, setQuery] = useState(routeCode || "");
  const [issue, setIssue] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!routeCode) {
      setIssue(null);
      setError("");
      return;
    }

    let cancelled = false;
    setQuery(routeCode);
    setLoading(true);
    setError("");

    trackIssueByCode(routeCode)
      .then((data) => {
        if (!cancelled) setIssue(data);
      })
      .catch((err) => {
        if (!cancelled) {
          setIssue(null);
          setError(err.message || "Could not find an issue with that tracking code.");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [routeCode]);

  function handleSearch(event) {
    event.preventDefault();
    const cleaned = query.trim().toUpperCase();
    if (!cleaned) return;
    navigate(`/track/${encodeURIComponent(cleaned)}`);
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Track Civic Issue Status</h1>
        <p className="text-sm text-slate-600">
          Enter your tracking code (for example, <span className="font-mono">CS-XXXXXX</span>) to view updates.
        </p>
      </div>

      <form onSubmit={handleSearch} className="flex gap-2">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Enter tracking code (e.g., CS-7A29C1)"
          className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 font-mono text-sm uppercase focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
        />
        <button
          type="submit"
          className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
        >
          <Search className="h-4 w-4" />
          Lookup
        </button>
      </form>

      {loading && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
          Looking up tracking code...
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </div>
      )}

      {issue && !loading && (
        <div className="space-y-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <p className="font-mono text-xs font-semibold text-blue-600">{issue.tracking_code}</p>
              <h2 className="mt-1 text-xl font-bold text-slate-900">{issue.title}</h2>
              <p className="mt-1 text-xs text-slate-500">
                Category: {issue.category} · Submitted{" "}
                {new Date(issue.created_at).toLocaleString()}
              </p>
            </div>
            <StatusBadge status={issue.status} />
          </div>

          <p className="text-sm leading-relaxed text-slate-700">{issue.description}</p>

          <div className="grid gap-3 rounded-lg bg-slate-50 p-4 text-xs text-slate-600 sm:grid-cols-2">
            <div>
              <span className="font-semibold text-slate-800">Location: </span>
              {issue.address_text || "Hyderabad"} ({issue.latitude.toFixed(5)},{" "}
              {issue.longitude.toFixed(5)})
            </div>
            <div>
              <span className="font-semibold text-slate-800">Assigned Department: </span>
              {issue.department_name || "Pending assignment"}
            </div>
          </div>

          {issue.image_url && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Submitted Photo
              </p>
              <img
                src={resolveUploadUrl(issue.image_url)}
                alt={issue.title}
                className="max-h-72 w-full rounded-lg border border-slate-200 object-cover"
              />
            </div>
          )}

          <div>
            <h3 className="mb-3 text-sm font-semibold text-slate-900">Status History</h3>
            <ol className="space-y-3 border-l-2 border-blue-200 pl-4">
              {issue.status_history?.map((entry) => (
                <li key={entry.id} className="space-y-0.5 text-sm">
                  <div className="flex items-center gap-2">
                    <StatusBadge status={entry.new_status} />
                    <span className="text-xs text-slate-500">
                      {new Date(entry.created_at).toLocaleString()}
                    </span>
                  </div>
                  {entry.note && <p className="text-xs text-slate-600">{entry.note}</p>}
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </div>
  );
}
