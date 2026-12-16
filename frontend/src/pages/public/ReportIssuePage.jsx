import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2 } from "lucide-react";
import { resolveUploadUrl } from "../../api/client.js";
import StatusBadge from "../../components/common/StatusBadge.jsx";
import ReportForm from "../../components/public/ReportForm.jsx";

export default function ReportIssuePage() {
  const [createdIssue, setCreatedIssue] = useState(null);

  if (createdIssue) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-10">
        <div className="space-y-5 rounded-xl border border-emerald-200 bg-white p-8 shadow-sm">
          <div className="flex items-center gap-3 text-emerald-700">
            <CheckCircle2 className="h-7 w-7 shrink-0" />
            <div>
              <h1 className="text-xl font-bold text-slate-900">Issue Submitted Successfully</h1>
              <p className="text-sm text-slate-600">
                Save your tracking code to follow municipal progress anytime.
              </p>
            </div>
          </div>

          <div className="rounded-lg border border-blue-200 bg-blue-50 p-4 text-center">
            <p className="text-xs font-medium uppercase tracking-wide text-blue-700">Tracking Code</p>
            <p className="mt-1 font-mono text-2xl font-bold text-blue-900">
              {createdIssue.tracking_code}
            </p>
          </div>

          <div className="space-y-2 text-sm text-slate-700">
            <div className="flex items-center justify-between">
              <span className="font-medium text-slate-900">{createdIssue.title}</span>
              <StatusBadge status={createdIssue.status} />
            </div>
            <p className="text-xs text-slate-500">
              Category: {createdIssue.category} · Coordinates: {createdIssue.latitude.toFixed(5)},{" "}
              {createdIssue.longitude.toFixed(5)}
            </p>
            {createdIssue.image_url && (
              <img
                src={resolveUploadUrl(createdIssue.image_url)}
                alt={createdIssue.title}
                className="mt-2 max-h-56 w-full rounded-lg border border-slate-200 object-cover"
              />
            )}
          </div>

          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to={`/track/${createdIssue.tracking_code}`}
              className="rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
            >
              Track This Issue
            </Link>
            <Link
              to="/"
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              View on Public Map
            </Link>
            <button
              type="button"
              onClick={() => setCreatedIssue(null)}
              className="rounded-lg px-4 py-2 text-sm font-medium text-blue-600 hover:bg-blue-50"
            >
              Report Another Issue
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Report a Civic Issue</h1>
        <p className="text-sm text-slate-600">
          Submit a photo, description, and Hyderabad map location to receive a public tracking code.
        </p>
      </div>
      <ReportForm onSuccess={setCreatedIssue} />
    </div>
  );
}
