import { useEffect, useState } from "react";
import { Check, ChevronLeft, ChevronRight, LoaderCircle, X } from "lucide-react";
import { adminListDuplicates, adminReviewDuplicate } from "../../api/adminApi.js";

const PAGE_SIZE = 20;

export default function AdminDuplicatesPage() {
  const [candidates, setCandidates] = useState([]);
  const [reviewStatus, setReviewStatus] = useState("pending");
  const [page, setPage] = useState(1);
  const [hasNextPage, setHasNextPage] = useState(false);
  const [loading, setLoading] = useState(true);
  const [savingId, setSavingId] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");

    adminListDuplicates({
      reviewStatus: reviewStatus || undefined,
      limit: PAGE_SIZE + 1,
      offset: (page - 1) * PAGE_SIZE,
    })
      .then((rows) => {
        if (!active) return;
        setCandidates(rows.slice(0, PAGE_SIZE));
        setHasNextPage(rows.length > PAGE_SIZE);
      })
      .catch((err) => {
        if (active) setError(err.message || "Unable to load duplicate candidates.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [reviewStatus, page]);

  async function reviewCandidate(candidate, decision) {
    setSavingId(candidate.id);
    setError("");
    setSuccess("");
    try {
      await adminReviewDuplicate(candidate.id, decision);
      setSuccess(
        `${candidate.issue_tracking_code} marked ${decision === "approved" ? "as a duplicate" : "not a duplicate"}.`
      );
      const rows = await adminListDuplicates({
        reviewStatus: reviewStatus || undefined,
        limit: PAGE_SIZE + 1,
        offset: (page - 1) * PAGE_SIZE,
      });
      setCandidates(rows.slice(0, PAGE_SIZE));
      setHasNextPage(rows.length > PAGE_SIZE);
    } catch (err) {
      setError(err.message || "Unable to save the duplicate review.");
    } finally {
      setSavingId(null);
    }
  }

  function changeStatus(value) {
    setReviewStatus(value);
    setPage(1);
    setSuccess("");
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Duplicate Review</h1>
          <p className="mt-1 text-sm text-slate-600">Review potential duplicate reports detected by the system.</p>
        </div>
        <label className="grid gap-1 text-xs font-medium text-slate-600">
          Review status
          <select
            value={reviewStatus}
            onChange={(event) => changeStatus(event.target.value)}
            className="min-w-44 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-800 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500"
          >
            <option value="pending">Pending review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="">All reviews</option>
          </select>
        </label>
      </div>

      {error && <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
      {success && <div role="status" className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-700">{success}</div>}

      <section className="divide-y divide-slate-200 overflow-hidden rounded-lg border border-slate-200 bg-white" aria-label="Duplicate candidates">
        {loading ? (
          <div className="flex items-center justify-center gap-2 p-10 text-sm text-slate-500" role="status">
            <LoaderCircle className="h-4 w-4 animate-spin" /> Loading duplicate candidates...
          </div>
        ) : candidates.length === 0 ? (
          <p className="p-10 text-center text-sm text-slate-500">No duplicate candidates match this status.</p>
        ) : candidates.map((candidate) => (
          <article key={candidate.id} className="grid gap-5 p-4 sm:p-5 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-mono text-xs font-semibold text-slate-700">{candidate.issue_tracking_code}</span>
                <span className="text-xs text-slate-400">matched with</span>
                <span className="font-mono text-xs font-semibold text-slate-700">{candidate.candidate_tracking_code}</span>
                <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${candidate.review_status === "pending" ? "border-amber-200 bg-amber-50 text-amber-800" : candidate.review_status === "approved" ? "border-emerald-200 bg-emerald-50 text-emerald-700" : "border-slate-200 bg-slate-100 text-slate-600"}`}>
                  {candidate.review_status}
                </span>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <div className="border-l-2 border-blue-300 pl-3">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Reported issue</p>
                  <p className="mt-1 text-sm font-medium text-slate-900">{candidate.issue_title}</p>
                </div>
                <div className="border-l-2 border-amber-300 pl-3">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">Possible match</p>
                  <p className="mt-1 text-sm font-medium text-slate-900">{candidate.candidate_title}</p>
                </div>
              </div>
              <p className="mt-3 text-xs text-slate-500">
                Similarity {Math.round(candidate.similarity_score * 100)}% · {Math.round(candidate.distance_meters)} m apart · {new Date(candidate.created_at).toLocaleDateString()}
              </p>
            </div>
            {candidate.review_status === "pending" && (
              <div className="flex gap-2 lg:flex-col">
                <button
                  type="button"
                  onClick={() => reviewCandidate(candidate, "approved")}
                  disabled={savingId === candidate.id}
                  className="inline-flex flex-1 items-center justify-center gap-2 rounded-md bg-emerald-700 px-3 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-wait disabled:opacity-60"
                >
                  {savingId === candidate.id ? <LoaderCircle className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                  Approve
                </button>
                <button
                  type="button"
                  onClick={() => reviewCandidate(candidate, "rejected")}
                  disabled={savingId === candidate.id}
                  className="inline-flex flex-1 items-center justify-center gap-2 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-wait disabled:opacity-60"
                >
                  <X className="h-4 w-4" /> Reject
                </button>
              </div>
            )}
          </article>
        ))}
      </section>

      <div className="flex items-center justify-between">
        <p className="text-xs text-slate-500">Page {page}</p>
        <div className="flex gap-2">
          <button type="button" onClick={() => setPage((current) => Math.max(1, current - 1))} disabled={page === 1 || loading} aria-label="Previous page" className="rounded-md border border-slate-300 bg-white p-2 text-slate-700 disabled:opacity-40">
            <ChevronLeft className="h-4 w-4" />
          </button>
          <button type="button" onClick={() => setPage((current) => current + 1)} disabled={!hasNextPage || loading} aria-label="Next page" className="rounded-md border border-slate-300 bg-white p-2 text-slate-700 disabled:opacity-40">
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}